"""Automated tests for the M1 document generator.

Run:  python3 -m unittest discover -s tests -v
Standard library only (pytest also works but is not required).
"""
from __future__ import annotations

import json
import subprocess
import sys
import tracemalloc
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from bench.generator import (  # noqa: E402
    DEEP_FIELDS, GeneratorConfig, dumps, field_path, get_path, iter_docs, load_config, make_doc, make_params,
)
from bench.generator.bson_size import document_size  # noqa: E402
from bench.generator.validate import deep_fields_only_at_deepest, max_depth, validate  # noqa: E402

SIZES = (1, 4, 16)
DEPTHS = (1, 3, 5)

# Golden hash: SHA-256 of a small reference dataset. Computed once on the
# reference environment; it must be identical on any machine and Python 3.11+.
GOLDEN = {"size_kb": 4, "depth": 3, "count": 200, "seed": 42}
GOLDEN_SHA256 = "f5f9f3908babfbe5716547da6dd16b740021a269ca65fe5b3d86e25c9828756c"


def cfg(**kw) -> GeneratorConfig:
    return load_config(**kw)


class TestReproducibility(unittest.TestCase):
    def test_same_seed_same_docs(self):
        c = cfg(size_kb=4, depth=3, count=500, seed=7)
        a = [dumps(d) for _, d in iter_docs(c)]
        b = [dumps(d) for _, d in iter_docs(c)]
        self.assertEqual(a, b)

    def test_random_access_equals_stream(self):
        c = cfg(size_kb=1, depth=5, count=300, seed=7)
        streamed = {i: dumps(d) for i, d in iter_docs(c)}
        for i in (0, 1, 150, 299):
            self.assertEqual(dumps(make_doc(i, c)), streamed[i])

    def test_same_seed_same_hash_different_seed_different_hash(self):
        h1 = validate(cfg(size_kb=1, depth=3, count=1000, seed=1))["dataset_sha256"]
        h2 = validate(cfg(size_kb=1, depth=3, count=1000, seed=1))["dataset_sha256"]
        h3 = validate(cfg(size_kb=1, depth=3, count=1000, seed=2))["dataset_sha256"]
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, h3)

    def test_golden_hash(self):
        h = validate(cfg(**GOLDEN))["dataset_sha256"]
        self.assertEqual(h, GOLDEN_SHA256,
                         "Dataset differs from the reference environment: generation is not reproducible here")

    def test_query_params_deterministic(self):
        c = cfg(size_kb=4, depth=3, count=20_000)
        self.assertEqual(make_params(c), make_params(c))


class TestSize(unittest.TestCase):
    def test_every_doc_within_tolerance_all_combinations(self):
        for s in SIZES:
            for d in DEPTHS:
                c = cfg(size_kb=s, depth=d, count=300)
                with self.subTest(size_kb=s, depth=d):
                    for i, doc in iter_docs(c):
                        n = len(dumps(doc).encode("utf-8"))
                        self.assertLessEqual(abs(n - c.target_bytes), c.size_tolerance * c.target_bytes)

    def test_id_not_in_body(self):
        doc = make_doc(5, cfg(size_kb=1, depth=1, count=10))
        self.assertNotIn("_id", doc)
        self.assertNotIn("id", doc)

    def test_ascii_only(self):
        for _, doc in iter_docs(cfg(size_kb=4, depth=3, count=200)):
            js = dumps(doc)
            self.assertEqual(len(js), len(js.encode("utf-8")))


class TestDepth(unittest.TestCase):
    def test_exact_depth_all_combinations(self):
        for s in SIZES:
            for d in DEPTHS:
                with self.subTest(size_kb=s, depth=d):
                    for _, doc in iter_docs(cfg(size_kb=s, depth=d, count=100)):
                        self.assertEqual(max_depth(doc), d)

    def test_depth_definition(self):
        self.assertEqual(max_depth({"a": 1, "t": [1, 2]}), 1)
        self.assertEqual(max_depth({"a": {"b": 1}}), 2)
        self.assertEqual(max_depth({"a": [{"b": 1}]}), 2)
        self.assertEqual(max_depth(5), 0)


class TestFieldPaths(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(field_path(1, "category"), "category")
        self.assertEqual(field_path(3, "category"), "l2.l3.category")
        self.assertEqual(field_path(5, "status"), "l2.l3.l4.l5.status")

    def test_deep_fields_only_at_deepest_level(self):
        for d in DEPTHS:
            with self.subTest(depth=d):
                for _, doc in iter_docs(cfg(size_kb=4, depth=d, count=100)):
                    self.assertTrue(deep_fields_only_at_deepest(doc, d))
                    for f in DEEP_FIELDS:
                        get_path(doc, field_path(d, f))  # raises KeyError if missing

    def test_field_types(self):
        doc = make_doc(0, cfg(size_kb=1, depth=3, count=10))
        self.assertIsInstance(get_path(doc, "l2.l3.category"), str)
        self.assertIsInstance(get_path(doc, "l2.l3.region"), str)
        self.assertIsInstance(get_path(doc, "l2.l3.score"), int)
        self.assertIsInstance(get_path(doc, "l2.l3.status"), str)
        self.assertEqual(get_path(doc, "l2.l3.counter"), 0)


class TestSelectivity(unittest.TestCase):
    def _counts(self, c):
        cat, reg, pairs = Counter(), Counter(), Counter()
        p = {f: field_path(c.depth, f) for f in ("category", "region")}
        for _, doc in iter_docs(c):
            a, b = get_path(doc, p["category"]), get_path(doc, p["region"])
            cat[a] += 1
            reg[b] += 1
            pairs[(a, b)] += 1
        return cat, reg, pairs

    def test_exact_balance_20000(self):
        c = cfg(size_kb=1, depth=1, count=20_000)
        cat, reg, pairs = self._counts(c)
        self.assertEqual(len(cat), 1000)
        self.assertEqual(set(cat.values()), {20})
        self.assertEqual(set(reg.values()), {1000})
        self.assertEqual(len(pairs), 20_000)
        self.assertEqual(set(pairs.values()), {1})

    def test_small_dataset_1000(self):
        cat, reg, _ = self._counts(cfg(size_kb=1, depth=1, count=1000))
        self.assertEqual(set(cat.values()), {1})
        self.assertEqual(set(reg.values()), {50})

    def test_non_multiple_count_within_one_doc(self):
        cat, reg, _ = self._counts(cfg(size_kb=1, depth=1, count=2_500))
        self.assertLessEqual(max(cat.values()) - min(cat.values()), 1)
        self.assertLessEqual(max(reg.values()) - min(reg.values()), 1)

    def test_values_scattered_not_insert_ordered(self):
        c = cfg(size_kb=1, depth=1, count=20_000)
        first = [get_path(make_doc(i, c), "category") for i in range(50)]
        self.assertGreater(len(set(first)), 40)

    def test_query_params_selectivity(self):
        m = validate(cfg(size_kb=1, depth=3, count=20_000))
        s = m["selectivity"]
        for q in ("q1_params", "q2_params", "q3_params"):
            with self.subTest(q=q):
                self.assertEqual(s[q]["empty_results"], 0)
                self.assertAlmostEqual(s[q]["mean"], s[q]["target"], delta=0.1 * s[q]["target"])
        self.assertTrue(m["all_checks_pass"])


class TestBsonSize(unittest.TestCase):
    def test_hand_computed(self):
        self.assertEqual(document_size({}), 5)
        self.assertEqual(document_size({"a": 1}), 12)          # 4 + (1+2+4) + 1
        self.assertEqual(document_size({"a": "x"}), 14)        # 4 + (1+2+6) + 1
        self.assertEqual(document_size({"a": True}), 9)

    def test_matches_pymongo_if_installed(self):
        try:
            import bson  # from pymongo
        except ImportError:
            self.skipTest("pymongo not installed in this environment")
        for d in DEPTHS:
            for _, doc in iter_docs(cfg(size_kb=4, depth=d, count=50)):
                self.assertEqual(document_size(doc), len(bson.encode(doc)))


class TestIndependenceAndMemory(unittest.TestCase):
    def test_no_database_or_benchmark_imports(self):
        code = ("import sys; import bench.generator, bench.generator.validate, bench.generator.cli; "
                "bad=[m for m in ('psycopg','pymongo','bson','pandas','numpy','docker') if m in sys.modules]; "
                "print(','.join(bad))")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True)
        self.assertEqual(out.stdout.strip(), "")

    def test_streaming_memory_is_flat(self):
        c = cfg(size_kb=16, depth=5, count=3000)
        make_doc(0, c)  # build caches first
        tracemalloc.start()
        for _, doc in iter_docs(c):
            dumps(doc)
        _, peak = tracemalloc.get_traced_memory()
        tracemalloc.stop()
        # 3000 x 16 KB = 48 MB if materialized; streaming must stay far below.
        self.assertLess(peak, 5 * 1024 * 1024)


if __name__ == "__main__":
    unittest.main()
