"""E2/E3 database sessions: the E1 sessions (same durability checks, same update requests) on
e2_*/e3_* targets, plus index, query, plan, counter and bulk-insert operations.

Timed calls (the caller holds the clock):
  run_query(request)          one query; returns all rows / documents, decoded by the driver
  update(request)             inherited from E1 (acknowledged, durable)
  pg: copy_batch / insert_batch(rows), mongo: insert_many(docs)   one batch, committed / {w:1, j:true}
Everything else is untimed.
"""
from __future__ import annotations

import json
import re
import time

from bench.db.connections import MongoSettings, PostgresSettings, connect_mongo, postgres_connect_kwargs
from bench.db.queries import pg_query, mongo_filter, qident
from bench.e1.sessions import DurabilityError, MongoE1Session, PgE1Session, REQUIRED_PG, _int64_cls, _write_concern_cls
from bench.generator import dumps

from . import design


def _clock() -> float:
    return time.perf_counter()


# --------------------------------------------------------------------------- PostgreSQL
class PgSession(PgE1Session):
    def __init__(self, settings: PostgresSettings, target: str, experiment: str, conn=None,
                 require_wal_timing: bool = True) -> None:
        self.target = design.check_target(experiment, target)
        self.experiment = experiment
        if conn is None:
            import psycopg
            conn = psycopg.connect(**postgres_connect_kwargs(settings), autocommit=True)
        self.conn = conn
        if not getattr(self.conn, "autocommit", False):
            raise DurabilityError("E2/E3 PostgreSQL session must use autocommit")
        self.conn.execute("SET max_parallel_workers_per_gather = 0")
        self._read_sql = f"SELECT doc FROM {qident(self.target)} WHERE id = %s"
        self._settings = self._verify()
        self._settings["track_wal_io_timing"] = self._show("track_wal_io_timing")
        if require_wal_timing and self._settings["track_wal_io_timing"] != "on":
            raise DurabilityError("track_wal_io_timing must be on for E2/E3 (DECISIONS D-20)")

    # ---- indexes
    def secondary_indexes(self) -> list[str]:
        rows = self.conn.execute(
            "SELECT i.indexrelid::regclass::text FROM pg_index i WHERE i.indrelid = %s::regclass "
            "AND NOT i.indisprimary ORDER BY 1", [self.target]).fetchall()
        return [r[0] for r in rows]

    def drop_secondary_indexes(self) -> list[str]:
        dropped = []
        for name in self.secondary_indexes():
            bare = name.split(".")[-1].strip('"')
            if not design.is_bench_index(bare, self.target):
                raise RuntimeError(f"unexpected secondary index {name!r} on {self.target}")
            self.conn.execute(f"DROP INDEX {qident(bare)}")
            dropped.append(bare)
        return dropped

    def build_index(self, strategy: str, depth: int) -> dict:
        ddl = design.pg_index_ddl(self.target, strategy, depth)
        if ddl is None:
            return {"strategy": strategy, "ddl": None, "build_s": None}
        settings = {k: self._show(k) for k in ("maintenance_work_mem", "max_parallel_maintenance_workers")}
        t0 = _clock()
        self.conn.execute(ddl)
        build = _clock() - t0
        t1 = _clock()
        self.conn.execute(f"ANALYZE {qident(self.target)}")
        return {"strategy": strategy, "ddl": ddl, "build_s": build, "analyze_s": _clock() - t1, "settings": settings}

    def index_sizes(self) -> dict:
        rows = self.conn.execute(
            "SELECT c.relname, pg_relation_size(i.indexrelid) FROM pg_index i JOIN pg_class c ON c.oid = i.indexrelid "
            "WHERE i.indrelid = %s::regclass ORDER BY 1", [self.target]).fetchall()
        return {n: int(s) for n, s in rows}

    def storage(self) -> dict:
        d = self.diagnostics()
        return {"sizes": d.get("sizes"), "indexes": self.index_sizes(), "table_stats": d.get("table_stats")}

    # ---- queries
    def query_request(self, spec, depth: int, form: str):
        sql, params = pg_query(self.target, spec, depth, form)
        prefix = f"SELECT id FROM {qident(self.target)} WHERE "
        if not sql.startswith(prefix):
            raise ValueError("unexpected query text")
        return ("SELECT id, doc FROM " + sql[len("SELECT id FROM "):], tuple(params))

    def run_query(self, request):
        sql, params = request
        return self.conn.execute(sql, params).fetchall()

    @staticmethod
    def result_ids(rows) -> list[int]:
        return [int(r[0]) for r in rows]

    def explain(self, request) -> dict:
        sql, params = request
        plan = self.conn.execute("EXPLAIN (FORMAT JSON) " + sql, params).fetchone()[0]
        return design.pg_plan_summary(plan)

    def explain_generic(self, request) -> dict:
        """The plan psycopg's prepared statement may switch to (plan_cache_mode = auto)."""
        sql, params = request
        n = 0

        def nxt(_):
            nonlocal n
            n += 1
            return f"${n}"
        generic_sql = re.sub(r"%s", nxt, sql)
        plan = self.conn.execute("EXPLAIN (FORMAT JSON, GENERIC_PLAN) " + generic_sql).fetchone()[0]
        return design.pg_plan_summary(plan)

    def prepared_statements(self) -> list[dict]:
        rows = self.conn.execute("SELECT statement, generic_plans, custom_plans FROM pg_prepared_statements").fetchall()
        return [{"statement": s[:160], "generic_plans": int(g), "custom_plans": int(c)} for s, g, c in rows]

    # ---- counters (deltas are computed by the caller)
    def counters(self) -> dict:
        self.conn.execute("SELECT pg_stat_force_next_flush()")
        self.conn.execute("SELECT 1")
        out = {"taken_at_epoch": time.time()}
        out["wal"] = self.conn.execute("SELECT row_to_json(w) FROM pg_stat_wal w").fetchone()[0]
        try:
            rows = self.conn.execute("SELECT row_to_json(s) FROM pg_stat_io s WHERE object = 'wal' ORDER BY backend_type, context").fetchall()
            out["io_wal"] = [r[0] for r in rows]
        except Exception as exc:
            out["io_wal"] = {"error": type(exc).__name__}
        row = self.conn.execute("SELECT n_tup_ins, n_tup_upd, n_tup_hot_upd, n_live_tup, n_dead_tup "
                                "FROM pg_stat_user_tables WHERE relid = %s::regclass", [self.target]).fetchone()
        out["table"] = dict(zip(["n_tup_ins", "n_tup_upd", "n_tup_hot_upd", "n_live_tup", "n_dead_tup"], row or []))
        row = self.conn.execute("SELECT heap_blks_read, heap_blks_hit, idx_blks_read, idx_blks_hit, toast_blks_read, "
                                "toast_blks_hit, tidx_blks_read, tidx_blks_hit FROM pg_statio_user_tables "
                                "WHERE relid = %s::regclass", [self.target]).fetchone()
        out["statio"] = dict(zip(["heap_blks_read", "heap_blks_hit", "idx_blks_read", "idx_blks_hit", "toast_blks_read",
                                  "toast_blks_hit", "tidx_blks_read", "tidx_blks_hit"], [int(x or 0) for x in (row or [])]))
        out["checkpointer"] = dict(zip(["num_timed", "num_requested"], self.conn.execute(
            "SELECT num_timed, num_requested FROM pg_stat_checkpointer").fetchone()))
        return out

    # ---- E3 bulk insert (each call is one committed transaction: autocommit)
    def copy_batch(self, rows) -> int:
        n = 0
        with self.conn.cursor() as cur:
            with cur.copy(f"COPY {qident(self.target)} (id, doc) FROM STDIN") as cp:
                for doc_id, body in rows:
                    cp.write_row((doc_id, dumps(body)))
                    n += 1
        return n

    def insert_sql(self, n: int) -> str:
        return f"INSERT INTO {qident(self.target)} (id, doc) VALUES " + ",".join(["(%s,%s::jsonb)"] * n)

    def insert_batch(self, rows, sql: str) -> int:
        params = []
        for doc_id, body in rows:
            params.append(doc_id)
            params.append(dumps(body))
        return self.conn.execute(sql, params).rowcount


# --------------------------------------------------------------------------- MongoDB
class MongoSession(MongoE1Session):
    def __init__(self, settings: MongoSettings, target: str, experiment: str, client=None) -> None:
        self.target = design.check_target(experiment, target)
        self.experiment = experiment
        self.client = client if client is not None else connect_mongo(settings)
        self.db = self.client[settings.database]
        self.coll = self.db[self.target].with_options(write_concern=_write_concern_cls()(w=1, j=True))
        self.Int64 = _int64_cls()
        wc = dict(self.coll.write_concern.document)
        if wc != {"w": 1, "j": True}:
            raise DurabilityError(f"MongoDB write concern is {wc}, expected {{'w': 1, 'j': True}}")
        self._write_concern = wc
        self._collation = self._verify_collation()

    def secondary_indexes(self) -> list[str]:
        return sorted(n for n in self.coll.index_information() if n != "_id_")

    def drop_secondary_indexes(self) -> list[str]:
        names = self.secondary_indexes()
        for n in names:
            if not design.is_bench_index(n, self.target):
                raise RuntimeError(f"unexpected secondary index {n!r} on {self.target}")
            self.coll.drop_index(n)
        return names

    def build_index(self, strategy: str, depth: int) -> dict:
        keys = design.mongo_index_keys(strategy, depth)
        if keys is None:
            return {"strategy": strategy, "keys": None, "build_s": None}
        param = self.client.admin.command({"getParameter": 1, "maxIndexBuildMemoryUsageMegabytes": 1})
        t0 = _clock()
        self.coll.create_index(keys, name=design.index_name(strategy, self.target))
        build = _clock() - t0
        return {"strategy": strategy, "keys": [list(k) for k in keys], "build_s": build,
                "settings": {"maxIndexBuildMemoryUsageMegabytes": param.get("maxIndexBuildMemoryUsageMegabytes")}}

    def index_sizes(self) -> dict:
        st = list(self.coll.aggregate([{"$collStats": {"storageStats": {}}}]))[0]["storageStats"]
        return {k: int(v) for k, v in st.get("indexSizes", {}).items()}

    def storage(self) -> dict:
        st = list(self.coll.aggregate([{"$collStats": {"storageStats": {}}}]))[0]["storageStats"]
        return {"collection": {k: st.get(k) for k in ("count", "size", "storageSize", "freeStorageSize", "totalIndexSize")},
                "indexes": {k: int(v) for k, v in st.get("indexSizes", {}).items()}}

    def query_request(self, spec, depth: int, form: str = "default"):
        return mongo_filter(spec, depth)

    def run_query(self, request):
        return list(self.coll.find(request).sort("_id", 1))

    @staticmethod
    def result_ids(docs) -> list[int]:
        return [int(d["_id"]) for d in docs]

    def explain(self, request) -> dict:
        res = self.db.command("explain", {"find": self.target, "filter": request, "sort": {"_id": 1}},
                              verbosity="executionStats")
        out = design.mongo_plan_summary(res)
        out["collection_count"] = self.coll.estimated_document_count()
        return out

    def counters(self) -> dict:
        st = self.client.admin.command("serverStatus")
        wt = st.get("wiredTiger", {})
        return {"taken_at_epoch": time.time(), "opLatencies": st.get("opLatencies"),
                "wt_log": wt.get("log"), "wiredtiger_checkpoints": self._checkpoints()}

    def mongo_docs(self, rows) -> list[dict]:
        out = []
        for doc_id, body in rows:
            d = {"_id": self.Int64(int(doc_id))}
            d.update(body)
            out.append(d)
        return out

    def insert_many(self, docs) -> int:
        res = self.coll.insert_many(docs, ordered=False)
        if not res.acknowledged:
            raise DurabilityError("unacknowledged MongoDB write")
        return len(res.inserted_ids)


def numeric_delta(before, after):
    """Recursive numeric difference of two counter snapshots (non-numeric leaves are dropped)."""
    if isinstance(before, dict) and isinstance(after, dict):
        out = {}
        for k in after:
            if k in before:
                d = numeric_delta(before[k], after[k])
                if d is not None and d != {}:
                    out[k] = d
        return out
    if isinstance(before, bool) or isinstance(after, bool):
        return None
    if isinstance(before, (int, float)) and isinstance(after, (int, float)):
        return after - before
    if isinstance(before, list) and isinstance(after, list) and len(before) == len(after):
        return [numeric_delta(b, a) for b, a in zip(before, after)]
    return None


_ = (REQUIRED_PG, json)  # re-exported names used by tests
