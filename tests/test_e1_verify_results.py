"""Post-run verification (replay, restore plan, final state), raw result files, target safety,
opt-in M2 changes, CLI guards, and abort records."""
from __future__ import annotations

import copy
import gzip
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))

from m2_fakes import FakeStore  # noqa: E402

from bench.db.base import UnsafeResetError, check_resettable, resettable  # noqa: E402
from bench.db.loader import load_dataset  # noqa: E402
from bench.e1.results import list_runs, verify_checksums, write_run  # noqa: E402
from bench.e1.runner import run_phase  # noqa: E402
from bench.e1.schedule import Schedule  # noqa: E402
from bench.e1.targets import check_e1_target, e1_target  # noqa: E402
from bench.e1.verify import check_final_state, check_sampled_reads, check_updates, replay, restore_plan  # noqa: E402
from bench.generator import apply_update, field_path, get_path, load_config, make_doc  # noqa: E402

CFG = load_config(size_kb=1, depth=3, count=1000)


class StoreSession:
    """Adapter: E1 session interface on top of the in-memory FakeStore (M2 semantics)."""
    engine = "postgres"

    def __init__(self, store):
        self.store = store

    def prepare(self, op, cfg):
        return op

    def read(self, op):
        return self.store.get_document(op.doc_id)

    def update(self, op):
        return self.store.apply_update(op.doc_id, op.update_op, op.value, CFG)


def loaded():
    s = FakeStore(target="m2test_e1", engine="postgres")
    load_dataset(s, CFG, batch_size=500)
    return s


class TestReplayAndRestore(unittest.TestCase):
    def test_replay_matches_m1_semantics(self):
        ops = Schedule(5, "A", "measure", CFG.count, CFG.statuses).ops(2000)
        state = replay(CFG, [ops])
        docs = {}
        for op in ops:
            if op.kind == "update":
                d = docs.setdefault(op.doc_id, make_doc(op.doc_id, CFG))
                apply_update(d, CFG, op.update_op, op.value)
        for i, d in docs.items():
            self.assertEqual(state[i], [get_path(d, field_path(3, "status")), get_path(d, field_path(3, "counter"))])

    def test_warmup_restore_returns_store_to_generator_state(self):
        store = loaded()
        sess = StoreSession(store)
        warm = Schedule(5, "A", "warmup", CFG.count, CFG.statuses).ops(1000)
        r = run_phase(sess, warm, CFG, "warmup")
        self.assertTrue(check_updates(r)["passed"])
        plan = restore_plan(CFG, replay(CFG, [warm]))
        self.assertGreater(len(plan), 0)
        self.assertTrue(all(name in ("set_status", "set_counter") for _, name, _ in plan))
        for doc_id, name, value in plan:
            store.apply_update(doc_id, name, value, CFG)
        for i in range(CFG.count):
            self.assertEqual(store.get_document(i), make_doc(i, CFG))

    def test_final_state_and_sampled_reads(self):
        store = loaded()
        ops = Schedule(5, "B", "measure", CFG.count, CFG.statuses).ops(2000)
        r = run_phase(StoreSession(store), ops, CFG, "measure")
        self.assertTrue(check_updates(r)["passed"])
        self.assertTrue(check_sampled_reads(r, ops, CFG, "postgres")["passed"])
        fs = check_final_state(store, CFG, replay(CFG, [ops]))
        self.assertTrue(fs["passed"], fs)
        # a single wrong counter is detected
        victim = next(op.doc_id for op in ops if op.kind == "update")
        node = store.docs[victim]["l2"]["l3"]
        node["counter"] = 100_001 if node["counter"] != 100_001 else 100_002
        self.assertFalse(check_final_state(store, CFG, replay(CFG, [ops]))["passed"])

    def test_sampled_read_problems_detected(self):
        ops = Schedule(5, "C", "measure", CFG.count, CFG.statuses).ops(200)
        good = run_phase(StoreSession(loaded()), ops, CFG, "measure")
        bad = copy.deepcopy(good)
        bad.sampled_reads[0] = (bad.sampled_reads[0][0], None)
        self.assertFalse(check_sampled_reads(bad, ops, CFG, "postgres")["passed"])
        wrong = copy.deepcopy(good)
        i, doc = wrong.sampled_reads[1]
        doc["l2"]["l3"]["category"] = "c9999"
        self.assertFalse(check_sampled_reads(wrong, ops, CFG, "postgres")["passed"])
        # MongoDB reads project out _id: the body-only payload passes for both engines ...
        self.assertTrue(check_sampled_reads(good, ops, CFG, "mongo")["passed"])
        # ... and any payload that still carries _id (projection missing) fails, right or wrong id
        for delta in (0, 1):
            with_id = copy.deepcopy(good)
            with_id.sampled_reads = [(i, {"_id": ops[i].doc_id + delta, **d}) for i, d in good.sampled_reads]
            res = check_sampled_reads(with_id, ops, CFG, "mongo")
            self.assertFalse(res["passed"])
            self.assertIn("contains _id", res["first"][0]["problem"])
        # a different document's body (wrong id served) is caught by the content check
        swapped = copy.deepcopy(good)
        i0 = swapped.sampled_reads[0][0]
        swapped.sampled_reads[0] = (i0, make_doc((ops[i0].doc_id + 1) % CFG.count, CFG))
        self.assertFalse(check_sampled_reads(swapped, ops, CFG, "mongo")["passed"])

    def test_unmatched_update_detected(self):
        ops = Schedule(5, "A", "measure", CFG.count, CFG.statuses).ops(100)
        r = run_phase(StoreSession(loaded()), ops, CFG, "measure")
        r.matched[next(i for i, o in enumerate(ops) if o.kind == "update")] = 0
        self.assertFalse(check_updates(r)["passed"])


class TestResults(unittest.TestCase):
    def test_write_verify_immutable_and_reproducible(self):
        ops = Schedule(5, "B", "measure", CFG.count, CFG.statuses).ops(100)
        r = run_phase(StoreSession(loaded()), ops, CFG, "measure")
        with tempfile.TemporaryDirectory() as d:
            rec = {"status": "accepted", "engine": "postgres", "workload": "B"}
            f = write_run("validation", "rid1", rec, [(r, ops)], [["1", "2"]], ["a", "b"], base=Path(d))
            self.assertTrue(verify_checksums(f))
            self.assertEqual(sorted(p.name for p in f.iterdir()),
                             ["SHA256SUMS", "latencies.csv.gz", "resources.csv.gz", "run.json"])
            lines = gzip.decompress((f / "latencies.csv.gz").read_bytes()).decode().splitlines()
            self.assertEqual(len(lines), 101)
            self.assertTrue(all(not os.access(p, os.W_OK) or os.geteuid() == 0 for p in f.iterdir()))
            with self.assertRaises(FileExistsError):
                write_run("validation", "rid1", rec, [(r, ops)], [], ["a"], base=Path(d))
            f2 = write_run("validation", "rid2", rec, [(r, ops)], [["1", "2"]], ["a", "b"], base=Path(d))
            self.assertEqual((f / "latencies.csv.gz").read_bytes(), (f2 / "latencies.csv.gz").read_bytes())
            self.assertEqual({x["run_id"] for x in list_runs(Path(d))}, {"rid1", "rid2"})


class TestTargetsAndM2(unittest.TestCase):
    def test_e1_target_names(self):
        self.assertEqual(e1_target(16, 5), "e1test_s16kb_d5")
        for bad in ("m2test_d3_plan", "benchmark_documents", "m2test_x", "e1test_", "E1test_x", "e1test_x;drop"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_e1_target(bad)

    def test_reset_allowlist(self):
        self.assertTrue(resettable("e1test_s4kb_d3"))
        self.assertTrue(resettable("m2test_abc"))           # unchanged M2 behaviour
        self.assertTrue(resettable("benchmark_documents"))
        for name in ("e1_s4kb", "results", "benchmark_documents_v2", "xe1test_a", "m2test_d3_plan"):
            with self.subTest(name=name):
                self.assertFalse(resettable(name))
                with self.assertRaises(UnsafeResetError):
                    check_resettable(name)

    def test_mongo_store_write_concern_is_opt_in(self):
        from bench.db.connections import MongoSettings
        from bench.db.mongo import MongoStore
        env = {"MONGO_INITDB_ROOT_USERNAME": "u", "MONGO_INITDB_ROOT_PASSWORD": "p"}
        plain = MongoStore(MongoSettings.from_env(env), target="m2test_a", client=mock.MagicMock())
        self.assertIsNone(plain.write_concern_document)
        client = mock.MagicMock()
        client.__getitem__.return_value.__getitem__.return_value.with_options.return_value.write_concern.document = \
            {"w": 1, "j": True}
        wc = object()
        s = MongoStore(MongoSettings.from_env(env), target="e1test_a", client=client, write_concern=wc)
        self.assertEqual(s.write_concern_document, {"w": 1, "j": True})
        self.assertIs(client.__getitem__.return_value.__getitem__.return_value.with_options.call_args.kwargs["write_concern"], wc)

    def test_loader_records_write_concern_only_when_set(self):
        s = FakeStore(target="m2test_a")
        self.assertNotIn("write_concern", load_dataset(s, CFG))
        s2 = FakeStore(target="e1test_a")
        s2.write_concern_document = {"w": 1, "j": True}
        meta = load_dataset(s2, CFG)
        self.assertEqual(meta["write_concern"], {"w": 1, "j": True})
        self.assertIn("explicit write concern", meta["method"])


RUN_ARGS = ["--engine", "postgres", "--size-kb", "4", "--depth", "3", "--count", "20000", "--workload", "A",
            "--rep", "1"]
CELL_ARGS = RUN_ARGS[2:]                       # run-cell runs both engines: no --engine


def _must_not_run(name, calls):
    """Stand-in for execute_run / run_cell / store constructors: records the call and raises FailClosed
    (a BaseException, so application code cannot swallow it)."""
    def stub(*a, **kw):
        calls.append(name)
        raise failclosed.FailClosed(f"unit test reached {name}")
    return stub


class TestCliAndAbort(unittest.TestCase):
    def _cli(self, *args):
        # guarded child: no credentials, no Docker access, unreachable databases, temporary results only
        return subprocess.run([sys.executable, "-m", "bench.e1", *args], cwd=ROOT, capture_output=True, text=True,
                              timeout=120, env=failclosed.child_env())

    def test_m2_cli_unchanged(self):
        out = subprocess.run([sys.executable, "-m", "bench.db", "--help"], cwd=ROOT, capture_output=True, text=True,
                             env=failclosed.child_env()).stdout
        self.assertIn("{load,status,validate,queries,storage,compare}", out)

    def test_measured_run_has_no_count_override_and_requires_mode(self):
        from bench.e1 import cli
        r = self._cli("run", "--help")
        self.assertNotIn("--n ", r.stdout)
        self.assertIn("--warmup-mode", r.stdout)
        # parsed in-process: a missing --warmup-mode is an argparse error, nothing is executed
        with mock.patch("sys.stderr"), self.assertRaises(SystemExit) as cm:
            cli.build_parser().parse_args(["run", *RUN_ARGS])
        self.assertEqual(cm.exception.code, 2)          # --warmup-mode is required

    def test_run_refused_without_approved_calibration(self):
        """R2b regression: no calibration, recorded but unapproved, approved then modified -> refused for
        both warm-up modes, before anything is executed (execute_run/run_cell/Docker are stand-ins that
        fail closed if reached)."""
        from bench.e1 import cli, orchestrate, planning
        rates = {"postgres": 500.0, "mongo": 700.0}

        def none(path):
            pass

        def unapproved(path):      # calibration files written directly: independent of the recording API
            data = {"version": 1, "reference": dict(planning.REFERENCE), "approval": None,
                    "workloads": {w: {**planning.calibrated_counts(rates), "provisional": {"n": 2000}}
                                  for w in planning.WORKLOADS}}
            planning.save_calibration(data, path)
            return data

        def modified(path):
            data = unapproved(path)
            data["approval"] = {"approved_by": "Researcher", "approved_at": "2026-12-05T00:00:00+0000",
                                "content_sha256": planning._file_digest(data)}
            planning.save_calibration(data, path)
            data = json.loads(path.read_text())
            data["workloads"]["A"]["N_w"] += 1           # changed after approval
            path.write_text(json.dumps(data))

        for variant, prepare in (("none", none), ("unapproved", unapproved), ("modified", modified)):
            for mode in ("restore", "reload"):
                for command in ("run", "run-cell"):
                    with self.subTest(variant=variant, mode=mode, command=command), \
                            tempfile.TemporaryDirectory() as d:
                        cal, calls = Path(d) / "cal.json", []
                        prepare(cal)
                        with mock.patch.object(planning, "CALIBRATION_FILE", cal), \
                                mock.patch.object(orchestrate, "execute_run", _must_not_run("execute_run", calls)), \
                                mock.patch.object(orchestrate, "run_cell", _must_not_run("run_cell", calls)), \
                                mock.patch("sys.stderr"):
                            args = RUN_ARGS if command == "run" else CELL_ARGS
                            rc = cli.main(["--results-dir", d, command, *args, "--warmup-mode", mode])
                        self.assertEqual(rc, 2)
                        self.assertEqual(calls, [])
                        self.assertFalse((Path(d) / "raw").exists())

    def test_plan_written_once(self):
        with tempfile.TemporaryDirectory() as d:
            self.assertEqual(self._cli("--results-dir", d, "plan", "--plan-seed", "11").returncode, 0)
            plan = json.loads((Path(d) / "plans" / "plan_seed11.json").read_text())
            self.assertEqual(len(plan["runs"]), 162)
            self.assertEqual(self._cli("--results-dir", d, "plan", "--plan-seed", "11").returncode, 2)

    def test_abort_is_written_not_discarded(self):
        from bench.e1 import orchestrate
        from bench.e1.environment import Docker
        failing = Docker(run=lambda argv, **kw: subprocess.CompletedProcess(argv, 1, "", "cannot connect"))
        calls = []
        for mode in ("restore", "reload"):          # the mode is always explicit; both behave the same here
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as d, \
                    mock.patch.object(orchestrate, "docker_desktop_status", return_value={"closed": True, "method": "stub"}), \
                    mock.patch.object(orchestrate, "wait_ready", _must_not_run("wait_ready", calls), create=True), \
                    mock.patch.object(orchestrate, "open_store", _must_not_run("open_store", calls)), \
                    mock.patch.object(orchestrate, "open_session", _must_not_run("open_session", calls)):
                folder, rec = orchestrate.execute_run(engine="postgres", cfg=CFG, workload="C", rep=1, n_measured=200,
                                                      n_warmup=1000, kind="validation", warmup_mode=mode,
                                                      results_base=Path(d), docker=failing,
                                                      env_file="/nonexistent/.env")
                self.assertEqual(rec["status"], "aborted")
                self.assertEqual(rec["warmup_mode"], mode)
                self.assertIn("docker info failed", rec["abort_reason"])
                self.assertTrue(verify_checksums(folder))
                self.assertEqual(json.loads((folder / "run.json").read_text())["status"], "aborted")
        self.assertEqual(calls, [])

    def test_run_cell_order_and_extra_kept_for_both_engines(self):
        from bench.e1 import orchestrate
        calls = []

        def fake(**kw):
            calls.append((kw["engine"], kw["extra"]))
            return Path("/x"), {"status": "accepted"}
        with mock.patch.object(orchestrate, "execute_run", side_effect=fake):
            orchestrate.run_cell(cfg=CFG, workload="A", rep=2, n_measured=20, n_warmup=1000, kind="raw",
                                 warmup_mode="restore", extra={"plan_seed": 7})
        self.assertEqual(calls, [("mongo", {"plan_seed": 7, "engine_slot": 1}),
                                 ("postgres", {"plan_seed": 7, "engine_slot": 2})])

    def test_run_cell_stops_after_abort(self):
        from bench.e1 import orchestrate
        with mock.patch.object(orchestrate, "execute_run", return_value=(Path("/x"), {"status": "aborted"})) as m:
            out = orchestrate.run_cell(cfg=CFG, workload="A", rep=1, n_measured=20, n_warmup=1000, kind="raw",
                                       warmup_mode="restore")
        self.assertEqual((len(out), m.call_count), (1, 1))


if __name__ == "__main__":
    unittest.main()
