"""E1 sessions with mocks: PostgreSQL autocommit/durability checks, MongoDB explicit write concern."""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))  # tests/failclosed.py
import failclosed  # noqa: E402,F401  fail-closed boundary guard: must precede every application import
sys.path.insert(0, str(Path(__file__).resolve().parent))

from m2_fakes import FakeInt64  # noqa: E402

from bench.db.connections import MongoSettings, PostgresSettings  # noqa: E402
from bench.e1 import sessions as S  # noqa: E402
from bench.e1.schedule import Op  # noqa: E402
from bench.generator import load_config  # noqa: E402

ENV = {"POSTGRES_USER": "u", "POSTGRES_PASSWORD": "p", "POSTGRES_DB": "benchmark",
       "MONGO_INITDB_ROOT_USERNAME": "u", "MONGO_INITDB_ROOT_PASSWORD": "p"}
CFG = load_config(size_kb=1, depth=3, count=1000)
GOOD = {"synchronous_commit": "on", "fsync": "on", "full_page_writes": "on", "max_parallel_workers_per_gather": "0"}


def pg_conn(values=None):
    values = dict(GOOD, **(values or {}))
    conn = mock.MagicMock()
    conn.autocommit = True

    def execute(sql, params=None):
        cur = mock.MagicMock()
        if sql.startswith("SHOW "):
            cur.fetchone.return_value = (values.get(sql[5:], "x"),)
        elif sql.startswith("SELECT doc"):
            cur.fetchone.return_value = ({"category": "c0001"},)
        elif sql.startswith("UPDATE"):
            cur.rowcount = 1
        return cur
    conn.execute.side_effect = execute
    return conn


class TestPgSession(unittest.TestCase):
    def test_settings_applied_and_verified(self):
        conn = pg_conn()
        s = S.PgE1Session(PostgresSettings.from_env(ENV), "e1test_s1kb_d3", conn=conn)
        sqls = [c.args[0] for c in conn.execute.call_args_list]
        self.assertEqual(sqls[0], "SET max_parallel_workers_per_gather = 0")
        for name in GOOD:
            self.assertIn(f"SHOW {name}", sqls)
        self.assertEqual(s._settings, GOOD)

    def test_refuses_wrong_durability(self):
        for bad in ({"synchronous_commit": "off"}, {"fsync": "off"}, {"full_page_writes": "off"},
                    {"max_parallel_workers_per_gather": "2"}):
            with self.subTest(bad=bad), self.assertRaises(S.DurabilityError):
                S.PgE1Session(PostgresSettings.from_env(ENV), "e1test_s1kb_d3", conn=pg_conn(bad))

    def test_requires_autocommit(self):
        conn = pg_conn()
        conn.autocommit = False
        with self.assertRaises(S.DurabilityError):
            S.PgE1Session(PostgresSettings.from_env(ENV), "e1test_s1kb_d3", conn=conn)

    def test_read_and_update_paths_have_no_explicit_commit(self):
        conn = pg_conn()
        s = S.PgE1Session(PostgresSettings.from_env(ENV), "e1test_s1kb_d3", conn=conn)
        r = s.prepare(Op(0, "read", 7, None, None), CFG)
        self.assertEqual(r, ('SELECT doc FROM "e1test_s1kb_d3" WHERE id = %s', (7,)))
        self.assertEqual(s.read(r), {"category": "c0001"})
        u = s.prepare(Op(1, "update", 7, "set_status", "frozen"), CFG)
        self.assertIn("jsonb_set", u[0])
        self.assertEqual(s.update(u), 1)
        conn.commit.assert_not_called()

    def test_e1_targets_only(self):
        for bad in ("benchmark_documents", "m2test_d3_plan", "m2test_x", "e1test_"):
            with self.subTest(bad=bad), self.assertRaises(ValueError):
                S.PgE1Session(PostgresSettings.from_env(ENV), bad, conn=pg_conn())


class FakeWC:
    def __init__(self, **kw):
        self.document = dict(kw)


def mongo_client(effective=None, collation=None, index_collation=None, matched=1, acknowledged=True):
    client = mock.MagicMock()
    db = client.__getitem__.return_value
    coll = db.__getitem__.return_value.with_options.return_value
    coll.write_concern.document = effective if effective is not None else {"w": 1, "j": True}
    opts = {"collation": collation} if collation else {}
    db.command.return_value = {"cursor": {"firstBatch": [{"name": "e1test_s1kb_d3", "options": opts}]}}
    idx = {"_id_": {"key": [("_id", 1)]}}
    if index_collation:
        idx["x_1"] = {"key": [("x", 1)], "collation": index_collation}
    coll.index_information.return_value = idx
    coll.update_one.return_value = mock.MagicMock(matched_count=matched, acknowledged=acknowledged)
    coll.find_one.side_effect = lambda f, projection=None, *a, **kw: (
        {"category": "c0001"} if projection == {"_id": 0} else {"_id": f["_id"], "category": "c0001"})
    return client, coll


class TestMongoSession(unittest.TestCase):
    def _session(self, **kw):
        client, coll = mongo_client(**kw)
        with mock.patch.object(S, "_write_concern_cls", return_value=FakeWC), \
                mock.patch.object(S, "_int64_cls", return_value=FakeInt64):
            s = S.MongoE1Session(MongoSettings.from_env(ENV), "e1test_s1kb_d3", client=client)
        return s, client, coll

    def test_explicit_write_concern(self):
        s, client, coll = self._session()
        wc = client.__getitem__.return_value.__getitem__.return_value.with_options.call_args.kwargs["write_concern"]
        self.assertEqual(wc.document, {"w": 1, "j": True})
        self.assertEqual(s._write_concern, {"w": 1, "j": True})

    def test_wrong_effective_write_concern_refused(self):
        with self.assertRaises(S.DurabilityError):
            self._session(effective={"w": 1})

    def test_non_simple_collation_refused(self):
        with self.assertRaises(S.DurabilityError):
            self._session(collation={"locale": "en"})
        with self.assertRaises(S.DurabilityError):
            self._session(index_collation={"locale": "fr"})

    def test_read_filters_on_id_and_excludes_id_from_payload(self):
        s, client, coll = self._session()
        r = s.prepare(Op(0, "read", 7, None, None), CFG)
        self.assertEqual(r, {"_id": FakeInt64(7)})              # primary-key lookup on _id
        self.assertIsInstance(r["_id"], FakeInt64)
        doc = s.read(r)
        self.assertNotIn("_id", doc)
        self.assertEqual(doc, {"category": "c0001"})
        args = coll.find_one.call_args
        self.assertEqual(args.args[0], {"_id": FakeInt64(7)})
        self.assertEqual(args.args[1], {"_id": 0})
        self.assertEqual(S.MONGO_READ_PROJECTION, {"_id": 0})

    def test_pg_read_selects_doc_column_only(self):
        s = S.PgE1Session(PostgresSettings.from_env(ENV), "e1test_s1kb_d3", conn=pg_conn())
        sql, params = s.prepare(Op(0, "read", 7, None, None), CFG)
        self.assertTrue(sql.startswith("SELECT doc FROM "))
        self.assertNotIn("id,", sql.split("FROM")[0])

    def test_read_update_requests(self):
        s, client, coll = self._session()
        r = s.prepare(Op(0, "read", 7, None, None), CFG)
        self.assertEqual(s.read(r)["category"], "c0001")
        u = s.prepare(Op(1, "update", 7, "increment_counter", None), CFG)
        self.assertIsInstance(u[1], list)                       # server-side pipeline
        self.assertEqual(s.update(u), 1)

    def test_checkpoint_counter_mongodb_8_0_18_layout(self):
        # serverStatus.wiredTiger as reported by MongoDB 8.0.18 (no "transaction checkpoints" key)
        s, client, coll = self._session()
        client.admin.command.return_value = {"wiredTiger": {
            "transaction": {"transaction checkpoint currently running": 0},
            "checkpoint": {"number of checkpoints started by api": 4,
                           "number of checkpoints started by compaction": 0,
                           "total failed number of checkpoints": 0,
                           "total succeed number of checkpoints": 4}}}
        self.assertEqual(s._checkpoints(), 4)
        client.admin.command.return_value = {"wiredTiger": {"transaction": {}}}    # key missing
        self.assertIsNone(s._checkpoints())
        client.admin.command.return_value = {}                                     # no wiredTiger section
        self.assertIsNone(s._checkpoints())

    def test_unacknowledged_write_is_an_error(self):
        s, client, coll = self._session(acknowledged=False)
        with self.assertRaises(S.DurabilityError):
            s.update(s.prepare(Op(1, "update", 7, "set_status", "frozen"), CFG))


if __name__ == "__main__":
    unittest.main()
