"""D3 experiment: do the M2 query builder's Q1/Q2/Q3 path forms use the M3 B-tree expression indexes
under custom AND generic prepared plans?

Emits a psql script (stdout) that uses only a TEMP table, so it is safe on the research database:

    python docs/experiments/D3/d3_builder_explain.py --depth 3 --count 20000 \
      | docker compose --env-file .env -f docker/compose.yaml exec -T postgres \
          psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 > d3_explain_pg19.txt

The SQL is produced by bench.db.queries (pg_query, pg_btree_index_ddl), i.e. exactly what M2/M3 run.
Documents come from the M1 generator. No driver is needed to generate the script.
"""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from bench.db.queries import QuerySpec, pg_btree_index_ddl, pg_query  # noqa: E402
from bench.generator import dumps, iter_docs, load_config, make_params  # noqa: E402

TABLE = "m2test_d3_explain"


def to_prepare(sql: str) -> tuple[str, int]:
    n = 0

    def repl(_):
        nonlocal n
        n += 1
        return f"${n}"
    return re.sub(r"%s", repl, sql), n


def lit(v) -> str:
    if isinstance(v, int):
        return str(v)
    assert re.match(r"^[a-z0-9]+$", v), v        # generator values only (c0001, r05)
    return f"'{v}'"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--depth", type=int, default=3)
    ap.add_argument("--count", type=int, default=20_000)
    ap.add_argument("--size-kb", type=int, default=1)
    a = ap.parse_args()
    cfg = load_config(size_kb=a.size_kb, depth=a.depth, count=a.count)
    p = make_params(cfg)
    out = sys.stdout.write
    out("\\pset pager off\nSELECT version();\nSET max_parallel_workers_per_gather = 0;\n")
    out(f"CREATE TEMP TABLE {TABLE} (id BIGINT PRIMARY KEY, doc JSONB NOT NULL);\n")
    out(f"COPY {TABLE} (id, doc) FROM STDIN;\n")
    for i, body in iter_docs(cfg):
        out(f"{i}\t{dumps(body)}\n")            # ASCII, no tabs/backslashes in generated JSON
    out("\\.\n")
    specs = {"q1": QuerySpec("q1", (p.q1[0],), "params"),
             "q2": QuerySpec("q2", tuple(p.q2[0]), "params"),
             "q3": QuerySpec("q3", tuple(p.q3[0]), "params")}
    for kind, spec in specs.items():
        sql, _ = to_prepare(pg_query(TABLE, spec, a.depth)[0])
        out(f"PREPARE d3_{kind} AS {sql};\n")
    # One strategy at a time, as in M3 (support matrix: P3 -> Q1, P4 -> Q1 and Q2, P5 -> Q3).
    plan = [("P3", ["q1"]), ("P4", ["q1", "q2"]), ("P5", ["q3"])]
    for strategy, kinds in plan:
        index = f"{TABLE}_{strategy.lower()}"
        out(pg_btree_index_ddl(TABLE, index, strategy, a.depth) + ";\n")
        out(f"ANALYZE {TABLE};\n")
        for kind in kinds:
            args = ", ".join(lit(v) for v in pg_query(TABLE, specs[kind], a.depth)[1])
            for mode in ("force_custom_plan", "force_generic_plan"):
                out(f"\\echo '##### depth={a.depth} strategy={strategy} {kind} expected_index={index} mode={mode}'\n")
                out(f"SET plan_cache_mode = {mode};\n")
                out(f"EXPLAIN (COSTS OFF) EXECUTE d3_{kind}({args});\n")
        out(f"DROP INDEX {index};\n")
    out(f"DEALLOCATE ALL;\nDROP TABLE {TABLE};\n")


if __name__ == "__main__":
    main()
