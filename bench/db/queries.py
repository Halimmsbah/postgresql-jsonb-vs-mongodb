"""Q1/Q2/Q3 definitions for both engines, and expected results from the generator.

Semantics (identical in both systems):
    Q1  category == X
    Q2  category == X AND region == Y
    Q3  score >= lo AND score < hi            (numeric comparison, half-open)

PostgreSQL forms
    path         Q1/Q2: ``(doc #>> '{l2,l3,category}'::text[]) COLLATE "C" = $1`` (text extraction of a
                        string value, compared with the binary "C" collation like MongoDB's simple
                        collation)
                 Q3   : ``(doc #> '{l2,l3,score}'::text[])::numeric >= $1 AND ... < $2``
                        The jsonb value is cast to numeric, so the comparison is numeric.
                        ``doc #>> path`` would return TEXT and compare lexicographically
                        ('99995' > '100010'), which is wrong; it is never used for Q3.
    containment  Q1/Q2 only: ``doc @> '{"l2":{"l3":{"category":"c0001"}}}'`` (the form GIN
                 indexes support). Q3 has no containment form.

    The JSON path is embedded as a SQL literal, never passed as a parameter. PostgreSQL uses an
    expression index only when the query expression equals the index expression; a parameter ($1) is
    not equal to a constant path, so with a parameterized path the index is used under custom plans
    but not under generic prepared plans (verified with EXPLAIN, docs/experiments/D3). The path comes
    only from field_path() and every element is validated before it is quoted; comparison values
    (category, region, score bounds) are always bind parameters. pg_text_expr() and pg_score_expr()
    are the single source of the expressions used by both the queries and the M3 index definitions.
MongoDB
    Q1 ``{"l2.l3.category": X}``; Q2 adds region; Q3 ``{"l2.l3.score": {"$gte": lo, "$lt": hi}}``
    with integer bounds (numeric comparison on the stored int32 values).

No indexes are created here. Expected ID sets are computed by streaming the
generator once, so every database is checked against the same ground truth.
"""
from __future__ import annotations

import hashlib
import json
import re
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


_PATH_ELEMENT_RE = re.compile(r"^[a-z][a-z0-9_]{0,62}$")


def pg_path_literal(path: list[str]) -> str:
    """Quote an internally generated JSON path as a text[] literal, e.g. '{l2,l3,category}'::text[].

    Only simple lowercase identifiers are accepted, so the literal needs no escaping and no
    arbitrary input can reach the SQL text.
    """
    if not path or not all(isinstance(e, str) and _PATH_ELEMENT_RE.match(e) for e in path):
        raise ValueError(f"invalid JSON path {path!r}")
    return "'{" + ",".join(path) + "}'::text[]"


def pg_text_expr(depth: int, field: str) -> str:
    """Text extraction with binary collation: (doc #>> '{...}'::text[]) COLLATE "C"."""
    return f'(doc #>> {pg_path_literal(pg_path(depth, field))}) COLLATE "C"'


def pg_score_expr(depth: int) -> str:
    """Numeric score: (doc #> '{...}'::text[])::numeric."""
    return f"(doc #> {pg_path_literal(pg_path(depth, 'score'))})::numeric"


# M3 B-tree expression index strategies (P3-P5). Each entry is the list of index key expressions;
# CREATE INDEX wraps each in parentheses. They are built from the same functions as the queries.
def pg_btree_index_expressions(strategy: str, depth: int) -> list[str]:
    if strategy == "P3":
        return [pg_text_expr(depth, "category")]
    if strategy == "P4":
        return [pg_text_expr(depth, "category"), pg_text_expr(depth, "region")]
    if strategy == "P5":
        return [pg_score_expr(depth)]
    raise ValueError(f"unknown B-tree strategy {strategy!r}")


def pg_btree_index_ddl(table: str, index_name: str, strategy: str, depth: int) -> str:
    """CREATE INDEX statement for a B-tree expression strategy (used by M3; not executed in M2)."""
    cols = ", ".join(f"({e})" for e in pg_btree_index_expressions(strategy, depth))
    return f"CREATE INDEX {qident(index_name)} ON {qident(table)} ({cols})"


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
        e = pg_score_expr(depth)
        return f"SELECT id FROM {t} WHERE {e} >= %s AND {e} < %s ORDER BY id", [lo, hi]
    fields = ("category",) if spec.kind == "q1" else ("category", "region")
    if spec.kind not in ("q1", "q2"):
        raise ValueError(f"unknown query kind {spec.kind!r}")
    if form == "path":
        conds, params = [], []
        for f, v in zip(fields, spec.param):
            conds.append(f"{pg_text_expr(depth, f)} = %s")  # literal path, value is a parameter (D3)
            params.append(v)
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
