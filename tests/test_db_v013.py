"""M2 v0.1.3 regression tests (approval E.2, 2026-12-05).

v0.1.3 = v0.1.2 plus the M2 changes imported with the E1 package R2b:
* ``PROTECTED_NAMES``: ``m2test_d3_plan`` (retained M2 validation evidence) can never be reset;
* ``E1_TEST_PREFIX``: ``e1test_*`` targets are resettable;
* ``MongoStore(..., write_concern=...)`` and the loader's ``write_concern`` metadata, used only when
  a write concern is given explicitly (M3 E1); without it, M2 behaviour and metadata are unchanged.

Tests 1-6 below; test 7 is the unchanged existing suite. No database or driver is required; test 5
uses the real ``pymongo.WriteConcern`` and skips with a reason when pymongo is not installed.
"""
from __future__ import annotations

import copy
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

import bench.db  # noqa: E402
from bench.db.base import METADATA_NAME, UnsafeResetError, check_resettable, resettable, validate_name  # noqa: E402
from bench.db.connections import MongoSettings, PostgresSettings  # noqa: E402
from bench.db.equivalence import compare_reports, validate_store  # noqa: E402
from bench.db.loader import load_dataset  # noqa: E402
from bench.db.mongo import MongoStore  # noqa: E402
from bench.db.postgres import PostgresStore  # noqa: E402
from bench.generator import load_config  # noqa: E402

PROTECTED = "m2test_d3_plan"
CFG = load_config(size_kb=1, depth=3, count=1000)
ENV = {"POSTGRES_USER": "benchmark", "POSTGRES_PASSWORD": "pw", "POSTGRES_DB": "benchmark",
       "MONGO_INITDB_ROOT_USERNAME": "benchmark", "MONGO_INITDB_ROOT_PASSWORD": "pw"}

# Load-metadata keys written by the v0.1.2 loader (identical to the 16 keys of the v0.1.2 reports
# in results/m2/ for target m2test_d3_plan).
V012_METADATA_KEYS = {
    "status", "dataset", "generator_config", "engine", "server_version", "target", "batch_size", "method",
    "order", "id_storage", "loader_version", "loaded", "started_at", "finished_at", "error", "reset_requested",
}
V012_MONGO_METHOD = "insert_many(ordered=True) per batch, server default write concern"


class TestProtectedNames(unittest.TestCase):
    def test_1_m2test_d3_plan_is_never_resettable(self):
        self.assertEqual(validate_name(PROTECTED), PROTECTED)   # still a valid name (it exists in both engines)
        self.assertFalse(resettable(PROTECTED))
        with self.assertRaises(UnsafeResetError) as ctx:
            check_resettable(PROTECTED)
        self.assertIn(PROTECTED, str(ctx.exception))
        self.assertTrue(resettable("m2test_x"))                 # the protection is specific to this name

    def test_2_e1test_prefix_boundary(self):
        for name in ("e1test_s4kb_d3", "e1test_x", "e1test_"):
            with self.subTest(name=name):
                self.assertTrue(resettable(name))
        for name in ("e1test", "e1testx", "xe1test_a", "e1_test_a", "E1test_a"):
            with self.subTest(name=name):
                self.assertFalse(resettable(name))
        # "e1test_" alone passes the M2 prefix rule; E1 itself rejects it (bench/e1/targets.py).
        from bench.e1.targets import check_e1_target
        with self.assertRaises(ValueError):
            check_e1_target("e1test_")

    def test_3_drop_of_protected_target_makes_no_driver_call(self):
        conn = mock.MagicMock()
        pg = PostgresStore(PostgresSettings.from_env(dict(ENV)), target=PROTECTED, conn=conn)
        for action in (pg.drop_target, lambda: pg.prepare(reset=True)):
            with self.subTest(engine="postgres", action=action), self.assertRaises(UnsafeResetError):
                action()
        self.assertEqual(conn.mock_calls, [])

        client = mock.MagicMock()
        mg = MongoStore(MongoSettings.from_env(dict(ENV)), target=PROTECTED, client=client)
        calls_after_init = list(client.mock_calls)
        for action in (mg.drop_target, lambda: mg.prepare(reset=True)):
            with self.subTest(engine="mongo", action=action), self.assertRaises(UnsafeResetError):
                action()
        mg.coll.drop.assert_not_called()
        mg.meta.delete_one.assert_not_called()
        self.assertEqual(client.mock_calls, calls_after_init)

        fake = FakeStore(target=PROTECTED)
        with self.assertRaises(UnsafeResetError):
            load_dataset(fake, CFG, reset=True)
        self.assertIsNone(fake.metadata)      # refused before any metadata or document write
        self.assertEqual(fake.batches, [])


class TestWriteConcernBackwardCompatibility(unittest.TestCase):
    def test_4_no_write_concern_keeps_v012_behaviour_and_report_compatibility(self):
        client = mock.MagicMock()
        store = MongoStore(MongoSettings.from_env(dict(ENV)), target="m2test_mg", client=client)
        self.assertIsNone(store.write_concern_document)
        store.coll.with_options.assert_not_called()

        plain = FakeStore(engine="mongo")                       # no write_concern_document attribute
        explicit_none = FakeStore(engine="mongo")
        explicit_none.write_concern_document = None
        metas = [load_dataset(s, CFG, batch_size=250) for s in (plain, explicit_none)]
        for meta in metas:
            self.assertEqual(set(meta), V012_METADATA_KEYS)
            self.assertEqual(meta["method"], V012_MONGO_METHOD)
        strip = lambda m: {k: v for k, v in m.items() if k not in ("started_at", "finished_at")}  # noqa: E731
        self.assertEqual(strip(metas[0]), strip(metas[1]))

        rp = validate_store(load_dataset_into(FakeStore(engine="postgres")), CFG, query_limit=3)
        rm = validate_store(load_dataset_into(FakeStore(engine="mongo")), CFG, query_limit=3)
        self.assertEqual(rp["m2_version"], bench.db.__version__)
        self.assertEqual(bench.db.__version__, "0.1.3")
        old = copy.deepcopy(rm)
        old["m2_version"] = "0.1.2"                             # a report written by v0.1.2
        self.assertTrue(compare_reports(rp, old)["equivalent"])
        self.assertTrue(compare_reports(old, rp)["equivalent"])

    def test_5_explicit_write_concern_is_applied_and_recorded(self):
        try:
            from pymongo.write_concern import WriteConcern
        except ImportError:
            self.skipTest("pymongo not installed in this environment")
        wc = WriteConcern(w=1, j=True)
        colls = {"m2test_mg": mock.MagicMock(name="coll"), METADATA_NAME: mock.MagicMock(name="meta")}
        for c in colls.values():
            c.with_options.return_value = mock.MagicMock(write_concern=wc)
        client = mock.MagicMock()
        client.__getitem__.return_value.__getitem__.side_effect = lambda name: colls[name]
        store = MongoStore(MongoSettings.from_env(dict(ENV)), target="m2test_mg", client=client, write_concern=wc)
        colls["m2test_mg"].with_options.assert_called_once_with(write_concern=wc)
        colls[METADATA_NAME].with_options.assert_called_once_with(write_concern=wc)
        self.assertIs(store.coll, colls["m2test_mg"].with_options.return_value)
        self.assertIs(store.meta, colls[METADATA_NAME].with_options.return_value)
        self.assertEqual(store.write_concern_document, {"w": 1, "j": True})


class TestLoaderWriteConcernMetadata(unittest.TestCase):
    def test_6_loader_records_write_concern_only_when_present(self):
        with_wc = FakeStore(engine="mongo")
        with_wc.write_concern_document = {"w": 1, "j": True}
        meta = load_dataset(with_wc, CFG, batch_size=250)
        self.assertEqual(meta["status"], "complete")
        self.assertEqual(meta["write_concern"], {"w": 1, "j": True})
        self.assertEqual(meta["method"], "insert_many(ordered=True) per batch, explicit write concern {'w': 1, 'j': True}")
        self.assertEqual(set(meta), V012_METADATA_KEYS | {"write_concern"})
        self.assertEqual(with_wc.read_metadata()["write_concern"], {"w": 1, "j": True})   # persisted

        without = load_dataset(FakeStore(engine="mongo"), CFG, batch_size=250)
        self.assertNotIn("write_concern", without)
        self.assertEqual(without["method"], V012_MONGO_METHOD)


def load_dataset_into(store):
    load_dataset(store, CFG, batch_size=250)
    return store


if __name__ == "__main__":
    unittest.main()
