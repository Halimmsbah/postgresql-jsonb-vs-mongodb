"""E1 timed loop with a mocked clock, and statistics thresholds."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.e1.runner import run_phase  # noqa: E402
from bench.e1.schedule import Schedule  # noqa: E402
from bench.e1.stats import latency_summary, phase_statistics  # noqa: E402
from bench.generator import load_config  # noqa: E402

CFG = load_config(size_kb=1, depth=3, count=1000)


class FakeClock:
    def __init__(self):
        self.t = 1_000

    def __call__(self):
        self.t += 1                 # every clock read costs 1 ns (loop overhead)
        return self.t


class FakeSession:
    READ_NS, UPDATE_NS = 500, 3_000

    def __init__(self, clock, fail_at=None):
        self.clock, self.fail_at, self.events, self.calls = clock, fail_at, [], 0

    def prepare(self, op, cfg):
        self.events.append(("prepare", op.index))
        return op

    def read(self, op):
        self._step("read", op, self.READ_NS)
        return {"doc_id": op.doc_id}

    def update(self, op):
        self._step("update", op, self.UPDATE_NS)
        return 1

    def _step(self, kind, op, ns):
        if self.fail_at is not None and self.calls == self.fail_at:
            raise RuntimeError("connection lost")
        self.calls += 1
        self.events.append((kind, op.index))
        self.clock.t += ns


class TestRunPhase(unittest.TestCase):
    def setUp(self):
        self.ops = Schedule(1, "A", "measure", CFG.count, CFG.statuses).ops(400)

    def test_latency_is_exactly_the_database_call(self):
        clock = FakeClock()
        r = run_phase(FakeSession(clock), self.ops, CFG, "measure", clock=clock, epoch=lambda: 0.0)
        for i, op in enumerate(self.ops):
            expected = (FakeSession.UPDATE_NS if op.kind == "update" else FakeSession.READ_NS) + 1
            self.assertEqual(int(r.latency_ns[i]), expected)   # +1: the second clock read itself
        self.assertEqual(r.n_completed, 400)
        self.assertGreater(r.wall_ns, r.sum_latency_ns)          # wall includes loop overhead

    def test_requests_prepared_before_first_operation(self):
        clock = FakeClock()
        s = FakeSession(clock)
        run_phase(s, self.ops, CFG, "measure", clock=clock)
        kinds = [e[0] for e in s.events]
        first_db = min(i for i, k in enumerate(kinds) if k != "prepare")
        self.assertEqual(kinds[:first_db], ["prepare"] * 400)
        self.assertNotIn("prepare", kinds[first_db:])

    def test_sampling_and_match_counts(self):
        clock = FakeClock()
        r = run_phase(FakeSession(clock), self.ops, CFG, "measure", clock=clock)
        reads = [i for i, op in enumerate(self.ops) if op.kind == "read"]
        self.assertEqual([i for i, _ in r.sampled_reads], reads[::100])
        for i, op in enumerate(self.ops):
            self.assertEqual(int(r.matched[i]), 1 if op.kind == "update" else -1)

    def test_error_aborts_and_is_recorded(self):
        clock = FakeClock()
        r = run_phase(FakeSession(clock, fail_at=37), self.ops, CFG, "measure", clock=clock)
        self.assertEqual(r.n_completed, 37)
        self.assertIn("connection lost", r.error)


class TestStats(unittest.TestCase):
    def test_percentile_thresholds(self):
        self.assertEqual(latency_summary(np.arange(199, dtype=np.int64) * 1000)["p95_ms"], "unavailable")
        s = latency_summary(np.arange(200, dtype=np.int64) * 1000)
        self.assertAlmostEqual(s["p95_ms"], np.percentile(np.arange(200) / 1000, 95, method="linear"))
        self.assertEqual(s["p99_ms"], "unavailable")
        s = latency_summary(np.arange(1000, dtype=np.int64) * 1000)
        self.assertAlmostEqual(s["p99_ms"], np.percentile(np.arange(1000) / 1000, 99, method="linear"))
        self.assertEqual(s["percentile_method"], "numpy linear")

    def test_phase_statistics(self):
        ops = Schedule(1, "B", "measure", CFG.count, CFG.statuses).ops(1000)
        clock = FakeClock()
        r = run_phase(FakeSession(clock), ops, CFG, "measure", clock=clock)
        st = phase_statistics(r, ops)
        self.assertEqual((st["operations"], st["reads"], st["updates"]), (1000, 950, 50))
        self.assertAlmostEqual(st["throughput_ops_s"], 1000 / (r.wall_ns / 1e9))
        self.assertEqual(st["latency"]["update"]["p95_ms"], "unavailable")   # only 50 updates
        self.assertNotEqual(st["latency"]["read"]["p95_ms"], "unavailable")
        self.assertEqual(st["latency"]["read"]["p99_ms"], "unavailable")    # 950 < 1000


if __name__ == "__main__":
    unittest.main()
