"""M2 unit tests: canonical form, content/ID/metadata/index checks, report comparison (FakeStore)."""
from __future__ import annotations

import copy
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeStore, corrupt  # noqa: E402

from bench.db.equivalence import (  # noqa: E402
    canonical_json, check_ids, check_indexes, check_metadata, compare_content, compare_reports, validate_store,
)
from bench.db.loader import load_dataset  # noqa: E402
from bench.generator import field_path, load_config  # noqa: E402

CFG = load_config(size_kb=1, depth=3, count=1000)


def loaded(engine="mongo", **kw):
    s = FakeStore(engine=engine, **kw)
    load_dataset(s, CFG, batch_size=250)
    return s


class TestCanonical(unittest.TestCase):
    def test_type_strict(self):
        self.assertNotEqual(canonical_json({"a": 1}), canonical_json({"a": True}))
        self.assertNotEqual(canonical_json({"a": 1}), canonical_json({"a": 1.0}))
        self.assertNotEqual(canonical_json({"a": "1"}), canonical_json({"a": 1}))
        self.assertNotEqual(canonical_json([1, 2]), canonical_json([2, 1]))     # array order matters

    def test_key_order_irrelevant(self):  # JSONB reorders keys
        self.assertEqual(canonical_json({"b": 1, "a": {"y": 2, "x": 3}}), canonical_json({"a": {"x": 3, "y": 2}, "b": 1}))

    def test_int_subclass_same_as_int(self):  # bson Int64 decodes as an int subclass
        class I64(int):
            pass
        self.assertEqual(canonical_json({"a": I64(5)}), canonical_json({"a": 5}))


class TestContent(unittest.TestCase):
    def test_clean_dataset_passes_with_matching_checksums(self):
        r = compare_content(loaded(), CFG)
        self.assertTrue(r["passed"])
        self.assertEqual(r["compared"], 1000)
        c = r["checksums"]
        self.assertEqual(c["full_expected"], c["full_actual"])
        self.assertEqual(c["stable_expected"], c["stable_actual"])

    def test_detects_value_change(self):
        s = loaded()
        corrupt(s, 10, field_path(3, "category"), "c9999")
        r = compare_content(s, CFG)
        self.assertFalse(r["passed"])
        self.assertEqual(r["content_mismatches"]["first"], [10])

    def test_detects_type_change(self):
        s = loaded()
        doc = s.docs[5]
        doc["active"] = int(doc["active"])   # bool -> int, same JSON-equality in Python
        r = compare_content(s, CFG)
        self.assertEqual(r["content_mismatches"]["first"], [5])

    def test_detects_missing_and_extra_ids(self):
        s = loaded()
        del s.docs[500]
        s.docs[5000] = copy.deepcopy(s.docs[1])
        r = compare_content(s, CFG)
        self.assertEqual(r["missing_ids"]["first"], [500])
        self.assertEqual(r["unexpected_ids"]["first"], [5000])
        self.assertFalse(r["passed"])

    def test_detects_update_domain_violation(self):
        s = loaded()
        corrupt(s, 3, field_path(3, "status"), "archive")    # 7 chars, not allowed
        r = compare_content(s, CFG, allow_updated=True)
        self.assertEqual(r["update_domain_failures"]["first"], [3])
        self.assertEqual(r["logical_json_size_failures"]["first"], [3])

    def test_allow_updated_ignores_valid_updates_only(self):
        s = loaded()
        s.apply_update(7, "set_status", "frozen", CFG)
        s.apply_update(7, "increment_counter", None, CFG)
        exact = compare_content(s, CFG)
        relaxed = compare_content(s, CFG, allow_updated=True)
        self.assertFalse(exact["passed"])
        self.assertTrue(relaxed["passed"])
        self.assertEqual(relaxed["checksums"]["stable_expected"], relaxed["checksums"]["stable_actual"])
        self.assertNotEqual(relaxed["checksums"]["full_expected"], relaxed["checksums"]["full_actual"])

    def test_detects_shape_change(self):
        s = loaded()
        s.docs[2]["l2"]["l3"]["extra"] = {"x": 1}   # adds a fourth level
        r = compare_content(s, CFG)
        self.assertIn(2, r["field_path_or_depth_failures"]["first"])


class TestIdsMetadataIndexes(unittest.TestCase):
    def test_ids(self):
        self.assertTrue(check_ids(loaded(), CFG)["passed"])
        s = loaded()
        del s.docs[999]
        r = check_ids(s, CFG)
        self.assertFalse(r["passed"])
        self.assertTrue(any("count" in p for p in r["problems"]))

    def test_non_int64_ids_reported(self):
        s = loaded()
        s.id_summary = lambda: {"count": 1000, "min": 0, "max": 999, "distinct": 1000, "int64_ids": 990}
        r = check_ids(s, CFG)
        self.assertIn("10 _id values are not BSON int64", r["problems"])

    def test_metadata(self):
        s = loaded()
        self.assertEqual(check_metadata(s.read_metadata(), CFG), [])
        self.assertEqual(check_metadata(None, CFG), ["no load metadata found"])
        other = load_config(size_kb=4, depth=3, count=1000)
        self.assertTrue(check_metadata(s.read_metadata(), other))
        meta = s.read_metadata()
        meta["status"] = "loading"
        self.assertTrue(any("status" in p for p in check_metadata(meta, CFG)))

    def test_indexes_primary_key_only(self):
        self.assertTrue(check_indexes(loaded("postgres"))["passed"])
        self.assertTrue(check_indexes(loaded("mongo"))["passed"])
        self.assertFalse(check_indexes(loaded("mongo", index_names=["_id_", "category_1"]))["passed"])
        self.assertFalse(check_indexes(loaded("postgres", index_names=["m2test_fake_pkey", "gin_doc"]))["passed"])


class TestValidateAndCompare(unittest.TestCase):
    def test_full_validation_and_cross_engine_equivalence(self):
        rp = validate_store(loaded("postgres"), CFG, query_limit=10)
        rm = validate_store(loaded("mongo"), CFG, query_limit=10)
        self.assertTrue(rp["passed"], rp["passed_parts"])
        self.assertTrue(rm["passed"], rm["passed_parts"])
        self.assertEqual(rp["queries"]["forms"], ["path", "containment"])
        self.assertEqual(rm["queries"]["forms"], ["default"])
        cmp = compare_reports(rp, rm)
        self.assertTrue(cmp["equivalent"], cmp["reasons"])

    def test_compare_detects_differences(self):
        rp = validate_store(loaded("postgres"), CFG, query_limit=5)
        s = loaded("mongo")
        corrupt(s, 1, field_path(3, "region"), "r99")
        rm = validate_store(s, CFG, query_limit=5)
        cmp = compare_reports(rp, rm)
        self.assertFalse(cmp["equivalent"])
        self.assertTrue(any("checksum" in r for r in cmp["reasons"]))

    def test_compare_rejects_different_datasets_and_types(self):
        rp = validate_store(loaded("postgres"), CFG, query_limit=3)
        other_cfg = load_config(size_kb=1, depth=1, count=1000)
        s = FakeStore()
        load_dataset(s, other_cfg)
        ro = validate_store(s, other_cfg, query_limit=3)
        self.assertFalse(compare_reports(rp, ro)["equivalent"])
        self.assertFalse(compare_reports(rp, {"report_type": "x"})["equivalent"])

    def test_report_has_no_timing_fields(self):
        r = validate_store(loaded(), CFG, query_limit=2)
        text = str(r).lower()
        for word in ("latency", "throughput", "ops_per", "seconds"):
            self.assertNotIn(word, text)


if __name__ == "__main__":
    unittest.main()
