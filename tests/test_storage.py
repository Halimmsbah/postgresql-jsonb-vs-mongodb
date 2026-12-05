"""M2 unit tests: storage metric parsing (fixtures shaped like real catalog / collStats output)."""
from __future__ import annotations

import json
import sys
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeStore  # noqa: E402

from bench.db.storage import _num, inspect, parse_mongo, parse_postgres  # noqa: E402
from bench.generator import load_config  # noqa: E402

CFG = load_config(size_kb=4, depth=3, count=20_000)

PG_RAW = {
    "server_version": "19.0 (Debian 19.0-2.pgdg12+1)", "server_version_num": 190000,
    "default_toast_compression": "pglz", "block_size": 8192,
    "relation": {"heap_main_bytes": 30_000_000, "table_bytes": 60_000_000, "indexes_bytes": 450_000,
                 "total_bytes": 60_450_000, "toast_relation": "pg_toast.pg_toast_16390", "relpages": 3662,
                 "reltuples": 20000.0, "reloptions": None},
    "column": {"rows": 20_000, "column_total": 48_000_000, "column_avg": Decimal("2400.0000000000000000"),
               "column_min": 2300, "column_max": 2500, "p50": 2401.0, "p90": 2450.0, "p99": 2490.0,
               "compressed_values": 20_000, "external_values": 12_000, "external_compressed_values": 12_000},
    "compression_methods": {"pglz": 20_000},
    "toast": {"toast_main_bytes": 30_000_000, "toast_total_bytes": 30_500_000, "chunks": 24_000,
              "toasted_values": 12_000, "chunk_data_bytes": Decimal("29000000")},
    "indexes": [{"name": "benchmark_documents_pkey", "definition": "CREATE UNIQUE INDEX ..."}],
}

MONGO_RAW = {
    "server_version": "8.0.18", "fsync": {"ok": 1.0, "numFiles": 1},
    "bson": {"_id": None, "n": 20_000, "total": 82_820_000, "avg": 4141.0, "min": 4141, "max": 4141},
    "collstats": {"count": 20_000, "size": 82_820_000, "avgObjSize": 4141, "storageSize": 40_000_000,
                  "freeStorageSize": 4096, "totalIndexSize": 300_000, "indexSizes": {"_id_": 300_000},
                  "totalSize": 40_300_000, "nindexes": 1,
                  "wiredTiger": {"creationString": "access_pattern_hint=none,block_compressor=snappy,cache_resident=false",
                                 "block-manager": {"file size in bytes": 40_000_000,
                                                   "file bytes available for reuse": 4096}}},
    "dbstats": {"collections": 2, "objects": 20_001, "dataSize": 82_821_000.0, "storageSize": 40_020_000.0,
                "indexSize": 320_000.0, "totalSize": 40_340_000.0, "ok": 1.0},
    "indexes": [{"name": "_id_", "key": [["_id", 1]], "unique": False}],
}


class TestNum(unittest.TestCase):
    def test_conversions(self):
        self.assertEqual(_num(Decimal("2400.000")), 2400)
        self.assertEqual(_num(Decimal("2400.5")), 2400.5)
        self.assertEqual(_num(5.0), 5)
        self.assertEqual(_num(5.25), 5.25)
        self.assertIsNone(_num(None))
        self.assertIs(_num(True), True)


class TestPostgresParse(unittest.TestCase):
    def test_storage_classes_and_sizes(self):
        r = parse_postgres(PG_RAW, CFG)
        c = r["value_storage_classes"]
        self.assertEqual(c["inline_uncompressed"], 0)
        self.assertEqual(c["inline_compressed"], 8_000)
        self.assertEqual(c["external_compressed"], 12_000)
        self.assertEqual(c["external_uncompressed"], 0)
        self.assertEqual(sum(v for k, v in c.items() if k != "source"), 20_000)
        self.assertEqual(r["jsonb_column"]["pg_column_size_avg"], 2400)
        self.assertEqual(r["logical"]["json_bytes_total"], 20_000 * 4096)
        self.assertEqual(r["settings"]["default_toast_compression"], "pglz")
        self.assertEqual(r["toast"]["chunk_data_bytes"], 29_000_000)
        self.assertAlmostEqual(r["ratios"]["jsonb_column_to_logical_json"], round(48_000_000 / 81_920_000, 4))
        json.dumps(r)  # JSON-serializable (no Decimal left)

    def test_pre_17_without_chunk_id(self):
        raw = json.loads(json.dumps(PG_RAW, default=str))
        for k in ("external_values", "external_compressed_values"):
            raw["column"].pop(k)
        r = parse_postgres(raw, CFG)
        self.assertIn("unavailable", r["value_storage_classes"]["note"])

    def test_no_toast_relation(self):
        raw = dict(PG_RAW, toast=None)
        self.assertIsNone(parse_postgres(raw, CFG)["toast"])


class TestMongoParse(unittest.TestCase):
    def test_logical_vs_physical(self):
        r = parse_mongo(MONGO_RAW, CFG)
        b = r["bson_logical"]
        self.assertEqual(b["bson_size_total_body_only"], 82_820_000 - 20_000 * 13)
        self.assertEqual(r["collection"]["storageSize"], 40_000_000)
        self.assertEqual(r["collection"]["totalIndexSize"], 300_000)
        self.assertEqual(r["database"]["indexSize"], 320_000)
        self.assertEqual(r["wiredtiger"]["block_compressor"], "snappy")
        self.assertEqual(r["wiredtiger"]["file_size_bytes"], 40_000_000)
        self.assertAlmostEqual(r["ratios"]["storage_to_uncompressed_data"], round(40_000_000 / 82_820_000, 4))
        json.dumps(r)

    def test_missing_wiredtiger_section(self):
        raw = json.loads(json.dumps(MONGO_RAW))
        raw["collstats"].pop("wiredTiger")
        r = parse_mongo(raw, CFG)
        self.assertIsNone(r["wiredtiger"]["block_compressor"])
        self.assertIsNone(r["wiredtiger"]["file_size_bytes"])


class TestInspectDispatch(unittest.TestCase):
    def test_dispatch_by_engine(self):
        for engine, raw in (("postgres", PG_RAW), ("mongo", MONGO_RAW)):
            s = FakeStore(engine=engine)
            s.raw_stats = raw
            r = inspect(s, CFG)
            self.assertEqual(r["engine"], engine)
            self.assertIn("not directly equivalent", r["comparability_note"])

    def test_unknown_engine(self):
        s = FakeStore(engine="sqlite")
        with self.assertRaises(ValueError):
            inspect(s, CFG)


if __name__ == "__main__":
    unittest.main()
