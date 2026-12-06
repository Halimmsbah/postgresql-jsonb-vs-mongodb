"""Dedicated E1 database sessions (timed path). M2 adapters are not modified.

Both sessions expose the same small interface used by the runner:

    prepare(op, cfg) -> request    built OUTSIDE the timed interval
    read(request)    -> document   the generated document body only, decoded by the driver
    update(request)  -> matched    returns after the durability acknowledgement
    settings() / stabilize() / diagnostics() / close()

PostgreSQL (PgE1Session)
  * Own psycopg connection with autocommit=True: a read is a single statement with
    no explicit COMMIT and leaves no transaction open; each update statement is its
    own transaction and returns only after the server has committed it. With
    synchronous_commit=on the commit waits for the WAL flush.
  * Verifies synchronous_commit=on, fsync=on, full_page_writes=on and sets
    max_parallel_workers_per_gather=0 for the session; refuses to run otherwise.
  * psycopg's automatic preparation is left at its default (approved Q10) and recorded.

MongoDB (MongoE1Session)
  * Collection handle with explicit WriteConcern(w=1, j=True) (approved Q6); the
    effective write concern is read back from the handle and must equal {w: 1, j: true}.
    update_one returns after the server acknowledged a journaled write.
  * Verifies the collection and its indexes use no non-simple collation.
  * Reads filter on {_id: Int64(id)} (primary-key lookup) and project {_id: 0}, so the
    response holds only the generated document body, never the _id key.

Equivalent payload in the timed path: one request, one response, one row/document whose
content is exactly the generated document body (the same keys and values as
bench.generator.make_doc; status/counter as left by earlier updates), decoded into a Python
dict by the driver:
  PostgreSQL  SELECT doc FROM <t> WHERE id = $1   -> the doc column only (id not selected);
              wire format: JSONB sent as JSON text, decoded by psycopg's JSON loader.
  MongoDB     find_one({_id: Int64(id)}, {_id: 0}) -> the document without _id;
              wire format: BSON, decoded by PyMongo's BSON decoder.
The key used for the lookup is not returned by either engine. Key order differs
(PostgreSQL jsonb normalises it, MongoDB keeps insertion order); verification compares
canonical JSON. The wire encodings and decoders differ by design and remain part of the
client-observed latency (threat to validity, docs/M3_E1_design.md).
"""
from __future__ import annotations

from bench.db.connections import MongoSettings, PostgresSettings, connect_mongo, postgres_connect_kwargs
from bench.db.queries import qident
from bench.db.updates import check_update, mongo_update, pg_update

from .targets import check_e1_target

REQUIRED_PG = {"synchronous_commit": "on", "fsync": "on", "full_page_writes": "on"}
MONGO_WRITE_CONCERN = {"w": 1, "j": True}


class DurabilityError(RuntimeError):
    """An engine setting required by the approved durability policy is not in effect."""


# ------------------------------------------------------------------- PostgreSQL
class PgE1Session:
    engine = "postgres"

    def __init__(self, settings: PostgresSettings, target: str, conn=None) -> None:
        self.target = check_e1_target(target)
        if conn is None:
            import psycopg
            conn = psycopg.connect(**postgres_connect_kwargs(settings), autocommit=True)
        self.conn = conn
        if not getattr(self.conn, "autocommit", False):
            raise DurabilityError("E1 PostgreSQL session must use autocommit")
        self.conn.execute("SET max_parallel_workers_per_gather = 0")
        self._read_sql = f"SELECT doc FROM {qident(self.target)} WHERE id = %s"
        self._settings = self._verify()

    def _show(self, name: str) -> str:
        return str(self.conn.execute(f"SHOW {name}").fetchone()[0])

    def _verify(self) -> dict:
        values = {k: self._show(k) for k in (*REQUIRED_PG, "max_parallel_workers_per_gather")}
        bad = {k: values[k] for k, v in REQUIRED_PG.items() if values[k] != v}
        if values["max_parallel_workers_per_gather"] != "0":
            bad["max_parallel_workers_per_gather"] = values["max_parallel_workers_per_gather"]
        if bad:
            raise DurabilityError(f"PostgreSQL settings not as approved: {bad}")
        return values

    def prepare(self, op, cfg):
        if op.kind == "read":
            return (self._read_sql, (int(op.doc_id),))
        check_update(op.update_op, op.value, cfg)
        return pg_update(self.target, op.doc_id, op.update_op, op.value, cfg)

    def read(self, request):
        sql, params = request
        row = self.conn.execute(sql, params).fetchone()
        return row[0] if row else None

    def update(self, request) -> int:
        sql, params = request
        return self.conn.execute(sql, params).rowcount

    def transaction_idle(self) -> bool:
        from psycopg.pq import TransactionStatus
        return self.conn.info.transaction_status == TransactionStatus.IDLE

    def settings(self) -> dict:
        import psycopg
        extra = {k: self._show(k) for k in ("server_version", "plan_cache_mode", "wal_sync_method",
                                            "shared_buffers", "effective_cache_size", "autovacuum",
                                            "default_transaction_isolation")}
        return {"engine": "postgres", "driver": f"psycopg {psycopg.__version__}", "autocommit": True,
                "psycopg_prepare_threshold": getattr(self.conn, "prepare_threshold", None),
                "psycopg_prepared_max": getattr(self.conn, "prepared_max", None),
                "verified": dict(self._settings), **extra,
                "read_statement": self._read_sql + "  -- one statement, autocommit, no explicit COMMIT",
                "update_ack": "autocommit statement returns after commit; synchronous_commit=on waits for WAL flush"}

    def stabilize(self) -> dict:
        steps = []
        for sql in (f"VACUUM (ANALYZE) {qident(self.target)}", "CHECKPOINT"):
            self.conn.execute(sql)          # errors propagate: never silently ignored
            steps.append({"statement": sql, "status": "ok"})
        return {"engine": "postgres", "steps": steps}

    def diagnostics(self) -> dict:
        """Physical-state snapshot (untimed). pg_stat_* counters are cumulative per relation
        (a reload creates a new relation, so they restart at 0) and can lag by about a second;
        n_dead_tup is an estimate. vacuum_in_progress lists phases of any (auto)vacuum running
        on the target right now, so an autovacuum still running at the end is not missed."""
        import time as _time
        out = {"taken_at_epoch": _time.time()}
        queries = {
            "table_stats": ("SELECT n_live_tup, n_dead_tup, n_tup_ins, n_tup_upd, n_tup_hot_upd, vacuum_count, "
                            "autovacuum_count, analyze_count, autoanalyze_count, "
                            "extract(epoch FROM last_autovacuum)::float8, extract(epoch FROM last_autoanalyze)::float8 "
                            "FROM pg_stat_user_tables WHERE relid = %s::regclass", [self.target]),
            "sizes": ("SELECT pg_relation_size(c.oid), pg_table_size(c.oid), pg_indexes_size(c.oid), "
                      "pg_total_relation_size(c.oid), "
                      "COALESCE(pg_total_relation_size(NULLIF(c.reltoastrelid, 0)), 0) "
                      "FROM pg_class c WHERE c.oid = %s::regclass", [self.target]),
            "checkpointer": ("SELECT num_timed, num_requested FROM pg_stat_checkpointer", None),
            "autovacuum_settings": ("SELECT current_setting('autovacuum'), "
                                    "current_setting('autovacuum_vacuum_threshold'), "
                                    "current_setting('autovacuum_vacuum_scale_factor'), "
                                    "current_setting('autovacuum_naptime')", None),
        }
        names = {"table_stats": ["n_live_tup", "n_dead_tup", "n_tup_ins", "n_tup_upd", "n_tup_hot_upd",
                                 "vacuum_count", "autovacuum_count", "analyze_count", "autoanalyze_count",
                                 "last_autovacuum_epoch", "last_autoanalyze_epoch"],
                 "sizes": ["heap_main_bytes", "table_bytes", "indexes_bytes", "total_bytes", "toast_total_bytes"],
                 "checkpointer": ["checkpoints_timed", "checkpoints_requested"],
                 "autovacuum_settings": ["autovacuum", "vacuum_threshold", "vacuum_scale_factor", "naptime"]}
        for key, (sql, params) in queries.items():
            try:
                row = self.conn.execute(sql, params).fetchone()
                out[key] = dict(zip(names[key], row)) if row else None
            except Exception as exc:  # recorded, not hidden
                out[key] = {"error": type(exc).__name__}
        try:
            rows = self.conn.execute("SELECT phase FROM pg_stat_progress_vacuum WHERE relid = %s::regclass",
                                     [self.target]).fetchall()
            out["vacuum_in_progress"] = [r[0] for r in rows]
        except Exception as exc:
            out["vacuum_in_progress"] = {"error": type(exc).__name__}
        return {"engine": "postgres", **out}

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass


# ---------------------------------------------------------------------- MongoDB
def _write_concern_cls():
    from pymongo.write_concern import WriteConcern
    return WriteConcern


def _int64_cls():
    from bson.int64 import Int64
    return Int64


MONGO_READ_PROJECTION = {"_id": 0}   # timed reads return the document body only (as PostgreSQL's SELECT doc)


class MongoE1Session:
    engine = "mongo"

    def __init__(self, settings: MongoSettings, target: str, client=None) -> None:
        self.target = check_e1_target(target)
        self.client = client if client is not None else connect_mongo(settings)
        self.db = self.client[settings.database]
        self.coll = self.db[self.target].with_options(write_concern=_write_concern_cls()(w=1, j=True))
        self.Int64 = _int64_cls()
        wc = dict(self.coll.write_concern.document)
        if wc != MONGO_WRITE_CONCERN:
            raise DurabilityError(f"MongoDB write concern is {wc}, expected {MONGO_WRITE_CONCERN}")
        self._write_concern = wc
        self._collation = self._verify_collation()

    def _verify_collation(self) -> dict:
        info = self.db.command("listCollections", filter={"name": self.target})["cursor"]["firstBatch"]
        coll_collation = (info[0].get("options", {}).get("collation") if info else None)
        index_collations = {name: spec.get("collation") for name, spec in self.coll.index_information().items()
                            if spec.get("collation")}
        non_simple = []
        if coll_collation and coll_collation.get("locale") != "simple":
            non_simple.append("collection")
        non_simple += [n for n, c in index_collations.items() if c.get("locale") != "simple"]
        if non_simple:
            raise DurabilityError(f"non-simple collation found on {non_simple}; E1 requires binary comparison")
        return {"collection": coll_collation or "simple (default)", "indexes_with_collation": index_collations}

    def prepare(self, op, cfg):
        f = {"_id": self.Int64(int(op.doc_id))}
        if op.kind == "read":
            return f
        check_update(op.update_op, op.value, cfg)
        return (f, mongo_update(op.update_op, op.value, cfg))

    def read(self, request):
        return self.coll.find_one(request, MONGO_READ_PROJECTION)

    def update(self, request) -> int:
        f, u = request
        result = self.coll.update_one(f, u)
        if not result.acknowledged:
            raise DurabilityError("unacknowledged MongoDB write")
        return result.matched_count

    def transaction_idle(self) -> bool:
        return True  # single-document operations without sessions/transactions

    def settings(self) -> dict:
        import pymongo
        build = self.client.admin.command("buildInfo")
        return {"engine": "mongo", "driver": f"pymongo {pymongo.version}", "server_version": build.get("version"),
                "write_concern": self._write_concern, "collation": self._collation,
                "update_ack": "update_one returns after acknowledgement of a journaled write (w:1, j:true)"}

    def _checkpoints(self):
        wt = self.client.admin.command("serverStatus").get("wiredTiger", {})
        txn = wt.get("transaction", {})
        for key in ("transaction checkpoints", "transaction checkpoints completed"):
            if key in txn:
                return txn[key]
        # MongoDB 8.0 (verified on 8.0.18): the counter is in wiredTiger.checkpoint
        ckpt = wt.get("checkpoint", {})
        return ckpt.get("total succeed number of checkpoints") if isinstance(ckpt, dict) else None

    def stabilize(self) -> dict:
        before = self._checkpoints()
        result = self.client.admin.command("fsync")          # no lock; errors propagate
        after = self._checkpoints()
        return {"engine": "mongo", "steps": [{"command": "{fsync: 1}", "status": "ok" if result.get("ok") else "failed",
                                              "result": {k: result.get(k) for k in ("ok", "numFiles")}}],
                "wiredtiger_checkpoints_before": before, "wiredtiger_checkpoints_after": after,
                "note": "fsync flushes pending writes (MongoDB 8.0 docs); a checkpoint is recorded only if observed"}

    def diagnostics(self) -> dict:
        try:
            status = self.client.admin.command("serverStatus")
            wt = status.get("wiredTiger", {})
            cache = {k: v for k, v in wt.get("cache", {}).items()
                     if k in ("bytes currently in the cache", "maximum bytes configured", "tracked dirty bytes in the cache",
                              "pages evicted by application threads", "unmodified pages evicted", "modified pages evicted")
                     or "history store" in k}
            stats = list(self.coll.aggregate([{"$collStats": {"storageStats": {}}}]))[0]["storageStats"]
            import time as _time
            return {"engine": "mongo", "taken_at_epoch": _time.time(),
                    "wiredtiger_checkpoints": self._checkpoints(), "cache": cache,
                    "collection": {k: stats.get(k) for k in ("count", "size", "storageSize", "freeStorageSize",
                                                             "totalIndexSize")}}
        except Exception as exc:
            return {"engine": "mongo", "error": type(exc).__name__}

    def close(self) -> None:
        try:
            self.client.close()
        except Exception:
            pass
