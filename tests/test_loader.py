"""M2 unit tests: batching, streaming, existing-data safety, reset and error handling (FakeStore)."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeStore  # noqa: E402

from bench.db import loader as loader_mod  # noqa: E402
from bench.db.base import DatasetExistsError, LoadError, UnsafeResetError, batched  # noqa: E402
from bench.db.loader import MAX_LOGICAL_BYTES, check_size_guard, load_dataset  # noqa: E402
from bench.generator import dumps, iter_docs, load_config  # noqa: E402

CFG = load_config(size_kb=1, depth=3, count=1000)


class TestBatched(unittest.TestCase):
    def test_boundaries(self):
        for n, size, expected in [(0, 3, []), (1, 3, [1]), (3, 3, [3]), (4, 3, [3, 1]), (7, 1, [1] * 7),
                                  (1000, 1000, [1000]), (1000, 1001, [1000]), (1000, 333, [333, 333, 333, 1])]:
            with self.subTest(n=n, size=size):
                self.assertEqual([len(b) for b in batched(range(n), size)], expected)

    def test_order_preserved(self):
        self.assertEqual([x for b in batched(range(10), 4) for x in b], list(range(10)))

    def test_invalid_sizes(self):
        for bad in (0, -1, 1.5, True, None):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                list(batched(range(3), bad))

    def test_lazy(self):
        consumed = []

        def gen():
            for i in range(100):
                consumed.append(i)
                yield i
        it = batched(gen(), 10)
        next(it)
        self.assertLessEqual(len(consumed), 11)


class TestLoad(unittest.TestCase):
    def test_complete_load_all_batch_sizes(self):
        for bs in (1, 7, 333, 1000, 1001):
            with self.subTest(batch_size=bs):
                store = FakeStore()
                meta = load_dataset(store, CFG, batch_size=bs)
                self.assertEqual(meta["status"], "complete")
                self.assertEqual(meta["loaded"], 1000)
                self.assertEqual(sorted(store.docs), list(range(1000)))
                self.assertTrue(all(b <= bs for b in store.batches))
                self.assertEqual(sum(store.batches), 1000)
                expected_batches = -(-1000 // bs)
                self.assertEqual(len(store.batches), expected_batches)
                for i, body in iter_docs(CFG, stop=5):
                    self.assertEqual(dumps(store.docs[i]), dumps(body))

    def test_metadata_records_dataset(self):
        store = FakeStore()
        meta = load_dataset(store, CFG, batch_size=250)
        self.assertEqual(meta["dataset"]["name"], CFG.name)
        self.assertEqual(meta["dataset"]["generator_version"], "0.2.0")
        self.assertEqual(meta["batch_size"], 250)
        self.assertEqual(meta["order"], "ascending id (iter_docs order)")
        self.assertEqual(store.metadata["status"], "complete")
        self.assertNotIn("throughput", str(meta).lower())

    def test_streaming_holds_at_most_one_batch(self):
        produced = [0]
        real = loader_mod.iter_docs

        def counting(cfg):
            for item in real(cfg):
                produced[0] += 1
                yield item

        seen = []

        class Spy(FakeStore):
            def write_batch(self, batch):
                seen.append((produced[0], sum(self.batches) + len(batch)))
                return super().write_batch(batch)

        with mock.patch.object(loader_mod, "iter_docs", counting):
            load_dataset(Spy(), CFG, batch_size=100)
        for generated, written_after in seen:
            self.assertLessEqual(generated - written_after, 0)  # never generated ahead of the current batch

    def test_refuses_existing_data(self):
        store = FakeStore()
        load_dataset(store, CFG)
        with self.assertRaises(DatasetExistsError):
            load_dataset(store, CFG)
        self.assertEqual(len(store.docs), 1000)          # untouched

    def test_refuses_when_only_metadata_exists(self):
        store = FakeStore()
        store.metadata = {"status": "failed"}
        with self.assertRaises(DatasetExistsError):
            load_dataset(store, CFG)

    def test_reset_reloads_only_target(self):
        store = FakeStore()
        load_dataset(store, CFG)
        meta = load_dataset(store, CFG, reset=True)
        self.assertEqual(store.dropped, 1)
        self.assertEqual(meta["status"], "complete")
        self.assertTrue(meta["reset_requested"])
        self.assertEqual(len(store.docs), 1000)

    def test_reset_refused_for_non_allowlisted_name(self):
        store = FakeStore(target="research_data")
        with self.assertRaises(UnsafeResetError):
            load_dataset(store, CFG, reset=True)

    def test_failure_marks_failed_and_raises(self):
        store = FakeStore(fail_on_batch=3)
        with self.assertRaises(RuntimeError):
            load_dataset(store, CFG, batch_size=100)
        self.assertEqual(store.metadata["status"], "failed")
        self.assertEqual(store.metadata["loaded"], 300)
        self.assertIn("simulated driver failure", store.metadata["error"])
        with self.assertRaises(DatasetExistsError):     # a failed load needs an explicit reset
            load_dataset(store, CFG)

    def test_short_write_is_an_error(self):
        store = FakeStore(short_write_on_batch=0)
        with self.assertRaises(LoadError):
            load_dataset(store, CFG, batch_size=100)
        self.assertEqual(store.metadata["status"], "failed")

    def test_duplicate_ids_raise(self):
        store = FakeStore()
        store.prepare()
        store.write_batch([(0, {})])
        store.metadata = None  # simulate stray row without metadata; loader still refuses (count > 0)
        with self.assertRaises(DatasetExistsError):
            load_dataset(store, CFG)
        with self.assertRaises(RuntimeError):            # the store itself rejects duplicates
            store.write_batch([(0, {})])

    def test_invalid_batch_size(self):
        for bad in (0, -5, 2.5):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                load_dataset(FakeStore(), CFG, batch_size=bad)

    def test_size_guard(self):
        big = load_config(size_kb=16, depth=5, count=200_000)
        self.assertGreater(big.count * big.target_bytes, MAX_LOGICAL_BYTES)
        with self.assertRaises(ValueError):
            check_size_guard(big, allow_large=False)
        check_size_guard(big, allow_large=True)
        check_size_guard(load_config(size_kb=16, depth=5, count=20_000), allow_large=False)  # pilot OK
        store = FakeStore()
        with self.assertRaises(ValueError):
            load_dataset(store, big)
        self.assertEqual(store.batches, [])              # nothing written


if __name__ == "__main__":
    unittest.main()
