"""Self-tests of the fail-closed unit-test guard (tests/failclosed.py, tests/failclosed_site/).

They prove, without contacting Docker or a database, that the external boundaries are closed in
the test process and in its children independently of any application-level gate: real Docker
calls, real PostgreSQL/MongoDB connections, network connections, repository writes and reads of
the real .env are refused; a refused attempt is reported even when application code catches
ordinary exceptions; injected fakes (FakeRun, FakeStore, mocked connections) keep working; and
integration classes are skipped under the guard whatever BENCH_DB_TESTS / BENCH_E1_TESTS say.
Every attempt provoked here happens inside failclosed.expect_block() or is explicitly
acknowledged with failclosed.consume_unexpected(), so the suite's exit check stays meaningful.
"""
from __future__ import annotations

import ast
import dataclasses
import json
import os
import socket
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

import failclosed_core as core  # noqa: E402
from m2_fakes import FakeStore  # noqa: E402

from bench.db.loader import load_dataset  # noqa: E402
from bench.generator import load_config  # noqa: E402

TESTS = Path(__file__).resolve().parent
INTEGRATION_MODULES = ("test_db_integration.py", "test_e1_integration.py")
DUMMY_CREDENTIALS = {"POSTGRES_USER": "u", "POSTGRES_PASSWORD": "p", "POSTGRES_DB": "d",
                     "MONGO_INITDB_ROOT_USERNAME": "u", "MONGO_INITDB_ROOT_PASSWORD": "p"}
CFG = load_config(size_kb=1, depth=1, count=1000)


class BlockedMixin:
    def assertBlocked(self, fn, kind=None):
        """fn must be refused by the guard (inside expect_block, so the attempt is expected)."""
        before = len(core.ATTEMPTS)
        with failclosed.expect_block(), self.assertRaises(failclosed.FailClosed) as cm:
            fn()
        new = core.ATTEMPTS[before:]
        self.assertTrue(new, "the guard raised but recorded no attempt")
        if kind:
            self.assertIn(kind, {a["kind"] for a in new}, new)
        return cm.exception


def _fake_run():
    from test_e1_environment import FakeRun
    return FakeRun()


# ------------------------------------------------------------------------------ installation
class TestGuardInstalled(unittest.TestCase):
    def test_installed_in_parent(self):
        self.assertTrue(core.INSTALLED)
        self.assertEqual(core.ROLE, "parent")
        self.assertEqual(core.REPO, ROOT.resolve())
        self.assertFalse(str(core.TMP_ROOT).startswith(str(ROOT.resolve())))

    def test_credentials_and_optins_removed_ports_unreachable(self):
        for k in os.environ:
            if k not in core.FORCED_ENV:     # PGCONNECT_TIMEOUT=1 is forced, not inherited
                self.assertFalse(k.startswith(core.STRIP_PREFIXES) or k in core.STRIP_EXACT, k)
        for k, v in core.FORCED_ENV.items():
            self.assertEqual(os.environ[k], v)

    def test_repository_constants_redirected_to_temporary_root(self):
        import bench.db.cli as dbcli
        import bench.db.connections as conn
        from bench.e1 import archive, cli, environment, orchestrate, planning, results
        tmp = str(core.TMP_ROOT)
        for label, value in (("connections.DEFAULT_ENV_FILE", conn.DEFAULT_ENV_FILE),
                             ("db.cli.DEFAULT_ENV_FILE", dbcli.DEFAULT_ENV_FILE),
                             ("environment.ENV_FILE", environment.ENV_FILE), ("orchestrate.ENV_FILE", orchestrate.ENV_FILE),
                             ("results.RESULTS_DIR", results.RESULTS_DIR), ("cli.RESULTS_DIR", cli.RESULTS_DIR),
                             ("archive.RESULTS_DIR", archive.RESULTS_DIR),
                             ("planning.CALIBRATION_FILE", planning.CALIBRATION_FILE)):
            with self.subTest(constant=label):
                self.assertTrue(str(value).startswith(tmp), value)
        try:
            from bench.e1 import q9
        except ImportError:
            return
        self.assertTrue(str(q9.Q9_FILE).startswith(tmp), q9.Q9_FILE)

    def test_real_env_file_is_never_loaded(self):
        from bench.db.connections import read_env_file
        environ = {}
        self.assertEqual(read_env_file(environ=environ), [])        # default path is redirected
        self.assertEqual(environ, {})


# ------------------------------------------------------------------------------ Docker
class TestDockerBlocked(BlockedMixin, unittest.TestCase):
    def test_subprocess_docker_blocked(self):
        for argv in (["docker", "info"], ["docker", "compose", "start", "postgres"], ["/usr/bin/docker", "ps"],
                     ["docker-compose", "ps"]):
            with self.subTest(argv=argv):
                self.assertBlocked(lambda: subprocess.run(argv, capture_output=True), "process")

    def test_bench_docker_with_real_runner_blocked(self):
        from bench.e1 import environment as E
        d = E.Docker()                          # default runner = the real subprocess.run
        for call in (d.info, lambda: d.inspect_container("dbresearch-postgres"),
                     lambda: d.compose("start", "postgres"), lambda: E.verify_identity(d)):
            self.assertBlocked(call, "docker")

    def test_docker_blocked_even_if_the_bench_wrapper_is_bypassed(self):
        # second layer: the process guard, independent of the Docker._call wrapper
        from bench.e1 import environment as E
        runner = lambda argv, **kw: subprocess.run(argv, capture_output=True)   # noqa: E731  not subprocess.run itself
        self.assertBlocked(lambda: E.Docker(run=runner).info(), "process")

    def test_docker_desktop_probe_blocked(self):
        from bench.e1 import environment as E
        self.assertBlocked(lambda: E.docker_desktop_status(), "process")              # /mnt/c/.../tasklist.exe
        self.assertBlocked(lambda: E.docker_desktop_status(tasklist="tasklist.exe"), "process")

    def test_docker_socket_blocked(self):
        def connect():
            with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                s.connect("/var/run/docker.sock")
        self.assertBlocked(connect, "network")

    def test_shell_and_direct_process_creation_blocked(self):
        self.assertBlocked(lambda: subprocess.run("docker info", shell=True), "process")
        self.assertBlocked(lambda: os.system("docker info"), "process")
        self.assertBlocked(lambda: os.execvp("docker", ["docker", "info"]), "process")
        self.assertBlocked(lambda: subprocess.run(["curl", "http://127.0.0.1:2375"]), "process")
        self.assertBlocked(lambda: subprocess.run(["/mnt/c/Windows/System32/cmd.exe", "/c", "ver"]), "process")

    def test_python_child_without_guard_environment_blocked(self):
        self.assertBlocked(lambda: subprocess.run([sys.executable, "-c", "pass"]), "process")
        self.assertBlocked(lambda: subprocess.run([sys.executable, "-I", "-c", "pass"], env=failclosed.child_env()),
                           "process")
        self.assertBlocked(lambda: subprocess.run(["bash", "-c", "true"], env=dict(os.environ)), "process")


# ------------------------------------------------------------------------------ databases and network
class TestDatabasesBlocked(BlockedMixin, unittest.TestCase):
    def test_psycopg_blocked(self):
        import psycopg
        self.assertBlocked(lambda: psycopg.connect("host=127.0.0.1 port=5433 user=u password=p"), "database")
        self.assertBlocked(lambda: psycopg.Connection.connect("host=127.0.0.1 port=5433"), "database")
        self.assertBlocked(lambda: psycopg.AsyncConnection.connect("host=127.0.0.1 port=5433"), "database")

    def test_pymongo_blocked(self):
        import pymongo
        self.assertBlocked(lambda: pymongo.MongoClient("mongodb://u:p@127.0.0.1:27018/"), "database")
        self.assertBlocked(lambda: pymongo.MongoClient(host="localhost", port=27018), "database")

    def test_bench_connections_and_stores_blocked(self):
        from bench.db.connections import MongoSettings, PostgresSettings, connect_mongo, connect_postgres
        with mock.patch.dict(os.environ, DUMMY_CREDENTIALS):
            pg, mg = PostgresSettings.from_env(), MongoSettings.from_env()
            self.assertEqual((pg.port, mg.port), (1, 1))                # forced unreachable ports
            pg = dataclasses.replace(pg, port=5433)                      # even the real ports are refused
            mg = dataclasses.replace(mg, port=27018)
            self.assertBlocked(lambda: connect_postgres(pg), "database")
            self.assertBlocked(lambda: connect_mongo(mg), "database")

            def stores():
                from bench.e1.orchestrate import open_store
                for engine in ("postgres", "mongo"):
                    s = open_store(engine, "e1test_s1kb_d1")
                    s.state()
            self.assertBlocked(stores, "database")

    def test_wait_ready_fails_closed_immediately(self):
        from bench.e1 import environment as E
        with mock.patch.dict(os.environ, DUMMY_CREDENTIALS):
            for engine in ("postgres", "mongo"):
                t = time.monotonic()
                self.assertBlocked(lambda: E.wait_ready(engine, timeout_s=30), "database")
                self.assertLess(time.monotonic() - t, 5)   # FailClosed is not retried by `except Exception`

    def test_tcp_connections_blocked(self):
        for port in (5433, 27018, 5432, 27017, 2375):
            with self.subTest(port=port):
                self.assertBlocked(lambda: socket.create_connection(("127.0.0.1", port), timeout=1), "network")

        def connect_ex():
            with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
                s.connect_ex(("127.0.0.1", 5433))
        self.assertBlocked(connect_ex, "network")

    def test_database_unix_sockets_blocked(self):
        for path in ("/var/run/postgresql/.s.PGSQL.5432", "/tmp/mongodb-27017.sock"):
            def connect(path=path):
                with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as s:
                    s.connect(path)
            self.assertBlocked(connect, "network")


# ------------------------------------------------------------------------------ files
class TestRepositoryWritesBlocked(BlockedMixin, unittest.TestCase):
    def test_writes_inside_repository_blocked(self):
        # every target is a path that does not exist, so even a broken guard could not damage anything
        probe = ROOT / "results" / "e1" / "failclosed_probe.json"
        missing = ROOT / "failclosed_probe_missing"
        cases = {
            "open(w)": lambda: open(probe, "w"),
            "Path.write_text": lambda: probe.write_text("x"),
            "open(r+)": lambda: open(missing, "r+"),
            "os.open(O_CREAT)": lambda: os.open(probe, os.O_WRONLY | os.O_CREAT),
            "mkdir": lambda: (ROOT / "results" / "e1" / "failclosed_probe_dir").mkdir(parents=True),
            "replace into repo": lambda: os.replace(core.TMP_ROOT / "failclosed_missing_src", probe),
            "unlink": lambda: missing.unlink(),
            "rename": lambda: os.rename(missing, ROOT / "failclosed_probe_renamed"),
            "chmod": lambda: os.chmod(missing, 0o600),
            "rmtree": lambda: __import__("shutil").rmtree(missing),
            "config calibration": lambda: (ROOT / "config" / "e1_calibration.json").write_text("{}"),
            "incident evidence": lambda: (ROOT / "incidents" / "failclosed_probe.txt").write_text("x"),
        }
        for label, fn in cases.items():
            with self.subTest(op=label):
                self.assertBlocked(fn, "filesystem")
        self.assertFalse(probe.exists())

    def test_real_env_read_blocked(self):
        self.assertBlocked(lambda: open(ROOT / ".env").read(), "credentials")
        self.assertBlocked(lambda: (ROOT / ".env").read_text(), "credentials")
        self.assertBlocked(lambda: os.open(ROOT / ".env", os.O_RDONLY), "credentials")

    def test_temporary_writes_and_repository_reads_allowed(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / "sub" / "x.json"
            p.parent.mkdir()
            p.write_text("{}")
            os.replace(p, Path(d) / "y.json")
        self.assertTrue((ROOT / "README.md").read_text())                # reading the repository is allowed


# ------------------------------------------------------------------------------ unexpected attempts
class TestUnexpectedAttemptsReported(unittest.TestCase):
    def test_failclosed_is_not_an_ordinary_exception(self):
        self.assertTrue(issubclass(failclosed.FailClosed, BaseException))
        self.assertFalse(issubclass(failclosed.FailClosed, Exception))

    def test_catching_exception_does_not_hide_the_attempt(self):
        def application_code():
            try:
                subprocess.run(["docker", "info"], capture_output=True)
            except Exception:            # what application code typically does
                return "swallowed"
            return "ran"
        before = len(core.ATTEMPTS)
        with self.assertRaises(failclosed.FailClosed):
            application_code()
        attempts = failclosed.consume_unexpected()    # outside expect_block: recorded as UNEXPECTED
        self.assertEqual([a["detail"] for a in attempts], [core.ATTEMPTS[before]["detail"]])
        self.assertFalse(core.ATTEMPTS[before]["expected"])
        self.assertEqual(failclosed.unexpected(), [])

    def test_child_that_swallows_the_attempt_still_fails(self):
        code = ("import subprocess\n"
                "try:\n    subprocess.run(['docker', 'info'])\nexcept BaseException:\n    pass\n"
                "print('child finished normally')\n")
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60,
                           env=failclosed.child_env())
        self.assertEqual(r.returncode, core.EXIT_UNEXPECTED_ATTEMPT, r.stderr)
        self.assertIn("child finished normally", r.stdout)
        self.assertIn("UNEXPECTED blocked attempt", r.stderr)
        self.assertIn("docker", r.stderr)


# ------------------------------------------------------------------------------ children
class TestChildProcesses(BlockedMixin, unittest.TestCase):
    def test_child_env_has_no_credentials_or_optins(self):
        leaked = {**DUMMY_CREDENTIALS, "PGPASSWORD": "x", "DOCKER_HOST": "unix:///var/run/docker.sock",
                  "DOCKER_CONTEXT": "desktop-linux", "BENCH_DB_TESTS": "all", "BENCH_E1_TESTS": "all"}
        with mock.patch.dict(os.environ, leaked):
            env = failclosed.child_env()
        for k in leaked:
            if k != "DOCKER_HOST":
                self.assertNotIn(k, env)
        self.assertEqual(env["DOCKER_HOST"], core.GUARD_DOCKER_HOST)
        self.assertEqual(env["PATH"].split(os.pathsep)[0], str(core.SHIM_DIR))
        for k, v in core.FORCED_ENV.items():
            self.assertEqual(env[k], v)
        env = failclosed.child_env({"BENCH_PG_PORT": "5433", "BENCH_FAILCLOSED": "0"})
        self.assertEqual((env["BENCH_PG_PORT"], env["BENCH_FAILCLOSED"]), ("1", "1"))   # extras cannot weaken

    def test_python_child_runs_guarded(self):
        code = ("import json, os, sys, failclosed_core as c\n"
                "out = {'installed': c.INSTALLED, 'role': c.ROLE, 'docker_host': os.environ.get('DOCKER_HOST'),\n"
                "       'creds': sorted(k for k in os.environ if k.startswith(('POSTGRES_', 'MONGO_', 'PG')) and k != 'PGCONNECT_TIMEOUT')}\n"
                "for name, fn in (('docker', lambda: __import__('subprocess').run(['docker', 'ps'])),\n"
                "                 ('psycopg', lambda: __import__('psycopg').connect('host=127.0.0.1')),\n"
                "                 ('mongo', lambda: __import__('pymongo').MongoClient('mongodb://127.0.0.1')),\n"
                "                 ('write', lambda: open(os.path.join(c.REPO, 'failclosed_probe_child.txt'), 'w'))):\n"
                "    with c.expect_block():\n"
                "        try:\n            fn(); out[name] = 'NOT BLOCKED'\n"
                "        except c.FailClosed as e:\n            out[name] = 'blocked'\n"
                "print(json.dumps(out))\n")
        with mock.patch.dict(os.environ, {"POSTGRES_PASSWORD": "leak"}):
            env = failclosed.child_env()
        r = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=60, env=env)
        self.assertEqual(r.returncode, 0, r.stderr)
        out = json.loads(r.stdout)
        self.assertEqual(out, {"installed": True, "role": "child", "docker_host": core.GUARD_DOCKER_HOST, "creds": [],
                               "docker": "blocked", "psycopg": "blocked", "mongo": "blocked", "write": "blocked"})

    def test_shell_child_reaches_only_fail_fast_shims(self):
        r = subprocess.run(["bash", "-c", "docker info; echo docker=$?; tasklist.exe; echo tasklist=$?"],
                           capture_output=True, text=True, timeout=60, env=failclosed.child_env())
        self.assertIn("docker=97", r.stdout)
        self.assertIn("tasklist=97", r.stdout)
        self.assertIn("fail-closed shim", r.stderr)

    def test_multiprocessing_spawn_child_is_guarded(self):
        import multiprocessing as mp
        ctx = mp.get_context("spawn")
        q = ctx.Queue()
        p = ctx.Process(target=_spawned_probe, args=(q,))
        p.start()
        result = q.get(timeout=60)
        p.join(timeout=60)
        self.assertEqual(result, {"installed": True, "role": "child", "docker": "blocked"})
        self.assertEqual(p.exitcode, 0)


def _spawned_probe(q):
    import failclosed_core as c
    out = {"installed": c.INSTALLED, "role": c.ROLE}
    with c.expect_block():
        try:
            subprocess.run(["docker", "ps"])
            out["docker"] = "NOT BLOCKED"
        except c.FailClosed:
            out["docker"] = "blocked"
    q.put(out)


# ------------------------------------------------------------------------------ fakes still work
class TestFakesStillWork(unittest.TestCase):
    def test_fake_docker_runner(self):
        from bench.e1 import environment as E
        run = _fake_run()
        ident = E.verify_identity(E.Docker(run=run))
        self.assertEqual(ident["project"], "dbresearch")
        self.assertTrue(run.calls)

    def test_fake_store(self):
        s = FakeStore(target="m2test_failclosed")
        self.assertEqual(load_dataset(s, CFG)["status"], "complete")

    def test_mocked_connections(self):
        from bench.db.connections import MongoSettings, PostgresSettings, connect_mongo, connect_postgres
        with mock.patch.dict(os.environ, DUMMY_CREDENTIALS), mock.patch("psycopg.connect") as pg, \
                mock.patch("pymongo.MongoClient") as mg:
            self.assertIs(connect_postgres(PostgresSettings.from_env()), pg.return_value)
            self.assertIs(connect_mongo(MongoSettings.from_env()), mg.return_value)
        self.assertEqual(failclosed.unexpected(), [])


# ------------------------------------------------------------------------------ integration modules
class TestIntegrationSkippedUnderGuard(unittest.TestCase):
    def run_class(self, cls):
        import io
        suite = unittest.defaultTestLoader.loadTestsFromTestCase(cls)
        return unittest.TextTestRunner(stream=io.StringIO(), verbosity=0).run(suite)

    def test_m2_integration_skipped_whatever_bench_db_tests_says(self):
        import test_db_integration as integ
        calls = []
        spy = lambda *a, **kw: calls.append(a)   # noqa: E731
        for value in ("postgres", "mongo", "all", "postgress"):
            with self.subTest(BENCH_DB_TESTS=value), mock.patch.dict(os.environ, {"BENCH_DB_TESTS": value}), \
                    mock.patch.object(integ, "_open", spy), mock.patch.object(integ, "_require_driver", spy):
                for cls in (integ.PostgresIntegration, integ.MongoIntegration):
                    r = self.run_class(cls)
                    self.assertEqual((len(r.skipped), len(r.errors), len(r.failures)), (1, 0, 0))
                    self.assertIn("fail-closed unit-test guard", r.skipped[0][1])
                    self.assertIn("separate authorised procedure", r.skipped[0][1])
        self.assertEqual(calls, [])

    def test_e1_integration_skipped_whatever_bench_e1_tests_says(self):
        import test_e1_integration as e1integ
        from bench.e1 import environment as E
        calls = []
        spy = lambda *a, **kw: calls.append(a)   # noqa: E731
        for value in ("postgres", "mongo", "all", "bogus"):
            with self.subTest(BENCH_E1_TESTS=value), \
                    mock.patch.dict(os.environ, {"BENCH_E1_TESTS": value, "BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED": "1"}), \
                    mock.patch.object(E, "Docker", spy), mock.patch.object(e1integ, "read_env_file", spy):
                for cls in (e1integ.PostgresE1Integration, e1integ.MongoE1Integration):
                    r = self.run_class(cls)
                    self.assertEqual((len(r.skipped), len(r.errors), len(r.failures)), (1, 0, 0))
                    self.assertIn("fail-closed unit-test guard", r.skipped[0][1])
        self.assertEqual(calls, [])

    def test_guard_skip_is_the_first_statement_of_set_up_class(self):
        for name in INTEGRATION_MODULES:
            tree = ast.parse((TESTS / name).read_text())
            base = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "_Base")
            setup = next(n for n in base.body if isinstance(n, ast.FunctionDef) and n.name == "setUpClass")
            body = [s for s in setup.body if not (isinstance(s, ast.Assign) and ast.unparse(s) == "cls.targets = []")]
            first = body[0]
            with self.subTest(module=name):
                self.assertIsInstance(first, ast.If)
                self.assertEqual(ast.unparse(first.test), "_unit_test_guard_active()")
                self.assertIn("SkipTest", ast.unparse(first.body[0]))

    def test_discovery_in_a_child_with_opt_ins_set_skips_without_connecting(self):
        """The same import path as `unittest discover`, in a guarded child that even receives
        BENCH_DB_TESTS=all and BENCH_E1_TESTS=all: every integration class is skipped."""
        env = failclosed.child_env({"BENCH_DB_TESTS": "all", "BENCH_E1_TESTS": "all"})
        r = subprocess.run([sys.executable, "-m", "unittest", "-v", "test_db_integration", "test_e1_integration"],
                           cwd=TESTS, capture_output=True, text=True, timeout=120, env=env)
        self.assertEqual(r.returncode, 0, r.stderr[-2000:])
        self.assertIn("OK (skipped=4)", r.stderr)
        self.assertEqual(r.stderr.count("fail-closed unit-test guard"), 4)
        self.assertNotIn("blocked attempts", r.stderr)          # the guard never had to refuse anything


# ------------------------------------------------------------------------------ incident replay
class TestIncidentReplay(BlockedMixin, unittest.TestCase):
    """Replays the 2026-12-05 incident path with every application-level gate defeated: the CLI is
    handed valid-looking approved counts, so only the boundary guard stands between the test and
    Docker / the databases."""

    def _defeat_gates(self, stack, mode):
        from bench.e1 import cli, orchestrate, planning
        counts = {"N_w": 200, "W": 1000, "calibration_sha256": "replay", "approved_by": "replay",
                  "approved_at": "replay", "warmup_mode": mode,
                  "q9_resolution": {"mode": mode, "approved_by": "replay"}}
        stack.enter_context(mock.patch.object(cli, "approved_counts", lambda *a, **kw: dict(counts)))
        for mod, name in ((orchestrate, "approved_counts"), (planning, "resolution_state")):
            if hasattr(mod, name):
                stack.enter_context(mock.patch.object(mod, name, lambda *a, **kw: dict(counts)))

    def test_cli_run_with_gates_defeated_is_stopped_at_docker(self):
        from contextlib import ExitStack
        from bench.e1 import cli
        for command in ("run", "run-cell"):
            for mode in ("restore", "reload"):
                with self.subTest(command=command, mode=mode), tempfile.TemporaryDirectory() as d, ExitStack() as st:
                    self._defeat_gates(st, mode)
                    st.enter_context(mock.patch("sys.stdout"))
                    engine = ["--engine", "postgres"] if command == "run" else []
                    exc = self.assertBlocked(lambda: cli.main(
                        ["--results-dir", d, command, *engine, "--size-kb", "4", "--depth", "3",
                         "--count", "20000", "--workload", "C", "--rep", "1", "--warmup-mode", mode]))
                    self.assertRegex(str(exc), r"blocked (docker|process)")

    def test_execute_run_with_fake_docker_is_stopped_at_the_database(self):
        from bench.e1 import environment as E
        from bench.e1 import orchestrate
        for mode in ("restore", "reload"):       # explicit; no mode is preferred
            run = _fake_run()                    # PostgreSQL "running", MongoDB "stopped": exclusive check passes
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d, \
                    mock.patch.dict(os.environ, DUMMY_CREDENTIALS), \
                    mock.patch.object(orchestrate, "docker_desktop_status", return_value={"status": "stub"}), \
                    mock.patch.object(orchestrate, "memory_precheck", return_value={}, create=True):
                exc = self.assertBlocked(lambda: orchestrate.execute_run(
                    engine="postgres", cfg=CFG, workload="C", rep=1, n_measured=200, n_warmup=1000,
                    kind="validation", warmup_mode=mode, manage_containers=False, results_base=Path(d),
                    docker=E.Docker(run=run), env_file="/nonexistent/.env"), "database")
                self.assertIn("PostgreSQL", str(exc))
                self.assertFalse(any(c[:2] == ["docker", "compose"] for c in run.calls))


# ------------------------------------------------------------------------------ coverage of the suite
class TestSuiteCoverage(unittest.TestCase):
    def test_every_unit_module_installs_the_guard_before_application_imports(self):
        for path in sorted(TESTS.glob("test_*.py")):
            if path.name in INTEGRATION_MODULES:
                continue
            tree = ast.parse(path.read_text())
            lines = [n.lineno for n in tree.body if isinstance(n, ast.Import) and n.names[0].name == "failclosed"]
            app = [n.lineno for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom)) and
                   (getattr(n, "module", None) or n.names[0].name).split(".")[0] in ("bench", "m2_fakes", "test_db_integration")]
            with self.subTest(module=path.name):
                self.assertTrue(lines, "missing `import failclosed`")
                self.assertTrue(not app or lines[0] < min(app), "failclosed must be imported first")

    def test_integration_modules_do_not_import_the_guard(self):
        for name in INTEGRATION_MODULES:
            self.assertNotIn("import failclosed", (TESTS / name).read_text())

    def test_python_and_shell_children_use_child_env(self):
        for path in sorted(TESTS.glob("test_*.py")):
            tree = ast.parse(path.read_text())
            deliberate = {id(n) for lam in ast.walk(tree) if isinstance(lam, ast.Lambda) for n in ast.walk(lam.body)}
            for node in ast.walk(tree):
                if id(node) in deliberate:       # lambdas handed to assertBlocked: attempts the guard must refuse
                    continue
                if not (isinstance(node, ast.Call) and ast.unparse(node.func) in
                        ("subprocess.run", "subprocess.Popen", "subprocess.check_output", "subprocess.call")):
                    continue
                argv = ast.unparse(node.args[0]) if node.args else ""
                if not (argv.startswith("[sys.executable") or argv.startswith("['bash'") or argv.startswith('["bash"')):
                    continue
                env = next((ast.unparse(k.value) for k in node.keywords if k.arg == "env"), "")
                with self.subTest(module=path.name, line=node.lineno):
                    self.assertTrue("child_env" in env or env == "env", f"{argv[:60]} env={env!r}")


# ------------------------------------------------------------------------------ repository state
class TestRepositoryFingerprint(unittest.TestCase):
    def test_env_file_is_fingerprinted_by_metadata_only(self):
        fp = core.BASELINE
        if ".env" in fp["files"]:
            self.assertTrue(fp["files"][".env"].startswith("meta:"))
        self.assertNotIn(".git/HEAD", fp["files"])

    def test_change_detection(self):
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "a.txt").write_text("1")
            before = core.fingerprint(Path(d))
            (Path(d) / "a.txt").write_text("2")
            (Path(d) / "b.txt").write_text("new")
            diff = core.diff_fingerprints(before, core.fingerprint(Path(d)))
        self.assertEqual([x.split(":")[0] for x in diff], ["a.txt", "b.txt"])

    def test_repository_unchanged_so_far(self):
        self.assertEqual(core.diff_fingerprints(core.BASELINE, core.fingerprint()), [])


if __name__ == "__main__":
    unittest.main()
