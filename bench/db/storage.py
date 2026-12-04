"""Storage inspection: logical vs physical sizes, reported separately per engine.

Three different quantities are never mixed:

* logical JSON bytes  - compact UTF-8 JSON of the bodies (generator definition, ID excluded);
* logical BSON bytes  - MongoDB ``$bsonSize`` (uncompressed BSON, with and without the int64 ``_id``);
* physical bytes      - what each engine stores (PostgreSQL heap/TOAST/index files, WiredTiger
                        compressed files). These are engine-specific and NOT directly comparable.

The parsers below are pure functions over the raw values returned by the adapters,
so they are unit-tested without a database. Nothing here measures time.
"""
from __future__ import annotations

import re
from decimal import Decimal

from bench.generator.config import GeneratorConfig

from .mongo import INT64_ID_OVERHEAD


def _num(v):
    """Convert Decimal/Int64/float-integral values to plain JSON numbers."""
    if v is None:
        return None
    if isinstance(v, bool):
        return v
    if isinstance(v, Decimal):
        return int(v) if v == v.to_integral_value() else float(v)
    if isinstance(v, int):
        return int(v)
    if isinstance(v, float):
        return int(v) if v.is_integer() else v
    return v


def _ratio(a, b):
    return round(a / b, 4) if a is not None and b else None


def logical_section(cfg: GeneratorConfig) -> dict:
    return {
        "documents": cfg.count,
        "json_bytes_per_document": cfg.target_bytes,
        "json_bytes_total": cfg.count * cfg.target_bytes,
        "definition": "compact UTF-8 JSON of the generated body, ID excluded (generator definition)",
    }


# --------------------------------------------------------------------- PostgreSQL
def parse_postgres(raw: dict, cfg: GeneratorConfig) -> dict:
    col = {k: _num(v) for k, v in (raw.get("column") or {}).items()}
    rel = {k: _num(v) if k not in ("toast_relation", "reloptions") else v
           for k, v in (raw.get("relation") or {}).items()}
    toast = {k: _num(v) for k, v in (raw.get("toast") or {}).items()} if raw.get("toast") else None
    rows = col.get("rows") or 0
    compressed = col.get("compressed_values")
    external = col.get("external_values")
    ext_comp = col.get("external_compressed_values")
    if external is not None and ext_comp is not None and compressed is not None:
        classes = {
            "inline_uncompressed": rows - compressed - (external - ext_comp),
            "inline_compressed": compressed - ext_comp,
            "external_uncompressed": external - ext_comp,
            "external_compressed": ext_comp,
            "source": "pg_column_compression() and pg_column_toast_chunk_id()",
        }
    else:
        classes = {"compressed": compressed, "note": "pg_column_toast_chunk_id() unavailable (PostgreSQL < 17); "
                                                     "inline vs external split not measured"}
    logical = logical_section(cfg)
    return {
        "engine": "postgres",
        "server_version": raw.get("server_version"),
        "settings": {"default_toast_compression": raw.get("default_toast_compression"),
                     "block_size": _num(raw.get("block_size")),
                     "table_reloptions": rel.get("reloptions")},
        "logical": logical,
        "jsonb_column": {
            "rows": rows,
            "pg_column_size_total": col.get("column_total"),
            "pg_column_size_avg": col.get("column_avg"),
            "pg_column_size_min": col.get("column_min"),
            "pg_column_size_max": col.get("column_max"),
            "pg_column_size_p50": col.get("p50"),
            "pg_column_size_p90": col.get("p90"),
            "pg_column_size_p99": col.get("p99"),
            "definition": "pg_column_size(doc): bytes used to store each JSONB value "
                          "(after compression if compressed; out-of-line values counted by their stored size)",
        },
        "value_storage_classes": classes,
        "compression_methods": raw.get("compression_methods"),
        "relation_bytes": {
            "heap_main": rel.get("heap_main_bytes"),
            "table_including_toast": rel.get("table_bytes"),
            "indexes": rel.get("indexes_bytes"),
            "total_relation": rel.get("total_bytes"),
            "toast_relation_name": rel.get("toast_relation"),
            "relpages": rel.get("relpages"),
            "reltuples": rel.get("reltuples"),
        },
        "toast": toast,
        "indexes": raw.get("indexes"),
        "ratios": {
            "jsonb_column_to_logical_json": _ratio(col.get("column_total"), logical["json_bytes_total"]),
            "total_relation_to_logical_json": _ratio(rel.get("total_bytes"), logical["json_bytes_total"]),
        },
    }


# ------------------------------------------------------------------------ MongoDB
_COMPRESSOR_RE = re.compile(r"block_compressor=([a-z0-9_]*)")


def parse_mongo(raw: dict, cfg: GeneratorConfig) -> dict:
    bson = {k: _num(v) for k, v in (raw.get("bson") or {}).items() if k != "_id"}
    cs = raw.get("collstats") or {}
    db = raw.get("dbstats") or {}
    wt = cs.get("wiredTiger") or {}
    bm = wt.get("block-manager") or {}
    comp = _COMPRESSOR_RE.search(wt.get("creationString", "") or "")
    n = bson.get("n") or 0
    total = bson.get("total")
    logical = logical_section(cfg)
    return {
        "engine": "mongo",
        "server_version": raw.get("server_version"),
        "fsync_before_measurement": raw.get("fsync"),
        "logical": logical,
        "bson_logical": {
            "documents": n,
            "bson_size_total_with_id": total,
            "bson_size_avg_with_id": bson.get("avg"),
            "bson_size_min_with_id": bson.get("min"),
            "bson_size_max_with_id": bson.get("max"),
            "id_overhead_per_document": INT64_ID_OVERHEAD,
            "bson_size_total_body_only": (total - n * INT64_ID_OVERHEAD) if total is not None else None,
            "definition": "$bsonSize of each stored document: uncompressed BSON, logical (not on-disk) size",
        },
        "collection": {
            "count": _num(cs.get("count")),
            "size": _num(cs.get("size")),
            "avgObjSize": _num(cs.get("avgObjSize")),
            "storageSize": _num(cs.get("storageSize")),
            "freeStorageSize": _num(cs.get("freeStorageSize")),
            "totalIndexSize": _num(cs.get("totalIndexSize")),
            "indexSizes": {k: _num(v) for k, v in (cs.get("indexSizes") or {}).items()},
            "totalSize": _num(cs.get("totalSize")),
            "nindexes": _num(cs.get("nindexes")),
            "definition": "$collStats storageStats: size = uncompressed data; storageSize = allocated "
                          "(compressed) WiredTiger file space for the collection",
        },
        "database": {k: _num(db.get(k)) for k in
                     ("collections", "objects", "dataSize", "storageSize", "indexSize", "totalSize")},
        "wiredtiger": {
            "block_compressor": comp.group(1) if comp else None,
            "file_size_bytes": _num(bm.get("file size in bytes")),
            "file_bytes_available_for_reuse": _num(bm.get("file bytes available for reuse")),
        },
        "indexes": raw.get("indexes"),
        "ratios": {
            "storage_to_uncompressed_data": _ratio(_num(cs.get("storageSize")), _num(cs.get("size"))),
            "storage_to_logical_json": _ratio(_num(cs.get("storageSize")), logical["json_bytes_total"]),
            "bson_body_to_logical_json": _ratio((total - n * INT64_ID_OVERHEAD) if total is not None else None,
                                                logical["json_bytes_total"]),
        },
        "note": "database-level dbStats include the benchmark_metadata collection",
    }


def inspect(store, cfg: GeneratorConfig, flush: bool = True) -> dict:
    raw = store.raw_storage_stats(flush=flush)
    if store.engine == "postgres":
        report = parse_postgres(raw, cfg)
    elif store.engine == "mongo":
        report = parse_mongo(raw, cfg)
    else:
        raise ValueError(f"unknown engine {store.engine!r}")
    report["target"] = store.target
    report["comparability_note"] = ("Physical sizes are engine-specific (PostgreSQL TOAST/pglz-or-lz4 per value vs "
                                    "WiredTiger block compression); they are not directly equivalent.")
    return report
