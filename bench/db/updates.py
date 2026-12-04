"""Server-side forms of the M1 supported updates (no new operations).

The semantics are defined by ``bench.generator.updates`` (M1). Each operation
is translated for both engines using ``field_path()`` and executed atomically
on the server:

    set_status(v)        status  := v            (v in cfg.statuses, all equal length)
    set_counter(v)       counter := v            (v in the fixed-width counter domain)
    increment_counter()  counter := next value   (wraps 999999 -> 100001, skips xx0000)

``increment_counter`` mirrors ``bench.generator.domains.next_counter`` exactly:
n = old + 1; if n > COUNTER_MAX then COUNTER_MIN; elif n mod 10000 = 0 then n + 1.
No timing is done here (M3).
"""
from __future__ import annotations

from bench.generator.config import GeneratorConfig
from bench.generator.domains import COUNTER_MAX, COUNTER_MIN, is_valid_counter
from bench.generator.updates import SUPPORTED_UPDATES

from .queries import pg_path, qident
from bench.generator import field_path


def check_update(op: str, value, cfg: GeneratorConfig) -> None:
    """Reject anything that is not an M1 supported update with a valid value."""
    if op not in SUPPORTED_UPDATES:
        raise ValueError(f"unsupported update {op!r}; supported: {SUPPORTED_UPDATES}")
    if op == "set_status" and value not in cfg.statuses:
        raise ValueError(f"status {value!r} not in {cfg.statuses}")
    if op == "set_counter" and not is_valid_counter(value):
        raise ValueError(f"counter {value!r} outside the fixed-width domain")
    if op == "increment_counter" and value is not None:
        raise ValueError("increment_counter takes no value")


def pg_update(table: str, doc_id: int, op: str, value, cfg: GeneratorConfig) -> tuple[str, dict]:
    check_update(op, value, cfg)
    t = qident(table)
    if op == "set_status":
        sql = f"UPDATE {t} SET doc = jsonb_set(doc, %(path)s::text[], to_jsonb(%(value)s::text), false) WHERE id = %(id)s"
        return sql, {"path": pg_path(cfg.depth, "status"), "value": value, "id": int(doc_id)}
    if op == "set_counter":
        sql = f"UPDATE {t} SET doc = jsonb_set(doc, %(path)s::text[], to_jsonb(%(value)s::integer), false) WHERE id = %(id)s"
        return sql, {"path": pg_path(cfg.depth, "counter"), "value": int(value), "id": int(doc_id)}
    old = "(doc #>> %(path)s::text[])::integer"
    expr = (f"CASE WHEN {old} + 1 > {COUNTER_MAX} THEN {COUNTER_MIN} "
            f"WHEN ({old} + 1) %% 10000 = 0 THEN {old} + 2 "
            f"ELSE {old} + 1 END")
    sql = f"UPDATE {t} SET doc = jsonb_set(doc, %(path)s::text[], to_jsonb({expr}), false) WHERE id = %(id)s"
    return sql, {"path": pg_path(cfg.depth, "counter"), "id": int(doc_id)}


def mongo_update(op: str, value, cfg: GeneratorConfig):
    """Return the update document (or pipeline) for update_one({'_id': Int64(id)}, ...)."""
    check_update(op, value, cfg)
    if op == "set_status":
        return {"$set": {field_path(cfg.depth, "status"): value}}
    if op == "set_counter":
        return {"$set": {field_path(cfg.depth, "counter"): int(value)}}  # Python int < 2^31 -> int32
    path = field_path(cfg.depth, "counter")
    n = {"$add": ["$" + path, 1]}  # int32 + int32 stays int32 in this domain
    return [{"$set": {path: {"$let": {
        "vars": {"n": n},
        "in": {"$cond": [
            {"$gt": ["$$n", COUNTER_MAX]}, COUNTER_MIN,
            {"$cond": [{"$eq": [{"$mod": ["$$n", 10000]}, 0]}, {"$add": ["$$n", 1]}, "$$n"]},
        ]},
    }}}}]
