"""Q1/Q2/Q3 definitions for both engines, and expected results from the generator.

Semantics (identical in both systems):
    Q1  category == X
    Q2  category == X AND region == Y
    Q3  score >= lo AND score < hi            (numeric comparison, half-open)

PostgreSQL forms
    path         Q1/Q2: ``doc #>> '{l2,l3,category}' = 'c0001'`` (text extraction of a string value)
                 Q3   : ``(doc #> '{l2,l3,score}')::numeric >= lo AND ... < hi``
                        The jsonb value is cast to numeric, so the comparison is numeric.
                        ``doc #>> path`` would return TEXT and compare lexicographically
                        ('99995' > '100010'), which is wrong; it is never used for Q3.
    containment  Q1/Q2 only: ``doc @> '{"l2":{"l3":{"category":"c0001"}}}'`` (the form GIN
                 indexes support). Q3 has no containment form.
MongoDB
    Q1 ``{"l2.l3.category": X}``; Q2 adds region; Q3 ``{"l2.l3.score": {"$gte": lo, "$lt": hi}}``
    with integer bounds (numeric comparison on the stored int32 values).

No indexes are created here. Expected ID sets are computed by streaming the
generator once, so every database is checked against the same ground truth.
"""
from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass

from bench.generator import field_path, get_path, iter_docs, make_params
from bench.generator.config import GeneratorConfig

from .base import validate_name

KINDS = ("q1", "q2", "q3")

# Extra Q3 ranges whose bounds cross a change in digit count. A lexicographic
# (string) comparison returns different rows for these ranges than a numeric one
# (e.g. '9500' >= '9000' but '9500' > '11000' as text). Each range is at least
# 1,000 wide so it is non-empty for every valid dataset (count >= 1,000).
Q3_BOUNDARY_RANGES = ((0, 1_000), (9_000, 11_000), (99_000, 101_000), (999_000, 1_000_000))


@dataclass(frozen=True)
class QuerySpec:
    kind: str           # q1 | q2 | q3
    param: tuple        # q1: (category,), q2: (category, region), q3: (lo, hi)
    group: str          # "params" (from make_params) or "boundary"

    @property
    def key(self) -> str:
        return f"{self.group}:{self.kind}:" + "|".join(str(p) for p in self.param)


def build_specs(cfg: GeneratorConfig, include_boundaries: bool = True, limit: int | None = None) -> list[QuerySpec]:
    """All query specs for a dataset: make_params() lists (optionally limited) plus boundary ranges."""
    p = make_params(cfg)
    n = None if limit is None else max(int(limit), 1)
    specs = [QuerySpec("q1", (c,), "params") for c in p.q1[:n]]
    specs += [QuerySpec("q2", (c, r), "params") for c, r in p.q2[:n]]
    specs += [QuerySpec("q3", (lo, hi), "params") for lo, hi in p.q3[:n]]
    if include_boundaries:
        specs += [QuerySpec("q3", (lo, hi), "boundary") for lo, hi in Q3_BOUNDARY_RANGES]
    return specs


def expected_ids(cfg: GeneratorConfig, specs: list[QuerySpec]) -> dict[str, list[int]]:
    """Ground truth: one streaming pass over the generator (IDs come out ascending)."""
    pc, pr, ps = (field_path(cfg.depth, f) for f in ("category", "region", "score"))
    q1 = {s.param[0]: s.key for s in specs if s.kind == "q1"}
    q2 = {s.param: s.key for s in specs if s.kind == "q2"}
    q3 = [(s.param[0], s.param[1], s.key) for s in specs if s.kind == "q3"]
    out: dict[str, list[int]] = {s.key: [] for s in specs}
    for i, doc in iter_docs(cfg):
        cat, reg, score = get_path(doc, pc), get_path(doc, pr), get_path(doc, ps)
        k = q1.get(cat)
        if k:
            out[k].append(i)
        k = q2.get((cat, reg))
        if k:
            out[k].append(i)
        for lo, hi, key in q3:
            if lo <= score < hi:
                out[key].append(i)
    return out


def digest_ids(ids: list[int]) -> str:
    return hashlib.sha256((",".join(str(int(i)) for i in ids)).encode()).hexdigest()


# --------------------------------------------------------------------- PostgreSQL
def qident(name: str) -> str:
    """Quote an identifier that has already passed validate_name()."""
    return '"' + validate_name(name) + '"'


def pg_path(depth: int, field: str) -> list[str]:
    return field_path(depth, field).split(".")


def _nested(path: list[str], value) -> dict:
    node: dict = {path[-1]: value}
    for key in reversed(path[:-1]):
        node = {key: node}
    return node


def pg_query(table: str, spec: QuerySpec, depth: int, form: str = "path") -> tuple[str, list]:
    """Return (sql, params) selecting matching ids in ascending order."""
    t = qident(table)
    if spec.kind == "q3":
        if form != "path":
            raise ValueError("Q3 has no containment form")
        lo, hi = spec.param
        if not (isinstance(lo, int) and isinstance(hi, int)):
            raise TypeError("Q3 bounds must be integers")
        path = pg_path(depth, "score")
        sql = (f"SELECT id FROM {t} WHERE (doc #> %s::text[])::numeric >= %s "
               f"AND (doc #> %s::text[])::numeric < %s ORDER BY id")
        return sql, [path, lo, path, hi]
    fields = ("category",) if spec.kind == "q1" else ("category", "region")
    if spec.kind not in ("q1", "q2"):
        raise ValueError(f"unknown query kind {spec.kind!r}")
    if form == "path":
        conds, params = [], []
        for f, v in zip(fields, spec.param):
            conds.append("doc #>> %s::text[] = %s")
            params += [pg_path(depth, f), v]
        return f"SELECT id FROM {t} WHERE " + " AND ".join(conds) + " ORDER BY id", params
    if form == "containment":
        body: dict = {}
        for f, v in zip(fields, spec.param):
            _merge(body, _nested(pg_path(depth, f), v))
        return f"SELECT id FROM {t} WHERE doc @> %s::jsonb ORDER BY id", [json.dumps(body, separators=(",", ":"))]
    raise ValueError(f"unknown form {form!r}")


def _merge(a: dict, b: dict) -> None:
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict):
            _merge(a[k], v)
        else:
            a[k] = v


# ------------------------------------------------------------------------ MongoDB
def mongo_filter(spec: QuerySpec, depth: int) -> dict:
    if spec.kind == "q1":
        return {field_path(depth, "category"): spec.param[0]}
    if spec.kind == "q2":
        return {field_path(depth, "category"): spec.param[0], field_path(depth, "region"): spec.param[1]}
    if spec.kind == "q3":
        lo, hi = spec.param
        if not (isinstance(lo, int) and isinstance(hi, int)):
            raise TypeError("Q3 bounds must be integers")
        return {field_path(depth, "score"): {"$gte": lo, "$lt": hi}}
    raise ValueError(f"unknown query kind {spec.kind!r}")
