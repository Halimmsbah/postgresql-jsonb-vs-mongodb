"""M2 unit tests: Q1/Q2/Q3 definitions, ground truth, numeric Q3 semantics, equivalence detection."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeStore  # noqa: E402

from bench.db.equivalence import check_queries  # noqa: E402
from bench.db.loader import load_dataset  # noqa: E402
from bench.db.queries import (  # noqa: E402
    Q3_BOUNDARY_RANGES, QuerySpec, build_specs, digest_ids, expected_ids, mongo_filter, pg_btree_index_ddl,
    pg_btree_index_expressions, pg_path_literal, pg_query,
)
from bench.generator import field_path, get_path, iter_docs, load_config  # noqa: E402

CFG = load_config(size_kb=1, depth=3, count=20_000)
SMALL = load_config(size_kb=1, depth=5, count=1000)


def brute(cfg, pred):
    return [i for i, d in iter_docs(cfg) if pred(d)]


class TestSpecs(unittest.TestCase):
    def test_counts_and_distinct_keys(self):
        specs = build_specs(CFG)
        self.assertEqual(len(specs), 300 + len(Q3_BOUNDARY_RANGES))
        self.assertEqual(len({s.key for s in specs}), len(specs))
        self.assertEqual(len(build_specs(CFG, include_boundaries=False, limit=7)), 21)

    def test_params_come_from_make_params(self):
        from bench.generator import make_params
        p = make_params(CFG)
        specs = build_specs(CFG, include_boundaries=False)
        self.assertEqual([s.param[0] for s in specs if s.kind == "q1"], p.q1)
        self.assertEqual([s.param for s in specs if s.kind == "q2"], [tuple(x) for x in p.q2])
        self.assertEqual([s.param for s in specs if s.kind == "q3"], [tuple(x) for x in p.q3])


class TestGroundTruth(unittest.TestCase):
    def test_expected_ids_match_brute_force(self):
        specs = build_specs(SMALL, limit=5)
        truth = expected_ids(SMALL, specs)
        pc, pr, ps = (field_path(5, f) for f in ("category", "region", "score"))
        for s in specs:
            if s.kind == "q1":
                b = brute(SMALL, lambda d: get_path(d, pc) == s.param[0])
            elif s.kind == "q2":
                b = brute(SMALL, lambda d: (get_path(d, pc), get_path(d, pr)) == s.param)
            else:
                b = brute(SMALL, lambda d: s.param[0] <= get_path(d, ps) < s.param[1])
            self.assertEqual(truth[s.key], b, s.key)

    def test_targets_non_empty_for_experiment_sized_data(self):
        specs = build_specs(CFG)
        truth = expected_ids(CFG, specs)
        self.assertTrue(all(truth[s.key] for s in specs if s.group == "params"))

    def test_digest_is_order_and_value_sensitive(self):
        self.assertNotEqual(digest_ids([1, 2]), digest_ids([1, 3]))
        self.assertEqual(digest_ids([1, 2]), digest_ids([1, 2]))


class TestNumericQ3(unittest.TestCase):
    def test_boundary_ranges_expose_string_comparison(self):
        """For every boundary range, string comparison gives a different result than numeric."""
        ps = field_path(3, "score")
        for lo, hi in Q3_BOUNDARY_RANGES[1:]:  # (0, 1000) is the low-end sanity range
            numeric = brute(CFG, lambda d: lo <= get_path(d, ps) < hi)
            lexical = brute(CFG, lambda d: str(lo) <= str(get_path(d, ps)) < str(hi))
            self.assertTrue(numeric, (lo, hi))
            self.assertNotEqual(numeric, lexical, (lo, hi))

    def test_boundary_ranges_non_empty_at_minimum_count(self):
        small = load_config(size_kb=1, depth=1, count=1000)
        specs = [QuerySpec("q3", r, "boundary") for r in Q3_BOUNDARY_RANGES]
        truth = expected_ids(small, specs)
        self.assertTrue(all(truth[s.key] for s in specs))

    def test_pg_q3_casts_to_numeric_and_never_uses_text_extraction(self):
        sql, params = pg_query("m2test_t", QuerySpec("q3", (99_990, 100_010), "boundary"), 3)
        self.assertEqual(sql, 'SELECT id FROM "m2test_t" WHERE '
                              "(doc #> '{l2,l3,score}'::text[])::numeric >= %s AND "
                              "(doc #> '{l2,l3,score}'::text[])::numeric < %s ORDER BY id")
        self.assertNotIn("#>>", sql)
        self.assertEqual(params, [99_990, 100_010])          # only the bounds are parameters
        self.assertTrue(all(isinstance(p, int) for p in params))

    def test_q3_rejects_non_integer_bounds(self):
        for bad in (("1", "2"), (1.5, 3)):
            with self.assertRaises(TypeError):
                pg_query("m2test_t", QuerySpec("q3", bad, "x"), 3)
            with self.assertRaises(TypeError):
                mongo_filter(QuerySpec("q3", bad, "x"), 3)

    def test_q3_has_no_containment_form(self):
        with self.assertRaises(ValueError):
            pg_query("m2test_t", QuerySpec("q3", (1, 2), "x"), 3, form="containment")

    def test_string_comparing_store_fails_equivalence(self):
        bad = FakeStore(string_score=True)
        load_dataset(bad, CFG, batch_size=5000)
        r = check_queries(bad, CFG, limit=2)
        self.assertFalse(r["passed"])
        self.assertTrue(any(m["key"].startswith("boundary:q3") for m in r["mismatches"]))


class TestBuilders(unittest.TestCase):
    def test_pg_path_form(self):
        sql, params = pg_query("m2test_t", QuerySpec("q2", ("c0001", "r05"), "params"), 3)
        self.assertEqual(sql, 'SELECT id FROM "m2test_t" WHERE '
                              "(doc #>> '{l2,l3,category}'::text[]) COLLATE \"C\" = %s AND "
                              "(doc #>> '{l2,l3,region}'::text[]) COLLATE \"C\" = %s ORDER BY id")
        self.assertEqual(params, ["c0001", "r05"])           # only the values are parameters

    def test_collate_c_only_on_text_path_comparisons(self):
        q1, _ = pg_query("m2test_t", QuerySpec("q1", ("c0001",), "params"), 3)
        q2, _ = pg_query("m2test_t", QuerySpec("q2", ("c0001", "r05"), "params"), 3)
        self.assertEqual(q1.count('COLLATE "C"'), 1)
        self.assertEqual(q2.count('COLLATE "C"'), 2)
        for sql, _ in (pg_query("m2test_t", QuerySpec("q3", (1, 2), "params"), 3),
                       pg_query("m2test_t", QuerySpec("q1", ("c0001",), "params"), 3, form="containment")):
            self.assertNotIn("COLLATE", sql)   # numeric and jsonb containment comparisons are unaffected

    def test_query_expressions_equal_index_definitions(self):
        """The query text contains each B-tree index key expression verbatim (all depths)."""
        for depth in (1, 3, 5):
            with self.subTest(depth=depth):
                q1, _ = pg_query("m2test_t", QuerySpec("q1", ("c0001",), "p"), depth)
                q2, _ = pg_query("m2test_t", QuerySpec("q2", ("c0001", "r05"), "p"), depth)
                q3, _ = pg_query("m2test_t", QuerySpec("q3", (10, 20), "p"), depth)
                (p3,) = pg_btree_index_expressions("P3", depth)
                p4a, p4b = pg_btree_index_expressions("P4", depth)
                (p5,) = pg_btree_index_expressions("P5", depth)
                self.assertIn(f"{p3} = %s", q1)
                self.assertIn(f"{p4a} = %s AND {p4b} = %s", q2)
                self.assertIn(f"{p5} >= %s AND {p5} < %s", q3)
                self.assertNotIn("%s::text[]", q1 + q2 + q3)    # path is never a parameter
                prefix = "{" + ",".join(f"l{k}" for k in range(2, depth + 1))
                prefix = prefix + "," if depth > 1 else "{"
                self.assertEqual(p3, f"(doc #>> '{prefix}category}}'::text[]) COLLATE \"C\"")
                self.assertEqual(p5, f"(doc #> '{prefix}score}}'::text[])::numeric")

    def test_index_ddl(self):
        self.assertEqual(pg_btree_index_ddl("m2test_t", "m2test_t_p4", "P4", 3),
                         'CREATE INDEX "m2test_t_p4" ON "m2test_t" ('
                         "((doc #>> '{l2,l3,category}'::text[]) COLLATE \"C\"), "
                         "((doc #>> '{l2,l3,region}'::text[]) COLLATE \"C\"))")
        self.assertEqual(pg_btree_index_ddl("m2test_t", "m2test_t_p5", "P5", 1),
                         'CREATE INDEX "m2test_t_p5" ON "m2test_t" (((doc #> \'{score}\'::text[])::numeric))')
        with self.assertRaises(ValueError):
            pg_btree_index_ddl("m2test_t", "x", "P1", 3)        # GIN strategies are not B-tree expressions
        with self.assertRaises(ValueError):
            pg_btree_index_ddl("m2test_t", "Bad-Name", "P3", 3)

    def test_path_literal_accepts_only_generated_identifiers(self):
        self.assertEqual(pg_path_literal(["l2", "l3", "category"]), "'{l2,l3,category}'::text[]")
        for bad in ([], ["l2", "x'; DROP TABLE t; --"], ["L2"], ["a b"], ["a,b"], ["{x}"], [""], [5]):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                pg_path_literal(bad)

    def test_values_never_enter_sql_text(self):
        evil = "c0001'; DROP TABLE t; --"
        sql, params = pg_query("m2test_t", QuerySpec("q1", (evil,), "p"), 3)
        self.assertNotIn("DROP", sql)
        self.assertEqual(params, [evil])

    def test_pg_containment_form(self):
        sql, params = pg_query("m2test_t", QuerySpec("q2", ("c0001", "r05"), "params"), 3, form="containment")
        self.assertIn("doc @> %s::jsonb", sql)
        self.assertEqual(json.loads(params[0]), {"l2": {"l3": {"category": "c0001", "region": "r05"}}})
        sql1, p1 = pg_query("m2test_t", QuerySpec("q1", ("c0001",), "params"), 1, form="containment")
        self.assertEqual(json.loads(p1[0]), {"category": "c0001"})

    def test_pg_identifier_validation(self):
        with self.assertRaises(ValueError):
            pg_query('x"; DROP TABLE y; --', QuerySpec("q1", ("c0001",), "params"), 1)

    def test_mongo_filters(self):
        self.assertEqual(mongo_filter(QuerySpec("q1", ("c0001",), "p"), 5), {"l2.l3.l4.l5.category": "c0001"})
        self.assertEqual(mongo_filter(QuerySpec("q2", ("c0001", "r05"), "p"), 1), {"category": "c0001", "region": "r05"})
        self.assertEqual(mongo_filter(QuerySpec("q3", (10, 20), "p"), 3), {"l2.l3.score": {"$gte": 10, "$lt": 20}})

    def test_check_queries_runs_both_pg_forms(self):
        s = FakeStore(engine="postgres")
        load_dataset(s, SMALL)
        r = check_queries(s, SMALL, limit=3)
        self.assertTrue(r["passed"])
        forms = {f for _, f in s.query_calls}
        self.assertEqual(forms, {"path", "containment"})
        self.assertFalse(any(k.split(":")[1] == "q3" and f == "containment" for k, f in s.query_calls))


if __name__ == "__main__":
    unittest.main()
