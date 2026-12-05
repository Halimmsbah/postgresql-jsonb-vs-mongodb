"""M2 unit tests: connections, naming/reset rules, ID mapping and adapter behaviour with mocks.

No database or driver is required; tests that need the real ``bson`` package skip
with a reason when pymongo is not installed.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))  # m2_fakes

from m2_fakes import FakeInt64  # noqa: E402

from bench.db.base import (  # noqa: E402
    DEFAULT_DOCUMENTS, METADATA_NAME, LoadError, UnsafeResetError, check_resettable, resettable, validate_name,
)
from bench.db.connections import (  # noqa: E402
    ConfigError, MongoSettings, PostgresSettings, _scrub, mongo_client_kwargs, postgres_connect_kwargs,
    read_env_file,
)
from bench.db.mongo import INT64_ID_OVERHEAD, MongoStore, split_mongo_doc, to_mongo_doc  # noqa: E402
from bench.db.postgres import PostgresStore  # noqa: E402
from bench.generator import load_config, make_doc  # noqa: E402
from bench.generator.bson_size import document_size, id_overhead  # noqa: E402

SECRET = "s3cr3t-Pa55"
ENV = {"POSTGRES_USER": "benchmark", "POSTGRES_PASSWORD": SECRET, "POSTGRES_DB": "benchmark",
       "MONGO_INITDB_ROOT_USERNAME": "benchmark", "MONGO_INITDB_ROOT_PASSWORD": SECRET}


class TestEnvAndSettings(unittest.TestCase):
    def test_env_file_parsing_does_not_override(self):
        with tempfile.TemporaryDirectory() as d:
            p = Path(d) / ".env"
            p.write_text("# comment\nexport A=1\nB='two'\nC=\"three\"\nEXISTING=new\n\nNOEQUALS\n")
            env = {"EXISTING": "old"}
            loaded = read_env_file(p, env)
            self.assertEqual(env, {"EXISTING": "old", "A": "1", "B": "two", "C": "three"})
            self.assertEqual(sorted(loaded), ["A", "B", "C"])

    def test_missing_env_file_is_ignored(self):
        self.assertEqual(read_env_file("/nonexistent/.env", {}), [])

    def test_defaults_match_compose_ports(self):
        pg, mg = PostgresSettings.from_env(dict(ENV)), MongoSettings.from_env(dict(ENV))
        self.assertEqual((pg.host, pg.port), ("127.0.0.1", 5433))
        self.assertEqual((mg.host, mg.port), ("127.0.0.1", 27018))
        self.assertEqual(mg.auth_db, "admin")          # root user lives in admin
        self.assertEqual(mg.database, "benchmark")

    def test_overrides_and_invalid_port(self):
        env = dict(ENV, BENCH_PG_PORT="6000", BENCH_MONGO_HOST="db")
        self.assertEqual(PostgresSettings.from_env(env).port, 6000)
        self.assertEqual(MongoSettings.from_env(env).host, "db")
        with self.assertRaises(ConfigError):
            PostgresSettings.from_env(dict(ENV, BENCH_PG_PORT="x"))
        with self.assertRaises(ConfigError):
            PostgresSettings.from_env(dict(ENV, BENCH_PG_PORT="70000"))

    def test_missing_variables_named_without_values(self):
        with self.assertRaises(ConfigError) as cm:
            PostgresSettings.from_env({"POSTGRES_PASSWORD": SECRET})
        msg = str(cm.exception)
        self.assertIn("POSTGRES_USER", msg)
        self.assertNotIn(SECRET, msg)

    def test_password_never_in_repr_or_describe(self):
        for s in (PostgresSettings.from_env(dict(ENV)), MongoSettings.from_env(dict(ENV))):
            self.assertNotIn(SECRET, repr(s))
            self.assertNotIn(SECRET, str(s))
            self.assertNotIn(SECRET, str(s.describe()))

    def test_connection_kwargs(self):
        pk = postgres_connect_kwargs(PostgresSettings.from_env(dict(ENV)))
        self.assertEqual(pk["port"], 5433)
        self.assertEqual(pk["dbname"], "benchmark")
        mk = mongo_client_kwargs(MongoSettings.from_env(dict(ENV)))
        self.assertEqual(mk["authSource"], "admin")
        self.assertTrue(mk["directConnection"])
        self.assertNotIn("mongodb://", str({k: v for k, v in mk.items() if k != "password"}))

    def test_scrub(self):
        self.assertEqual(_scrub(f"auth failed for {SECRET}", SECRET), "auth failed for ***")


class TestNamesAndReset(unittest.TestCase):
    def test_validate_name(self):
        for ok in ("benchmark_documents", "m2test_abc", "_x"):
            self.assertEqual(validate_name(ok), ok)
        for bad in ("Bench", "a-b", "a;drop", "", "x" * 64, METADATA_NAME, 'a"b', "1abc"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                validate_name(bad)

    def test_reset_allowlist(self):
        self.assertTrue(resettable(DEFAULT_DOCUMENTS))
        self.assertTrue(resettable("m2test_x"))
        for name in ("other_table", "benchmark_documents_v2", "results"):
            self.assertFalse(resettable(name))
            with self.assertRaises(UnsafeResetError):
                check_resettable(name)


class TestIdMapping(unittest.TestCase):
    def test_to_mongo_doc_int64_first_and_body_unchanged(self):
        body = make_doc(7, load_config(size_kb=1, depth=3, count=1000))
        stored = to_mongo_doc(7, body, FakeInt64)
        self.assertEqual(list(stored)[0], "_id")
        self.assertIsInstance(stored["_id"], FakeInt64)
        self.assertEqual(int(stored["_id"]), 7)
        self.assertNotIn("_id", body)
        doc_id, back = split_mongo_doc(stored)
        self.assertEqual((doc_id, back), (7, body))
        self.assertIs(type(doc_id), int)

    def test_to_mongo_doc_rejects_bad_ids(self):
        for bad in (-1, True, 1.0, "1"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                to_mongo_doc(bad, {}, FakeInt64)
        with self.assertRaises(ValueError):
            to_mongo_doc(1, {"_id": 5}, FakeInt64)

    def test_int64_overhead_constant(self):
        self.assertEqual(INT64_ID_OVERHEAD, 13)
        self.assertEqual(id_overhead(2 ** 40), 13)   # M1 helper agrees for int64 values

    def test_real_bson_int64(self):
        try:
            import bson
            from bson.int64 import Int64
        except ImportError:
            self.skipTest("pymongo/bson not installed in this environment")
        body = make_doc(3, load_config(size_kb=1, depth=1, count=1000))
        stored = to_mongo_doc(3, body)              # real Int64 via lazy import
        self.assertIsInstance(stored["_id"], Int64)
        raw = bson.encode(stored)
        self.assertEqual(len(raw), document_size(body) + INT64_ID_OVERHEAD)
        self.assertEqual(raw[4], 0x12)               # first element type byte: 0x12 = int64
        decoded = bson.decode(raw)
        self.assertEqual(int(decoded["_id"]), 3)


class TestPostgresStoreWithMocks(unittest.TestCase):
    def _store(self):
        conn = mock.MagicMock()
        store = PostgresStore(PostgresSettings.from_env(dict(ENV)), target="m2test_pg", conn=conn)
        return store, conn

    def test_write_batch_uses_copy_and_commits(self):
        store, conn = self._store()
        cp = conn.cursor.return_value.__enter__.return_value.copy.return_value.__enter__.return_value
        cfg = load_config(size_kb=1, depth=1, count=1000)
        batch = [(i, make_doc(i, cfg)) for i in range(3)]
        self.assertEqual(store.write_batch(batch), 3)
        sql = conn.cursor.return_value.__enter__.return_value.copy.call_args[0][0]
        self.assertEqual(sql, 'COPY "m2test_pg" (id, doc) FROM STDIN')
        self.assertEqual(cp.write_row.call_count, 3)
        first = cp.write_row.call_args_list[0][0][0]
        self.assertEqual(first[0], 0)
        self.assertEqual(len(first[1]), 1024)      # canonical compact JSON, exact size
        conn.commit.assert_called_once()

    def test_write_batch_rolls_back_on_error(self):
        store, conn = self._store()
        conn.cursor.return_value.__enter__.return_value.copy.side_effect = RuntimeError("unique violation")
        with self.assertRaises(RuntimeError):
            store.write_batch([(0, {})])
        conn.rollback.assert_called_once()
        conn.commit.assert_not_called()

    def test_drop_target_refuses_non_allowlisted(self):
        conn = mock.MagicMock()
        store = PostgresStore(PostgresSettings.from_env(dict(ENV)), target="other_table", conn=conn)
        with self.assertRaises(UnsafeResetError):
            store.drop_target()
        conn.execute.assert_not_called()


class TestMongoStoreWithMocks(unittest.TestCase):
    def _store(self):
        client = mock.MagicMock()
        store = MongoStore(MongoSettings.from_env(dict(ENV)), target="m2test_mg", client=client)
        return store, store.coll

    def test_write_batch_ordered_insert_many_with_int64(self):
        store, coll = self._store()
        coll.insert_many.return_value.inserted_ids = [0, 1]
        cfg = load_config(size_kb=1, depth=1, count=1000)
        with mock.patch("bench.db.mongo.int64_type", return_value=FakeInt64):
            self.assertEqual(store.write_batch([(0, make_doc(0, cfg)), (1, make_doc(1, cfg))]), 2)
        docs = coll.insert_many.call_args[0][0]
        self.assertTrue(coll.insert_many.call_args[1]["ordered"])
        self.assertTrue(all(isinstance(d["_id"], FakeInt64) for d in docs))

    def test_short_write_raises(self):
        store, coll = self._store()
        coll.insert_many.return_value.inserted_ids = [0]
        with mock.patch("bench.db.mongo.int64_type", return_value=FakeInt64):
            with self.assertRaises(LoadError):
                store.write_batch([(0, {}), (1, {})])

    def test_drop_target_refuses_non_allowlisted(self):
        client = mock.MagicMock()
        store = MongoStore(MongoSettings.from_env(dict(ENV)), target="users", client=client)
        with self.assertRaises(UnsafeResetError):
            store.drop_target()
        store.coll.drop.assert_not_called()


class TestDocumentSizeMetric(unittest.TestCase):
    """Per-document sizes state what they measure; MongoDB $bsonSize is never called physical."""

    def test_postgres_metric_is_stored_value(self):
        conn = mock.MagicMock()
        conn.execute.return_value.fetchone.return_value = (1100,)
        store = PostgresStore(PostgresSettings.from_env(dict(ENV)), target="m2test_pg", conn=conn)
        m = store.document_size_metric(3)
        self.assertEqual((m.engine, m.metric, m.level, m.bytes), ("postgres", "pg_column_size(doc)", "stored_value", 1100))
        self.assertTrue(m.reflects_compression)
        self.assertFalse(m.is_on_disk_storage)
        self.assertIn("pg_column_size(doc)", conn.execute.call_args[0][0])

    def test_mongo_metric_is_logical_bson(self):
        client = mock.MagicMock()
        store = MongoStore(MongoSettings.from_env(dict(ENV)), target="m2test_mg", client=client)
        store.coll.aggregate.return_value = iter([{"_id": 3, "s": 1046}])
        with mock.patch("bench.db.mongo.int64_type", return_value=FakeInt64):
            m = store.document_size_metric(3)
        self.assertEqual((m.engine, m.metric, m.level, m.bytes), ("mongo", "$bsonSize", "logical_bson", 1046))
        self.assertFalse(m.reflects_compression)
        self.assertFalse(m.is_on_disk_storage)
        pipeline = store.coll.aggregate.call_args[0][0]
        self.assertEqual(pipeline[1], {"$project": {"s": {"$bsonSize": "$$ROOT"}}})

    def test_absent_document_returns_none(self):
        conn = mock.MagicMock()
        conn.execute.return_value.fetchone.return_value = None
        pg = PostgresStore(PostgresSettings.from_env(dict(ENV)), target="m2test_pg", conn=conn)
        self.assertIsNone(pg.document_size_metric(99))
        client = mock.MagicMock()
        mg = MongoStore(MongoSettings.from_env(dict(ENV)), target="m2test_mg", client=client)
        mg.coll.aggregate.return_value = iter([])
        with mock.patch("bench.db.mongo.int64_type", return_value=FakeInt64):
            self.assertIsNone(mg.document_size_metric(99))

    def test_metric_cannot_claim_on_disk_storage_or_unknown_level(self):
        from bench.db.base import DocumentSizeMetric
        with self.assertRaises(ValueError):
            DocumentSizeMetric("mongo", "$bsonSize", "logical_bson", 10, False, is_on_disk_storage=True)
        with self.assertRaises(ValueError):
            DocumentSizeMetric("mongo", "$bsonSize", "physical", 10, False)

    def test_old_ambiguous_api_removed(self):
        for cls in (PostgresStore, MongoStore):
            self.assertFalse(hasattr(cls, "physical_document_size"))
        self.assertTrue(hasattr(PostgresStore, "jsonb_stored_size"))
        self.assertTrue(hasattr(MongoStore, "bson_logical_size"))


class TestPackageIndependence(unittest.TestCase):
    def test_m1_does_not_import_db_package(self):
        code = ("import sys; import bench.generator, bench.generator.cli, bench.generator.validate; "
                "print([m for m in sys.modules if m.startswith('bench.db')])")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True,
                             env=failclosed.child_env())
        self.assertEqual(out.stdout.strip(), "[]")

    def test_db_package_imports_without_drivers_loaded(self):
        code = ("import sys; import bench.db.cli, bench.db.queries, bench.db.updates, bench.db.storage, "
                "bench.db.equivalence, bench.db.loader, bench.db.postgres, bench.db.mongo; "
                "print([m for m in ('psycopg', 'pymongo') if m in sys.modules])")
        out = subprocess.run([sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True,
                             env=failclosed.child_env())
        self.assertEqual(out.stdout.strip(), "[]")


if __name__ == "__main__":
    unittest.main()
