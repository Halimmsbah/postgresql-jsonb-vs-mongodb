"""E1 schedules: determinism, engine independence, block ratios, update selection, warm-up formula."""
from __future__ import annotations

import os
import subprocess
import sys
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.e1.schedule import BLOCK, UPDATE_OPS, WORKLOADS, Schedule, check_count, warmup_count  # noqa: E402
from bench.generator import load_config  # noqa: E402
from bench.generator.domains import is_valid_counter  # noqa: E402

CFG = load_config(size_kb=4, depth=3, count=20_000)


def sched(workload="A", phase="measure", seed=42, count=20_000):
    return Schedule(seed, workload, phase, count, CFG.statuses)


class TestDeterminism(unittest.TestCase):
    def test_same_inputs_same_ops(self):
        self.assertEqual(sched().ops(2000), sched().ops(2000))
        self.assertEqual(sched().digest(2000), sched().digest(2000))

    def test_random_access_equals_sequence(self):
        s = sched()
        seq = s.ops(500)
        for i in (0, 19, 20, 257, 499):
            self.assertEqual(sched().op(i), seq[i])

    def test_independent_of_python_hash_seed(self):
        code = ("import sys; sys.path.insert(0, %r); from bench.e1.schedule import Schedule; "
                "print(Schedule(42, 'B', 'measure', 20000, ('queued','active','review','closed','frozen')).digest(3000))"
                % str(ROOT))
        digests = {subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True,
                                  env=failclosed.child_env({"PYTHONHASHSEED": str(h)})).stdout.strip() for h in (0, 1, 12345)}
        self.assertEqual(len(digests), 1)
        self.assertEqual(digests.pop(), sched("B").digest(3000))

    def test_seed_workload_phase_change_schedule(self):
        base = sched().digest(500)
        for other in (sched(seed=43), sched(workload="B"), sched(phase="warmup")):
            self.assertNotEqual(other.digest(500), base)

    def test_no_engine_input(self):
        # The schedule API has no engine parameter: both engines necessarily receive identical operations.
        import inspect
        self.assertNotIn("engine", inspect.signature(Schedule).parameters)
        self.assertNotIn("engine", inspect.signature(Schedule.op).parameters)


class TestBlocks(unittest.TestCase):
    def test_exact_ratio_in_every_block(self):
        for w, (reads, updates) in WORKLOADS.items():
            ops = sched(w).ops(BLOCK * 200)
            for b in range(200):
                block = ops[b * BLOCK:(b + 1) * BLOCK]
                with self.subTest(workload=w, block=b):
                    self.assertEqual(sum(o.kind == "update" for o in block), updates)
                    self.assertEqual(sum(o.kind == "read" for o in block), reads)

    def test_update_positions_vary_between_blocks(self):
        ops = sched("B").ops(BLOCK * 100)
        positions = {next(i % BLOCK for i, o in enumerate(ops[b * BLOCK:(b + 1) * BLOCK]) if o.kind == "update")
                     for b in range(100)}
        self.assertGreater(len(positions), 10)

    def test_update_type_cycle_and_values(self):
        ups = [o for o in sched("A").ops(6000) if o.kind == "update"]
        self.assertEqual([u.update_op for u in ups[:6]], list(UPDATE_OPS) * 2)
        self.assertEqual(Counter(u.update_op for u in ups), Counter({op: 1000 for op in UPDATE_OPS}))
        for u in ups:
            if u.update_op == "set_status":
                self.assertIn(u.value, CFG.statuses)
            elif u.update_op == "set_counter":
                self.assertTrue(is_valid_counter(u.value))
            else:
                self.assertIsNone(u.value)

    def test_reads_have_no_update_fields_and_ids_in_range(self):
        ops = sched("C").ops(4000)
        self.assertTrue(all(o.kind == "read" and o.update_op is None and o.value is None for o in ops))
        ids = [o.doc_id for o in ops]
        self.assertTrue(all(0 <= i < 20_000 for i in ids))
        self.assertGreater(len(set(ids)), 3500)   # uniform: few repeats in 4,000 draws from 20,000


class TestCounts(unittest.TestCase):
    def test_warmup_formula(self):
        self.assertEqual(warmup_count(20), 1000)
        self.assertEqual(warmup_count(10_000), 1000)
        self.assertEqual(warmup_count(10_020), 1020)      # ceil(1002) -> 1020
        self.assertEqual(warmup_count(66_000), 6600)
        self.assertEqual(warmup_count(66_020), 6620)      # ceil(6602) -> 6620
        for n in (20, 10_020, 66_020, 123_440):
            w = warmup_count(n)
            self.assertEqual(w % BLOCK, 0)
            self.assertGreaterEqual(w, max(1000, -(-n // 10)))

    def test_counts_must_be_positive_multiples_of_20(self):
        for bad in (0, -20, 10, 1001, 2.0, True):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                check_count(bad)

    def test_bad_inputs(self):
        with self.assertRaises(ValueError):
            sched(workload="D")
        with self.assertRaises(ValueError):
            sched(phase="cooldown")


if __name__ == "__main__":
    unittest.main()
