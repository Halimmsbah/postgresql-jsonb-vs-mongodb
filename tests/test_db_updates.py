"""M2 unit tests: server-side update builders mirror the M1 supported updates exactly."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeStore  # noqa: E402

from bench.db.loader import load_dataset  # noqa: E402
from bench.db.updates import check_update, mongo_update, pg_update  # noqa: E402
from bench.generator import dumps, field_path, get_path, load_config  # noqa: E402
from bench.generator.bson_size import document_size  # noqa: E402
from bench.generator.domains import COUNTER_MAX, COUNTER_MIN, next_counter  # noqa: E402

CFG = load_config(size_kb=1, depth=3, count=1000)
BOUNDARY_COUNTERS = (COUNTER_MIN, 109_998, 109_999, 119_999, 500_001, 989_999, 999_998, COUNTER_MAX)


def eval_agg(expr, doc, vars_=None):
    """Tiny evaluator for the aggregation operators used by the increment pipeline."""
    vars_ = vars_ or {}
    if isinstance(expr, str) and expr.startswith("$$"):
        return vars_[expr[2:]]
    if isinstance(expr, str) and expr.startswith("$"):
        return get_path(doc, expr[1:])
    if isinstance(expr, dict):
        (op, arg), = expr.items()
        if op == "$let":
            new = dict(vars_)
            new.update({k: eval_agg(v, doc, vars_) for k, v in arg["vars"].items()})
            return eval_agg(arg["in"], doc, new)
        vals = [eval_agg(a, doc, vars_) for a in arg] if op != "$cond" else None
        if op == "$add":
            return sum(vals)
        if op == "$mod":
            return vals[0] % vals[1]
        if op == "$eq":
            return vals[0] == vals[1]
        if op == "$gt":
            return vals[0] > vals[1]
        if op == "$cond":
            c, t, f = arg
            return eval_agg(t, doc, vars_) if eval_agg(c, doc, vars_) else eval_agg(f, doc, vars_)
        raise ValueError(op)
    return expr


def pg_increment_python(old: int) -> int:
    """Python transcription of the SQL CASE in pg_update(increment_counter)."""
    if old + 1 > COUNTER_MAX:
        return COUNTER_MIN
    if (old + 1) % 10000 == 0:
        return old + 2
    return old + 1


class TestCheckUpdate(unittest.TestCase):
    def test_rejects_unsupported_and_invalid(self):
        for op, value in [("set_score", 1), ("delete", None), ("set_status", "archived"),
                          ("set_counter", 110_000), ("set_counter", 42), ("increment_counter", 5)]:
            with self.subTest(op=op, value=value), self.assertRaises(ValueError):
                check_update(op, value, CFG)

    def test_accepts_supported(self):
        check_update("set_status", "frozen", CFG)
        check_update("set_counter", 123_456, CFG)
        check_update("increment_counter", None, CFG)


class TestPgBuilders(unittest.TestCase):
    def test_set_status_and_counter(self):
        sql, p = pg_update("m2test_t", 5, "set_status", "review", CFG)
        self.assertIn("jsonb_set(doc, %(path)s::text[], to_jsonb(%(value)s::text), false)", sql)
        self.assertEqual(p, {"path": ["l2", "l3", "status"], "value": "review", "id": 5})
        sql, p = pg_update("m2test_t", 5, "set_counter", 123_456, CFG)
        self.assertIn("to_jsonb(%(value)s::integer)", sql)
        self.assertEqual(p["path"], ["l2", "l3", "counter"])

    def test_increment_sql_shape(self):
        sql, p = pg_update("m2test_t", 9, "increment_counter", None, CFG)
        self.assertIn(f"> {COUNTER_MAX} THEN {COUNTER_MIN}", sql)
        self.assertIn("%% 10000 = 0", sql)  # escaped modulo for psycopg parameters
        self.assertEqual(p, {"path": ["l2", "l3", "counter"], "id": 9})

    def test_increment_logic_matches_m1(self):
        for v in BOUNDARY_COUNTERS:
            self.assertEqual(pg_increment_python(v), next_counter(v), v)


class TestMongoBuilders(unittest.TestCase):
    def test_set_operations(self):
        self.assertEqual(mongo_update("set_status", "queued", CFG), {"$set": {"l2.l3.status": "queued"}})
        self.assertEqual(mongo_update("set_counter", 200_001, CFG), {"$set": {"l2.l3.counter": 200_001}})
        self.assertEqual(mongo_update("set_status", "active", load_config(size_kb=1, depth=1, count=1000)),
                         {"$set": {"status": "active"}})

    def test_increment_pipeline_matches_m1(self):
        pipeline = mongo_update("increment_counter", None, CFG)
        self.assertIsInstance(pipeline, list)
        (stage,) = pipeline
        (path, expr), = stage["$set"].items()
        self.assertEqual(path, "l2.l3.counter")
        for v in BOUNDARY_COUNTERS:
            doc = {"l2": {"l3": {"counter": v}}}
            self.assertEqual(eval_agg(expr, doc), next_counter(v), v)


class TestUpdateSizeInvarianceThroughStore(unittest.TestCase):
    """Logical JSON and BSON sizes stay exact after supported updates applied via the adapter interface."""

    def test_all_ops_keep_logical_sizes(self):
        for size, depth in ((1, 1), (4, 3), (16, 5)):
            cfg = load_config(size_kb=size, depth=depth, count=1000)
            store = FakeStore()
            load_dataset(store, cfg, batch_size=500)
            for doc_id in (0, 499, 999):
                before_bson = document_size(store.get_document(doc_id))
                ops = [("set_status", s) for s in cfg.statuses] + [("set_counter", v) for v in BOUNDARY_COUNTERS]
                ops += [("increment_counter", None)] * 3
                for op, value in ops:
                    with self.subTest(size=size, depth=depth, id=doc_id, op=op, value=value):
                        self.assertEqual(store.apply_update(doc_id, op, value, cfg), 1)
                        doc = store.get_document(doc_id)
                        self.assertEqual(len(dumps(doc).encode()), cfg.target_bytes)
                        self.assertEqual(document_size(doc), before_bson)
                self.assertTrue(get_path(store.get_document(doc_id), field_path(depth, "status")) in cfg.statuses)


if __name__ == "__main__":
    unittest.main()
