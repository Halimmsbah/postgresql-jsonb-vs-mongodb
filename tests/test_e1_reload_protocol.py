"""Q9 = reload protocol of execute_run (docs/decisions/M3_E1_Q9_resolution.md), with in-memory fakes.

Sequence per run and engine: reload -> validate -> stabilize -> warm-up (own BLAKE2b phase salt,
same workload mix) -> measured phase on the same session, with no reset of any kind in between.
Post-run verification replays the warm-up AND the measured updates. No Docker, no database:
environment, monitor, store and session are in-memory stand-ins, and the fail-closed guard is
active.
"""
from __future__ import annotations

import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from m2_fakes import FakeStore  # noqa: E402

from bench.e1 import orchestrate  # noqa: E402
from bench.e1.schedule import BLOCK, WORKLOADS, Schedule  # noqa: E402
from bench.e1.verify import check_final_state, replay, state_digest  # noqa: E402
from bench.generator import load_config  # noqa: E402

CFG = load_config(size_kb=1, depth=1, count=1000)
N, W = 200, 1000
RESET_EVENTS = {"store.prepare(reset)", "session.stabilize", "session.open", "session.close"}


class FakeSession:
    """E1 session over a FakeStore; logs every call into a shared event list."""

    def __init__(self, store, events):
        self.store, self.events = store, events
        self.events.append("session.open")

    def prepare(self, op, cfg):
        return op

    def read(self, op):
        self.events.append("read")
        return self.store.get_document(op.doc_id)

    def update(self, op):
        self.events.append("update")
        return self.store.apply_update(op.doc_id, op.update_op, op.value, CFG)

    def settings(self):
        return {"fake": True}

    def stabilize(self):
        self.events.append("session.stabilize")
        return {"fake": True}

    def diagnostics(self):
        self.events.append("session.diagnostics")
        return {}

    def transaction_idle(self):
        return True

    def close(self):
        self.events.append("session.close")


class LoggingStore(FakeStore):
    def __init__(self, events, **kw):
        super().__init__(**kw)
        self.events = events

    def prepare(self, reset=False):
        self.events.append("store.prepare(reset)" if reset else "store.prepare")
        super().prepare(reset)


class FakeMonitor:
    def __init__(self, *a, **kw):
        self.exitcode, self.cgroup_found = 0, True

    def start(self):
        return self

    def stop(self):
        return []


class FakeDocker:
    log: list = []


def run(engine, workload, mode="reload"):
    """One execute_run with fakes; returns (record, events, store)."""
    events = []
    target = f"e1test_s{CFG.size_kb}kb_d{CFG.depth}"
    store = LoggingStore(events, target=target, engine=engine)
    sessions = []

    def open_session(eng, tgt):
        sessions.append(FakeSession(store, events))
        return sessions[-1]

    with tempfile.TemporaryDirectory() as d, \
            mock.patch.object(orchestrate, "environment_record", return_value={}), \
            mock.patch.object(orchestrate, "verify_identity", return_value={"services": {engine: {"id": "x"}}}), \
            mock.patch.object(orchestrate, "docker_desktop_status", return_value={"status": "verified_closed"}), \
            mock.patch.object(orchestrate, "confirm_exclusive", return_value={}), \
            mock.patch.object(orchestrate, "memory_precheck", return_value={}), \
            mock.patch.object(orchestrate, "Monitor", FakeMonitor), \
            mock.patch.object(orchestrate, "evaluate", return_value={"valid": True, "invalid_reasons": [],
                                                                     "warnings": []}), \
            mock.patch.object(orchestrate, "open_store", lambda eng, tgt: store), \
            mock.patch.object(orchestrate, "open_session", open_session):
        _, rec = orchestrate.execute_run(engine=engine, cfg=CFG, workload=workload, rep=1, n_measured=N,
                                         n_warmup=W, kind="validation", warmup_mode=mode, manage_containers=False,
                                         results_base=Path(d), docker=FakeDocker(), env_file="/nonexistent/.env")
    rec["_sessions"] = len(sessions)
    return rec, events, store


def op_events(events):
    return [i for i, e in enumerate(events) if e in ("read", "update")]


class TestOperationOrdering(unittest.TestCase):
    def test_reload_validate_stabilize_warmup_measure_without_reset(self):
        for engine in ("postgres", "mongo"):
            for workload in WORKLOADS:
                with self.subTest(engine=engine, workload=workload):
                    rec, events, _ = run(engine, workload)
                    self.assertNotIn("abort_reason", rec, rec.get("abort_reason"))
                    self.assertIn(rec["status"], ("accepted", "flagged"), rec.get("failures"))   # tiny runs are < 30 s
                    self.assertEqual(rec["failures"], [])
                    ops = op_events(events)
                    self.assertEqual(len(ops), W + N)
                    first_warm, last_warm, first_meas = ops[0], ops[W - 1], ops[W]
                    before = events[:first_warm]
                    # exactly one reload, then one session, one stabilization, all before the warm-up
                    self.assertEqual(before.count("store.prepare(reset)"), 1)
                    self.assertEqual(before.count("session.open"), 1)
                    self.assertEqual(before.count("session.stabilize"), 1)
                    self.assertLess(before.index("store.prepare(reset)"), before.index("session.stabilize"))
                    # between warm-up and measured phase: no reset, reconnect or stabilization;
                    # one diagnostics snapshot only
                    between = events[last_warm + 1:first_meas]
                    self.assertFalse(RESET_EVENTS & set(between), between)
                    self.assertEqual(between, ["session.diagnostics"])
                    # same session for both phases; nothing resets the target anywhere after the load
                    self.assertEqual(rec["_sessions"], 1)
                    self.assertEqual(events.count("store.prepare(reset)"), 1)
                    self.assertEqual(rec["warmup_state"]["mode"], "reload")
                    self.assertFalse(rec["warmup_state"]["reset_between_warmup_and_measurement"])
                    self.assertTrue(rec["warmup_state"]["same_session"])
                    self.assertTrue(rec["dataset_validation"]["passed"])        # count, ids, checksum
                    self.assertEqual(rec["dataset_validation"]["ids"]["count"], CFG.count)

    def test_warmup_excluded_from_measured_statistics(self):
        rec, _, _ = run("postgres", "A")
        self.assertEqual(rec["statistics"]["operations"], N)
        self.assertEqual(rec["warmup_checks"]["operations"], W)

    def test_warmup_uses_the_same_mix_as_the_measured_workload(self):
        for workload, (reads, updates) in WORKLOADS.items():
            with self.subTest(workload=workload):
                rec, _, _ = run("mongo", workload)
                wc = rec["warmup_checks"]
                self.assertEqual((wc["reads"], wc["updates"]["updates"]), (W * reads // BLOCK, W * updates // BLOCK))
                self.assertTrue(wc["updates"]["passed"])
                self.assertEqual(rec["post_checks"]["updates"]["updates"], N * updates // BLOCK)


class TestDeterministicWarmupState(unittest.TestCase):
    def test_separate_salts_and_identical_schedules_for_both_engines(self):
        w = Schedule(CFG.seed, "A", "warmup", CFG.count, CFG.statuses)
        m = Schedule(CFG.seed, "A", "measure", CFG.count, CFG.statuses)
        self.assertNotEqual(w.digest(W), m.digest(W))                   # independent streams
        self.assertNotEqual([o.line() for o in w.ops(N)], [o.line() for o in m.ops(N)])
        recs = [run(engine, "A")[0] for engine in ("postgres", "mongo")]
        for key in ("warmup", "measure"):
            self.assertEqual(recs[0]["schedules"][key]["sha256"], recs[1]["schedules"][key]["sha256"])
        self.assertEqual(recs[0]["warmup_state"]["expected_state_sha256"],
                         recs[1]["warmup_state"]["expected_state_sha256"])
        expected = replay(CFG, [w.ops(W)])
        self.assertEqual(recs[0]["warmup_state"]["expected_state_sha256"], state_digest(expected))
        self.assertEqual(recs[0]["warmup_state"]["expected_touched_documents"], len(expected))

    def test_expected_state_is_reproducible_and_empty_for_c(self):
        self.assertEqual(run("postgres", "B")[0]["warmup_state"]["expected_state_sha256"],
                         run("postgres", "B")[0]["warmup_state"]["expected_state_sha256"])
        self.assertEqual(run("postgres", "C")[0]["warmup_state"]["expected_touched_documents"], 0)

    def test_state_digest_is_order_independent(self):
        self.assertEqual(state_digest({1: ["a", 2], 3: ["b", 4]}), state_digest({3: ["b", 4], 1: ["a", 2]}))
        self.assertNotEqual(state_digest({1: ["a", 2]}), state_digest({1: ["a", 3]}))


class TestFinalStateVerification(unittest.TestCase):
    def test_final_state_replays_warmup_and_measured_updates(self):
        rec, _, store = run("postgres", "A")
        fs = rec["post_checks"]["final_state"]
        self.assertTrue(fs["passed"])
        self.assertEqual(fs["replayed_phases"], ["warmup", "measure"])
        w = Schedule(CFG.seed, "A", "warmup", CFG.count, CFG.statuses).ops(W)
        m = Schedule(CFG.seed, "A", "measure", CFG.count, CFG.statuses).ops(N)
        self.assertEqual(fs["touched_documents"], len(replay(CFG, [w, m])))
        # the warm-up updates persist: replaying the measured phase alone does not match
        self.assertFalse(check_final_state(store, CFG, replay(CFG, [m]))["passed"])

    def test_a_wrong_final_document_is_detected(self):
        _, _, store = run("mongo", "B")
        w = Schedule(CFG.seed, "B", "warmup", CFG.count, CFG.statuses).ops(W)
        m = Schedule(CFG.seed, "B", "measure", CFG.count, CFG.statuses).ops(N)
        state = replay(CFG, [w, m])
        self.assertTrue(check_final_state(store, CFG, state)["passed"])
        doc_id = sorted(state)[0]
        store.apply_update(doc_id, "increment_counter", None, CFG)       # one stray write
        out = check_final_state(store, CFG, state)
        self.assertFalse(out["passed"])
        self.assertEqual(out["update_field_mismatches"]["first"], [doc_id])

    def test_restore_mode_still_verifies_measured_updates_only(self):
        rec, events, _ = run("postgres", "A", mode="restore")
        self.assertIn(rec["status"], ("accepted", "flagged"), rec.get("failures"))   # tiny runs are < 30 s
        self.assertEqual(rec["failures"], [])
        self.assertEqual(rec["post_checks"]["final_state"]["replayed_phases"], ["measure"])
        self.assertTrue(rec["warmup_state"]["passed"])


class TestRecording(unittest.TestCase):
    def test_warmup_and_measurement_activity_recorded(self):
        pg, _, _ = run("postgres", "A")
        av = pg["physical_summary"]["autovacuum"]
        for key in ("overlapped_warmup", "count_delta_during_warmup", "overlapped_measurement",
                    "count_delta_during_measurement"):
            self.assertIn(key, av)
        self.assertEqual(len(pg["physical_summary"]["warmup_window_epoch"]), 2)
        mg, _, _ = run("mongo", "A")
        self.assertIn("checkpoints_during_warmup", mg["physical_summary"])
        self.assertIn("checkpoints_during_measurement", mg["physical_summary"])
        self.assertEqual(mg["warmup_checks"]["updates"]["updates"], W // 2)


if __name__ == "__main__":
    unittest.main()
