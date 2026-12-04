"""PostgreSQL adapter (psycopg 3).

Schema (primary key only; no secondary indexes in M2):

    CREATE TABLE benchmark_documents (id BIGINT PRIMARY KEY, doc JSONB NOT NULL);
    CREATE TABLE benchmark_metadata  (target TEXT PRIMARY KEY, metadata JSONB NOT NULL,
                                      updated_at TIMESTAMPTZ NOT NULL DEFAULT now());

Loading uses COPY per batch with the canonical compact JSON from the generator.
Each batch is its own transaction; load status is tracked in benchmark_metadata.
"""
from __future__ import annotations

import json
import re
from typing import Iterator

from bench.generator import dumps

from .base import (
    METADATA_NAME, DatasetState, DocumentSizeMetric, DocumentStore, LoadError, StoreInfo, check_resettable,
)
from .connections import PostgresSettings, connect_postgres
from .queries import QuerySpec, pg_query, qident
from .updates import pg_update

_TOAST_RE = re.compile(r"^pg_toast\.pg_toast_\d+$")


class PostgresStore(DocumentStore):
    engine = "postgres"

    def __init__(self, settings: PostgresSettings, target: str = "benchmark_documents", conn=None) -> None:
        super().__init__(target)
        self.settings = settings
        self.conn = conn if conn is not None else connect_postgres(settings)

    # helpers -----------------------------------------------------------------
    def _one(self, sql: str, params=None):
        try:
            row = self.conn.execute(sql, params).fetchone()
            self.conn.commit()
            return row
        except Exception:
            self.conn.rollback()
            raise

    def _all(self, sql: str, params=None) -> list:
        try:
            rows = self.conn.execute(sql, params).fetchall()
            self.conn.commit()
            return rows
        except Exception:
            self.conn.rollback()
            raise

    def _exec(self, sql: str, params=None) -> int:
        try:
            cur = self.conn.execute(sql, params)
            n = cur.rowcount
            self.conn.commit()
            return n
        except Exception:
            self.conn.rollback()
            raise

    def _exists(self, name: str) -> bool:
        return self._one("SELECT to_regclass(%s) IS NOT NULL", [name])[0]

    # lifecycle -----------------------------------------------------------------
    def info(self) -> StoreInfo:
        version = self._one("SHOW server_version")[0]
        num = int(self._one("SHOW server_version_num")[0])
        return StoreInfo("postgres", version, self.target,
                         {"server_version_num": num, **self.settings.describe()})

    def _ensure_metadata_table(self) -> None:
        self._exec(f"CREATE TABLE IF NOT EXISTS {qident_meta()} (target TEXT PRIMARY KEY, "
                   "metadata JSONB NOT NULL, updated_at TIMESTAMPTZ NOT NULL DEFAULT now())")

    def state(self) -> DatasetState:
        exists = self._exists(self.target)
        count = self.count() if exists else 0
        return DatasetState(exists, count, self.read_metadata())

    def prepare(self, reset: bool = False) -> None:
        if reset:
            self.drop_target()
        self._ensure_metadata_table()
        self._exec(f"CREATE TABLE IF NOT EXISTS {qident(self.target)} (id BIGINT PRIMARY KEY, doc JSONB NOT NULL)")

    def drop_target(self) -> None:
        check_resettable(self.target)
        self._exec(f"DROP TABLE IF EXISTS {qident(self.target)}")
        if self._exists(METADATA_NAME):
            self._exec(f"DELETE FROM {qident_meta()} WHERE target = %s", [self.target])

    def write_metadata(self, metadata: dict) -> None:
        self._ensure_metadata_table()
        self._exec(f"INSERT INTO {qident_meta()} (target, metadata) VALUES (%s, %s::jsonb) "
                   "ON CONFLICT (target) DO UPDATE SET metadata = EXCLUDED.metadata, updated_at = now()",
                   [self.target, json.dumps(metadata)])

    def read_metadata(self) -> dict | None:
        if not self._exists(METADATA_NAME):
            return None
        row = self._one(f"SELECT metadata FROM {qident_meta()} WHERE target = %s", [self.target])
        return row[0] if row else None

    # data ------------------------------------------------------------------------
    def write_batch(self, batch: list[tuple[int, dict]]) -> int:
        n = 0
        try:
            with self.conn.cursor() as cur:
                with cur.copy(f"COPY {qident(self.target)} (id, doc) FROM STDIN") as cp:
                    for doc_id, body in batch:
                        cp.write_row((int(doc_id), dumps(body)))
                        n += 1
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise
        if n != len(batch):
            raise LoadError(f"PostgreSQL wrote {n} of {len(batch)} rows")
        return n

    def count(self) -> int:
        return int(self._one(f"SELECT count(*) FROM {qident(self.target)}")[0])

    def id_summary(self) -> dict:
        n, lo, hi, distinct = self._one(
            f"SELECT count(*), min(id), max(id), count(DISTINCT id) FROM {qident(self.target)}")
        return {"count": int(n), "min": lo, "max": hi, "distinct": int(distinct),
                "id_type": "bigint (primary key)"}

    def iter_documents(self, batch_size: int = 1000) -> Iterator[tuple[int, dict]]:
        """Server-side cursor: at most ``batch_size`` rows are held client-side."""
        try:
            with self.conn.cursor(name=f"m2_iter_{self.target}") as cur:
                cur.itersize = batch_size
                cur.execute(f"SELECT id, doc FROM {qident(self.target)} ORDER BY id")
                for doc_id, doc in cur:
                    yield int(doc_id), doc
            self.conn.commit()
        except Exception:
            self.conn.rollback()
            raise

    def get_document(self, doc_id: int) -> dict | None:
        row = self._one(f"SELECT doc FROM {qident(self.target)} WHERE id = %s", [int(doc_id)])
        return row[0] if row else None

    # queries and updates ---------------------------------------------------------------
    def query_ids(self, spec: QuerySpec, depth: int, form: str | None = None) -> list[int]:
        """Matching ids, ascending. form: 'path' (default) or 'containment' (Q1/Q2 only)."""
        sql, params = pg_query(self.target, spec, depth, form or "path")
        return [int(r[0]) for r in self._all(sql, params)]

    def apply_update(self, doc_id: int, op: str, value, cfg) -> int:
        sql, params = pg_update(self.target, doc_id, op, value, cfg)
        return self._exec(sql, params)

    # inspection ---------------------------------------------------------------------
    def index_inventory(self) -> list[dict]:
        rows = self._all("SELECT indexname, indexdef FROM pg_indexes "
                         "WHERE schemaname = current_schema() AND tablename = %s ORDER BY indexname",
                         [self.target])
        return [{"name": n, "definition": d} for n, d in rows]

    def jsonb_stored_size(self, doc_id: int) -> int | None:
        """pg_column_size(doc): bytes of the stored JSONB value (after compression, if any).
        Excludes tuple header, page and index overhead; not an on-disk file size."""
        row = self._one(f"SELECT pg_column_size(doc) FROM {qident(self.target)} WHERE id = %s", [int(doc_id)])
        return int(row[0]) if row else None

    def document_size_metric(self, doc_id: int) -> DocumentSizeMetric | None:
        n = self.jsonb_stored_size(doc_id)
        if n is None:
            return None
        return DocumentSizeMetric(engine="postgres", metric="pg_column_size(doc)", level="stored_value",
                                  bytes=n, reflects_compression=True)

    def raw_storage_stats(self, flush: bool = True) -> dict:
        """Raw catalog values; parsed by storage.parse_postgres(). ``flush`` is unused
        (relation file sizes are current without a checkpoint)."""
        t = qident(self.target)
        num = int(self._one("SHOW server_version_num")[0])
        raw: dict = {
            "server_version": self._one("SHOW server_version")[0],
            "server_version_num": num,
            "default_toast_compression": self._one("SHOW default_toast_compression")[0],
            "block_size": int(self._one("SELECT current_setting('block_size')")[0]),
        }
        rel = self._one(
            "SELECT pg_relation_size(c.oid), pg_table_size(c.oid), pg_indexes_size(c.oid), "
            "pg_total_relation_size(c.oid), c.reltoastrelid::regclass::text, c.relpages, c.reltuples, "
            "c.reloptions FROM pg_class c WHERE c.oid = %s::regclass", [self.target])
        raw["relation"] = dict(zip(["heap_main_bytes", "table_bytes", "indexes_bytes", "total_bytes",
                                    "toast_relation", "relpages", "reltuples", "reloptions"], rel))
        cols = ["rows", "column_total", "column_avg", "column_min", "column_max",
                "p50", "p90", "p99", "compressed_values"]
        agg = (f"SELECT count(*), sum(pg_column_size(doc)), avg(pg_column_size(doc)), "
               f"min(pg_column_size(doc)), max(pg_column_size(doc)), "
               f"percentile_cont(0.5) WITHIN GROUP (ORDER BY pg_column_size(doc)), "
               f"percentile_cont(0.9) WITHIN GROUP (ORDER BY pg_column_size(doc)), "
               f"percentile_cont(0.99) WITHIN GROUP (ORDER BY pg_column_size(doc)), "
               f"count(*) FILTER (WHERE pg_column_compression(doc) IS NOT NULL)")
        if num >= 170000:  # pg_column_toast_chunk_id() exists from PostgreSQL 17
            agg += (", count(*) FILTER (WHERE pg_column_toast_chunk_id(doc) IS NOT NULL), "
                    "count(*) FILTER (WHERE pg_column_toast_chunk_id(doc) IS NOT NULL "
                    "AND pg_column_compression(doc) IS NOT NULL)")
            cols += ["external_values", "external_compressed_values"]
        raw["column"] = dict(zip(cols, self._one(agg + f" FROM {t}")))
        methods = self._all(f"SELECT pg_column_compression(doc), count(*) FROM {t} GROUP BY 1 ORDER BY 1")
        raw["compression_methods"] = {str(m): int(c) for m, c in methods}
        toast = raw["relation"]["toast_relation"]
        if toast and toast != "-" and _TOAST_RE.match(toast):
            raw["toast"] = dict(zip(["toast_main_bytes", "toast_total_bytes"], self._one(
                "SELECT pg_relation_size(%s::regclass), pg_total_relation_size(%s::regclass)", [toast, toast])))
            try:  # reading chunk rows needs superuser/owner rights; sizes above do not
                raw["toast"].update(zip(["chunks", "toasted_values", "chunk_data_bytes"], self._one(
                    f"SELECT count(*), count(DISTINCT chunk_id), coalesce(sum(octet_length(chunk_data)), 0) "
                    f"FROM {toast}")))
            except Exception as exc:
                raw["toast"]["chunk_stats_error"] = type(exc).__name__
        else:
            raw["toast"] = None
        raw["indexes"] = self.index_inventory()
        return raw

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass


def qident_meta() -> str:
    return '"' + METADATA_NAME + '"'
