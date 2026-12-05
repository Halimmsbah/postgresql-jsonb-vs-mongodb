"""Docker identity/safety checks, compose allowlist, Docker Desktop detection, monitor validity."""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.e1 import environment as E  # noqa: E402
from bench.e1.monitor import Monitor, evaluate  # noqa: E402

GIB = 1024 ** 3


def container(svc, **over):
    exp = E.SERVICES[svc]
    c = {"Id": f"{svc}-id", "Name": "/" + exp["container"], "State": {"Running": svc == "postgres"},
         "Config": {"Image": exp["image"], "Labels": {"com.docker.compose.project": "dbresearch",
                                                      "com.docker.compose.service": svc,
                                                      "com.docker.compose.project.config_files":
                                                          "/home/u/db-benchmark/docker/compose.yaml"}},
         "Mounts": [{"Type": "volume", "Name": exp["volume"]}]}
    for k, v in over.items():
        c[k] = v
    return c


class FakeRun:
    def __init__(self, info=None, containers=None, volumes=None):
        self.info = info or {"Name": "DBResearch", "OperatingSystem": "Ubuntu 24.04.5 LTS", "ServerVersion": "29.10.1"}
        self.containers = containers or {E.SERVICES[s]["container"]: container(s) for s in E.SERVICES}
        self.volumes = volumes if volumes is not None else {s["volume"] for s in E.SERVICES.values()}
        self.calls = []

    def __call__(self, argv, **kw):
        self.calls.append(list(argv))
        ok = lambda out="": subprocess.CompletedProcess(argv, 0, out, "")  # noqa: E731
        if argv[:2] == ["docker", "info"]:
            return ok(json.dumps(self.info))
        if argv[:2] == ["docker", "inspect"]:
            c = self.containers.get(argv[-1])
            return ok(json.dumps([c])) if c else subprocess.CompletedProcess(argv, 1, "", "no such container")
        if argv[:3] == ["docker", "volume", "inspect"]:
            return ok("[]") if argv[-1] in self.volumes else subprocess.CompletedProcess(argv, 1, "", "")
        if argv[:2] == ["docker", "compose"]:
            return ok()
        raise AssertionError(f"unexpected command {argv}")


class TestIdentity(unittest.TestCase):
    def test_positive_identification(self):
        ident = E.verify_identity(E.Docker(run=FakeRun()))
        self.assertEqual(ident["project"], "dbresearch")
        self.assertEqual(ident["services"]["postgres"]["id"], "postgres-id")
        self.assertTrue(all(all(s["checks"].values()) for s in ident["services"].values()))

    def test_mismatches_abort(self):
        cases = {
            "docker desktop engine": FakeRun(info={"Name": "docker-desktop", "OperatingSystem": "Docker Desktop"}),
            "wrong project label": FakeRun(containers={**FakeRun().containers, "dbresearch-mongo": container(
                "mongo", Config={"Image": "mongo:8.0.18", "Labels": {"com.docker.compose.project": "other",
                                                                      "com.docker.compose.service": "mongo"}})}),
            "wrong image": FakeRun(containers={**FakeRun().containers, "dbresearch-postgres": container(
                "postgres", Config={"Image": "postgres:latest", "Labels": container("postgres")["Config"]["Labels"]})}),
            "missing volume": FakeRun(volumes={"dbresearch_postgres_data"}),
            "missing container": FakeRun(containers={"dbresearch-postgres": container("postgres")}),
        }
        for name, run in cases.items():
            with self.subTest(case=name), self.assertRaises(E.EnvironmentAbort):
                E.verify_identity(E.Docker(run=run))

    def test_foreign_docker_context_aborts(self):
        for ctx in ("desktop-linux", "remote"):
            with self.subTest(ctx=ctx), mock.patch.dict("os.environ", {"DOCKER_CONTEXT": ctx}):
                with self.assertRaises(E.EnvironmentAbort):
                    E.verify_identity(E.Docker(run=FakeRun()))
        with mock.patch.dict("os.environ", {"DOCKER_CONTEXT": "default"}):
            E.verify_identity(E.Docker(run=FakeRun()))

    def test_foreign_docker_host_aborts(self):
        with mock.patch.dict("os.environ", {"DOCKER_HOST": "npipe:////./pipe/docker_engine"}):
            with self.assertRaises(E.EnvironmentAbort):
                E.verify_identity(E.Docker(run=FakeRun()))


class TestComposeAllowlist(unittest.TestCase):
    def test_only_start_stop_of_known_services(self):
        run = FakeRun()
        d = E.Docker(run=run)
        d.compose("stop", "mongo")
        d.compose("start", "postgres")
        self.assertEqual(run.calls[0][-2:], ["stop", "mongo"])
        self.assertIn("-p", run.calls[0])
        self.assertEqual(run.calls[0][run.calls[0].index("-p") + 1], "dbresearch")
        self.assertTrue(run.calls[0][run.calls[0].index("-f") + 1].endswith("docker/compose.yaml"))
        for verb, svc in (("down", "postgres"), ("rm", "mongo"), ("restart", "mongo"), ("stop", "redis"),
                          ("start", "dbresearch-postgres")):
            with self.subTest(verb=verb, svc=svc), self.assertRaises(E.EnvironmentAbort):
                d.compose(verb, svc)
        self.assertEqual(len(d.log), 2)

    def test_no_destructive_docker_commands_in_source(self):
        src = "\n".join(p.read_text() for p in (ROOT / "bench" / "e1").glob("*.py"))
        for word in ('"down"', '"rm"', '"prune"', '"rmi"', '"kill"', "volume rm", "system prune"):
            self.assertNotIn(word, src)

    def test_switch_stops_other_then_starts_selected(self):
        run = FakeRun()
        run.containers["dbresearch-postgres"]["State"]["Running"] = True
        d = E.Docker(run=run)
        ident = E.verify_identity(d)
        run.containers["dbresearch-postgres"]["State"]["Running"] = False
        run.containers["dbresearch-mongo"]["State"]["Running"] = True
        with mock.patch.object(E, "wait_ready", return_value={"ready_after_s": 0}):
            out = E.switch_to("mongo", d, ident)
        compose = [c[-2:] for c in run.calls if c[:2] == ["docker", "compose"]]
        self.assertEqual(compose, [["stop", "postgres"], ["start", "mongo"]])
        self.assertEqual(out["running"], {"postgres": False, "mongo": True})

    def test_exclusive_check(self):
        run = FakeRun()
        run.containers["dbresearch-mongo"]["State"]["Running"] = True   # both running
        with self.assertRaises(E.EnvironmentAbort):
            E.confirm_exclusive("postgres", E.Docker(run=run))


class TestDockerDesktop(unittest.TestCase):
    def _run(self, out, rc=0):
        return lambda argv, **kw: subprocess.CompletedProcess(argv, rc, out, "")

    def test_running_aborts(self):
        out = '"Docker Desktop.exe","1234","Console","1","100 K"\n"explorer.exe","1","Console","1","5 K"\n'
        with self.assertRaises(E.EnvironmentAbort):
            E.docker_desktop_status(run=self._run(out))

    def test_closed_is_verified(self):
        out = '"explorer.exe","1","Console","1","5 K"\n"wsl.exe","2","Console","1","5 K"\n'
        self.assertEqual(E.docker_desktop_status(run=self._run(out))["status"], "verified_closed")

    def test_unavailable_requires_attestation(self):
        def missing(argv, **kw):
            raise FileNotFoundError(argv[0])
        with self.assertRaises(E.EnvironmentAbort):
            E.docker_desktop_status(run=missing)
        self.assertEqual(E.docker_desktop_status(attested=True, run=missing)["status"], "attested")


def rows(n, t0=1000.0, avail=4 * GIB, sin=0, sout=0, cpu=50.0, bump_swap_at=None):
    out = []
    for i in range(n):
        s = sin + (4096 if bump_swap_at is not None and i >= bump_swap_at else 0)
        out.append([str(t0 + i), str(avail), str(s), str(sout), "20", str(cpu), "0", "0", "", ""])
    return out


class TestValidity(unittest.TestCase):
    def test_clean(self):
        v = evaluate(rows(65), 1001.0, 1063.0)
        self.assertTrue(v["valid"])
        self.assertEqual(v["warnings"], [])

    def test_swap_memory_cpu(self):
        self.assertFalse(evaluate(rows(65, bump_swap_at=30), 1001.0, 1063.0)["valid"])
        self.assertFalse(evaluate(rows(65, avail=GIB - 1), 1001.0, 1063.0)["valid"])
        v = evaluate(rows(65, cpu=95.0), 1001.0, 1063.0)
        self.assertTrue(v["valid"])
        self.assertTrue(any("client CPU" in w for w in v["warnings"]))
        self.assertFalse(evaluate([], 1001.0, 1063.0)["valid"])

    def test_monitor_process_samples(self):
        with tempfile.TemporaryDirectory() as d:
            m = Monitor(Path(d) / "r.csv", container_id=None, interval=0.2).start()
            t0 = time.time()
            time.sleep(0.8)
            t1 = time.time()
            data = m.stop()
        self.assertGreaterEqual(len(data), 4)
        self.assertEqual(m.exitcode, 0)
        v = evaluate(data, t0, t1, interval=0.2)
        self.assertGreater(v["samples"], 0)

    def test_crashed_monitor_is_an_error(self):
        from bench.e1 import monitor as M

        class DeadProc:
            exitcode = 1

            def start(self):
                pass

            def is_alive(self):
                return False
        with tempfile.TemporaryDirectory() as d:
            m = Monitor(Path(d) / "r.csv", container_id=None, interval=0.01)
            with mock.patch.object(m._ctx, "Process", return_value=DeadProc()):
                with self.assertRaises(RuntimeError):
                    m.start()


if __name__ == "__main__":
    unittest.main()
