"""Automated tests for the M1 document generator (v0.2.0).

Run:  python3 -m unittest discover -s tests -v
Standard library only (pytest also works but is not required).
"""
from __future__ import annotations

import json
import random
import subprocess
import sys
import tempfile
import tracemalloc
import unittest
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import

from bench.generator import (  # noqa: E402
    DEEP_FIELDS, SUPPORTED_UPDATES, GeneratorConfig, apply_update, dumps, field_path, get_path, iter_docs,
    load_config, make_doc, make_params,
)
from bench.generator.bson_size import document_size  # noqa: E402
from bench.generator.domains import (  # noqa: E402
    COUNTER_MAX, COUNTER_MIN, is_valid_counter, next_counter, random_counter,
)
from bench.generator.validate import deep_fields_only_at_deepest, max_depth, validate  # noqa: E402

SIZES = (1, 4, 16)
DEPTHS = (1, 3, 5)
MIN_COUNT = 1000  # = category_cardinality; smallest valid dataset

# Golden hashes: SHA-256 of every size x depth combination (count=1000, seed=42).
# Computed on the reference environment; must be identical on any machine and Python 3.11+.
GOLDEN_COUNT, GOLDEN_SEED = 1000, 42
GOLDEN_SHA256 = {
    (1, 1): "fb5b60bcde8dd0ea665926645f760f74545189ce6e76c5a226c63781baf759fe", (1, 3): "579b7912d1a0f79b50fe5a9af80885ce9b2a76cc2c61d5446827e835e16f89f2", (1, 5): "502faa82613e4d91fce1f4e9336d5f18880e85ab84d49bca8a7b92e7e3f945cc",
    (4, 1): "37d46c237ac3bf9dc666f637ff59138bf41ca39f248226582e2ceeaa7a6d2187", (4, 3): "a1b282ce1f1692db3c63b5429edf29ab5d391a120d50f683c05422b11ea09586", (4, 5): "7f88628021238a069073bd5f99a2082f7a21e7e67bc7fba064b0c8a08313c062",
    (16, 1): "5106774d456e72d62ac00a5431b53b4132fb39cc74dac2b14ce830ee67da0489", (16, 3): "9c5bb337ed5ad16c8a5c3d5741993cac2e708a36b0fee61a78fa1b84d8a32afd", (16, 5): "457fc89616638a6fb34c91e3c5afb35c0f34226d27ba9e700169a988bca450a5",
}


def cfg(**kw) -> GeneratorConfig:
    kw.setdefault("count", MIN_COUNT)
    return load_config(**kw)


def json_size(doc: dict) -> int:
    return len(dumps(doc).encode("utf-8"))


# ------------------------------------------------------------------ reproducibility
class TestReproducibility(unittest.TestCase):
    def test_same_seed_same_docs(self):
        c = cfg(size_kb=4, depth=3, seed=7)
        a = [dumps(d) for _, d in iter_docs(c, stop=500)]
        b = [dumps(d) for _, d in iter_docs(c, stop=500)]
        self.assertEqual(a, b)

    def test_random_access_equals_stream(self):
        c = cfg(size_kb=1, depth=5, seed=7)
        streamed = {i: dumps(d) for i, d in iter_docs(c)}
        for i in (0, 1, 500, 999):
            self.assertEqual(dumps(make_doc(i, c)), streamed[i])

    def test_same_seed_same_hash_different_seed_different_hash(self):
        h1 = validate(cfg(size_kb=1, depth=3, seed=1))["dataset_sha256"]
        h2 = validate(cfg(size_kb=1, depth=3, seed=1))["dataset_sha256"]
        h3 = validate(cfg(size_kb=1, depth=3, seed=2))["dataset_sha256"]
        self.assertEqual(h1, h2)
        self.assertNotEqual(h1, h3)

    def test_golden_hashes_all_combinations(self):
        for (s, d), expected in GOLDEN_SHA256.items():
            with self.subTest(size_kb=s, depth=d):
                h = validate(cfg(size_kb=s, depth=d, count=GOLDEN_COUNT, seed=GOLDEN_SEED))["dataset_sha256"]
                self.assertEqual(h, expected, "dataset differs from the reference environment")

    def test_query_params_deterministic(self):
        c = cfg(size_kb=4, depth=3, count=20_000)
        self.assertEqual(make_params(c), make_params(c))


# ----------------------------------------------------------------------------- size
class TestSize(unittest.TestCase):
    def test_every_doc_within_tolerance_all_combinations(self):
        for s in SIZES:
            for d in DEPTHS:
                c = cfg(size_kb=s, depth=d)
                with self.subTest(size_kb=s, depth=d):
                    for _, doc in iter_docs(c, stop=300):
                        self.assertLessEqual(abs(json_size(doc) - c.target_bytes),
                                             c.size_tolerance * c.target_bytes)

    def test_id_not_in_body(self):
        doc = make_doc(5, cfg(size_kb=1, depth=1))
        self.assertNotIn("_id", doc)
        self.assertNotIn("id", doc)

    def test_ascii_only(self):
        for _, doc in iter_docs(cfg(size_kb=4, depth=3), stop=200):
            js = dumps(doc)
            self.assertEqual(len(js), len(js.encode("utf-8")))


# ------------------------------------------------------------- update invariance (B1)
class TestUpdateSizeInvariance(unittest.TestCase):
    """Every supported update must preserve the exact compact-JSON size (and BSON size)."""

    COUNTER_VALUES = (COUNTER_MIN, COUNTER_MAX, 123_456, 990_001, 109_999, 110_001, 500_001)

    def _check(self, doc, c, op, value=None):
        before_json, before_bson = json_size(doc), document_size(doc)
        apply_update(doc, c, op, value)
        self.assertEqual(json_size(doc), before_json, f"{op}({value!r}) changed JSON size")
        self.assertEqual(document_size(doc), before_bson, f"{op}({value!r}) changed BSON size")
        self.assertEqual(json_size(doc), c.target_bytes)

    def test_every_supported_update_all_combinations(self):
        self.assertEqual(set(SUPPORTED_UPDATES), {"set_status", "set_counter", "increment_counter"})
        for s in SIZES:
            for d in DEPTHS:
                c = cfg(size_kb=s, depth=d)
                with self.subTest(size_kb=s, depth=d):
                    for _, doc in iter_docs(c, stop=25):
                        for status in c.statuses:
                            self._check(doc, c, "set_status", status)
                        for v in self.COUNTER_VALUES:
                            self._check(doc, c, "set_counter", v)
                        for _ in range(3):
                            self._check(doc, c, "increment_counter")

    def test_long_random_update_sequence(self):
        c = cfg(size_kb=1, depth=3)
        rng = random.Random(99)
        doc = make_doc(0, c)
        for _ in range(5000):
            op = SUPPORTED_UPDATES[int(rng.random() * len(SUPPORTED_UPDATES))]
            value = (c.statuses[int(rng.random() * len(c.statuses))] if op == "set_status"
                     else random_counter(rng) if op == "set_counter" else None)
            self._check(doc, c, op, value)

    def test_increment_wraps_and_skips_zero_groups(self):
        self.assertEqual(next_counter(COUNTER_MAX), COUNTER_MIN)
        self.assertEqual(next_counter(109_999), 110_001)
        v = COUNTER_MIN
        for _ in range(COUNTER_MAX - COUNTER_MIN + 5):  # full cycle stays in domain
            v = next_counter(v)
            self.assertTrue(is_valid_counter(v))

    def test_counter_domain(self):
        for v in (COUNTER_MIN, COUNTER_MAX, 123_456):
            self.assertTrue(is_valid_counter(v))
        for v in (100_000, 110_000, 99_999, 1_000_000, 0, True, 123_456.0, "123456"):
            self.assertFalse(is_valid_counter(v))
        rng = random.Random(1)
        self.assertTrue(all(is_valid_counter(random_counter(rng)) for _ in range(20_000)))

    def test_unsupported_or_invalid_updates_rejected(self):
        c = cfg(size_kb=1, depth=1)
        doc = make_doc(0, c)
        with self.assertRaises(ValueError):
            apply_update(doc, c, "set_status", "archived")      # not in allowed set
        with self.assertRaises(ValueError):
            apply_update(doc, c, "set_counter", 110_000)        # ends in 0000
        with self.assertRaises(ValueError):
            apply_update(doc, c, "set_counter", 42)             # wrong width
        with self.assertRaises(ValueError):
            apply_update(doc, c, "set_score", 5)                # query fields are never updated

    def test_initial_update_fields_valid(self):
        for d in DEPTHS:
            c = cfg(size_kb=1, depth=d)
            for _, doc in iter_docs(c):
                self.assertIn(get_path(doc, field_path(d, "status")), c.statuses)
                self.assertTrue(is_valid_counter(get_path(doc, field_path(d, "counter"))))


# ---------------------------------------------------------------------------- depth
class TestDepth(unittest.TestCase):
    def test_exact_depth_all_combinations(self):
        for s in SIZES:
            for d in DEPTHS:
                with self.subTest(size_kb=s, depth=d):
                    for _, doc in iter_docs(cfg(size_kb=s, depth=d), stop=100):
                        self.assertEqual(max_depth(doc), d)

    def test_depth_definition(self):
        self.assertEqual(max_depth({"a": 1, "t": [1, 2]}), 1)
        self.assertEqual(max_depth({"a": {"b": 1}}), 2)
        self.assertEqual(max_depth({"a": [{"b": 1}]}), 2)
        self.assertEqual(max_depth(5), 0)


# ----------------------------------------------------------------------- field paths
class TestFieldPaths(unittest.TestCase):
    def test_paths(self):
        self.assertEqual(field_path(1, "category"), "category")
        self.assertEqual(field_path(3, "category"), "l2.l3.category")
        self.assertEqual(field_path(5, "status"), "l2.l3.l4.l5.status")

    def test_deep_fields_only_at_deepest_level(self):
        for d in DEPTHS:
            with self.subTest(depth=d):
                for _, doc in iter_docs(cfg(size_kb=4, depth=d), stop=100):
                    self.assertTrue(deep_fields_only_at_deepest(doc, d))
                    for f in DEEP_FIELDS:
                        get_path(doc, field_path(d, f))  # raises KeyError if missing

    def test_field_types(self):
        doc = make_doc(0, cfg(size_kb=1, depth=3))
        self.assertIsInstance(get_path(doc, "l2.l3.category"), str)
        self.assertIsInstance(get_path(doc, "l2.l3.region"), str)
        self.assertIsInstance(get_path(doc, "l2.l3.score"), int)
        self.assertIsInstance(get_path(doc, "l2.l3.status"), str)
        self.assertIsInstance(get_path(doc, "l2.l3.counter"), int)


# ----------------------------------------------------------------------- selectivity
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
        cat, reg, pairs = self._counts(cfg(size_kb=1, depth=1, count=20_000))
        self.assertEqual(len(cat), 1000)
        self.assertEqual(set(cat.values()), {20})
        self.assertEqual(set(reg.values()), {1000})
        self.assertEqual(len(pairs), 20_000)
        self.assertEqual(set(pairs.values()), {1})

    def test_minimum_dataset_1000(self):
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

    def test_query_params_distinct(self):  # C1
        for n in (1000, 20_000, 200_000):
            with self.subTest(count=n):
                c = cfg(size_kb=1, depth=1, count=n)
                p = make_params(c)
                self.assertEqual(len(set(p.q1)), c.q1_count)
                self.assertEqual(len(set(p.q2)), c.q2_count)
                self.assertEqual(len(set(p.q3)), c.q3_count)

    def test_query_params_selectivity_and_experiment_ready(self):  # C9
        for n in (20_000, 40_000):
            with self.subTest(count=n):
                m = validate(cfg(size_kb=1, depth=3, count=n))
                s = m["selectivity"]
                for q in ("q1_params", "q2_params", "q3_params"):
                    self.assertEqual(s[q]["empty_results"], 0)
                    self.assertLessEqual(s[q]["mean_rel_deviation"], 0.10)
                    self.assertEqual(s[q]["distinct_params"], s[q]["configured_params"])
                    self.assertTrue(m["checks"][f"{q}_selectivity"])
                self.assertTrue(m["all_checks_pass"])
                self.assertTrue(m["experiment_ready"])
                self.assertEqual(m["checks_not_applicable"], {})

    def test_small_dataset_marks_checks_not_applicable(self):  # C9
        m = validate(cfg(size_kb=1, depth=1, count=1000))
        self.assertTrue(m["all_checks_pass"])
        self.assertFalse(m["experiment_ready"])
        for k in ("q2_params_selectivity", "q3_params_selectivity", "category_region_pairs_balanced"):
            self.assertIn(k, m["checks_not_applicable"])
            self.assertNotIn(k, m["checks"])
        self.assertTrue(m["checks"]["q1_params_selectivity"])


# ---------------------------------------------------------------- config constraints (C9)
class TestConfigConstraints(unittest.TestCase):
    def test_minimum_count(self):
        for n in (1, 10, 999):
            with self.subTest(count=n), self.assertRaises(ValueError):
                cfg(count=n)
        cfg(count=1000)  # smallest valid

    def test_count_cannot_exceed_score_max(self):
        with self.assertRaises(ValueError):
            cfg(count=1_000_001)

    def test_statuses_must_have_equal_length(self):
        with self.assertRaises(ValueError):
            cfg(statuses=("new", "active"))
        with self.assertRaises(ValueError):
            cfg(statuses=("active", "active"))
        with self.assertRaises(ValueError):
            cfg(statuses=())

    def test_region_must_divide_category(self):
        with self.assertRaises(ValueError):
            cfg(region_cardinality=30)

    def test_param_counts_must_be_attainable(self):
        with self.assertRaises(ValueError):
            cfg(q1_count=1001)
        with self.assertRaises(ValueError):
            cfg(count=1000, q2_count=1001)  # only 1000 pairs exist at count=1000

    def test_toml_statuses_equal_length(self):
        c = load_config()
        self.assertEqual(len({len(s) for s in c.statuses}), 1)


# --------------------------------------------------------------------------- BSON size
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
            c = cfg(size_kb=4, depth=d)
            for _, doc in iter_docs(c, stop=50):
                self.assertEqual(document_size(doc), len(bson.encode(doc)))
                apply_update(doc, c, "set_counter", COUNTER_MAX)
                self.assertEqual(document_size(doc), len(bson.encode(doc)))


# --------------------------------------------------------------------- manifest content
class TestManifest(unittest.TestCase):
    def test_manifest_records_environment_and_definitions(self):
        m = validate(cfg(size_kb=1, depth=3))
        for k in ("python", "platform", "cpu_count", "git_commit"):
            self.assertIn(k, m["environment"])
        self.assertEqual(m["generator_version"], "0.2.0")
        self.assertIn("supported_updates", m["definitions"])
        self.assertIn("update_domains", m["definitions"])
        self.assertEqual(m["update_fields"]["failures"], 0)
        self.assertIn("checks_not_applicable", m)
        self.assertIn("experiment_ready", m)
        json.dumps(m)  # serializable


# --------------------------------------------------------------------------------- CLI
class TestCli(unittest.TestCase):
    def _run(self, *args):
        return subprocess.run([sys.executable, "-m", "bench.generator", *args], cwd=ROOT,
                              capture_output=True, text=True, timeout=600, env=failclosed.child_env())

    def test_show_params_validate_matrix(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self._run("show", "--size-kb", "1", "--depth", "3", "--count", "1000", "--compact")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(len(r.stdout.strip().encode()), 1024)

            r = self._run("params", "--size-kb", "1", "--depth", "1", "--count", "20000")
            self.assertEqual(r.returncode, 0, r.stderr)
            json.loads(r.stdout)

            r = self._run("validate", "--size-kb", "1", "--depth", "1", "--count", "20000", "--out", tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn("experiment-ready", r.stdout)
            self.assertTrue(list(Path(tmp).rglob("manifest_*.json")))

            r = self._run("matrix", "--count", "1000", "--out", tmp)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertEqual(r.stdout.count("PASS"), 9)
            self.assertTrue(list(Path(tmp).glob("generator_matrix_n1000_*.csv")))

    def test_invalid_count_fails(self):
        with tempfile.TemporaryDirectory() as tmp:
            r = self._run("validate", "--size-kb", "1", "--depth", "1", "--count", "10", "--out", tmp)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn("category_cardinality", r.stderr)


# -------------------------------------------------------------- independence and memory
class TestIndependenceAndMemory(unittest.TestCase):
    def test_no_database_or_benchmark_imports(self):
        code = ("import sys; import bench.generator, bench.generator.validate, bench.generator.cli; "
                "bad=[m for m in ('psycopg','pymongo','bson','pandas','numpy','docker') if m in sys.modules]; "
                "print(','.join(bad))")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True,
                             env=failclosed.child_env())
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
