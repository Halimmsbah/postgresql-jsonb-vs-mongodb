"""Pure E2/E3 design: grids, index definitions, run order and plan checks (no I/O).

E2 (docs/e2e3/DECISIONS.md D-09..D-14)
  datasets   1 and 16 KiB x depth 1 and 5, 20,000 documents, seed 42
  strategies PostgreSQL: P0 (primary key only), PA B-tree(category), PB B-tree(category, region),
                         PC GIN jsonb_path_ops (containment form; PostgreSQL only)
             MongoDB:    M0 (_id only), MA {category: 1}, MB {category: 1, region: 1}
  pairs      none = P0/M0, a = PA/MA, b = PB/MB, c = PC (PostgreSQL only)
  queries    Q1 category = X (~0.1 %), Q2 category = X AND region = Y (~0.005 %), 100 parameters each

E3 (D-15..D-17)
  methods    pg_insert (multi-row INSERT per batch), pg_copy (COPY per batch), mongo_insert_many (unordered)
  factors    batch 100 | 1000; sizes 1/4/16 KiB x depths 1/3/5; index none | a (PA / MA)
"""
from __future__ import annotations

import random
import re

from bench.db.queries import pg_text_expr, qident
from bench.generator import field_path

# ------------------------------------------------------------------ targets
_TARGET_RE = {"e2": re.compile(r"^e2_[a-z0-9_]{1,55}$"), "e3": re.compile(r"^e3_[a-z0-9_]{1,55}$")}
PROTECTED = ("benchmark_documents", "benchmark_metadata", "m2test_d3_plan")


def check_target(experiment: str, name: str) -> str:
    if name in PROTECTED or experiment not in _TARGET_RE or not _TARGET_RE[experiment].match(name):
        raise ValueError(f"{name!r} is not an {experiment} target (allowed: {experiment}_[a-z0-9_]+)")
    return name


def target(experiment: str, size_kb: int, depth: int, count: int | None = None) -> str:
    """e2_s1kb_d5 (20k grid) or e2_s1kb_d5_n200k (scale cells); E3 targets never carry a count."""
    base = f"{experiment}_s{int(size_kb)}kb_d{int(depth)}"
    if experiment == "e2" and count not in (None, E2_COUNT):
        if count % 1000:
            raise ValueError("scale counts must be whole thousands")
        base += f"_n{count // 1000}k"
    return check_target(experiment, base)


# ------------------------------------------------------------------ E2 grid
E2_SIZES = (1, 16)
E2_DEPTHS = (1, 5)
E2_COUNT = 20_000
E2_SCALE_COUNT = 200_000         # D-27: 1 KiB only, depths 1 and 5
E2_SCALE_SIZES = (1,)
SEED = 42
PAIRS = {"none": {"postgres": "P0", "mongo": "M0"},
         "a": {"postgres": "PA", "mongo": "MA"},
         "b": {"postgres": "PB", "mongo": "MB"},
         "c": {"postgres": "PC"}}
STRATEGIES = {"P0": "postgres", "PA": "postgres", "PB": "postgres", "PC": "postgres",
              "M0": "mongo", "MA": "mongo", "MB": "mongo"}
BASELINES = ("P0", "M0")
QUERY_KINDS = ("q1", "q2")

INDEXED_ROUNDS = 20          # measured rounds over the 100 parameters per kind (2,000 queries per kind)
BASELINE_ROUNDS = 2          # full scans: 200 queries per kind (P50/P95)
WARMUP_ROUNDS = 1
BASELINE_WARMUP_QUERIES = 10  # per kind; a full warm-up round of scans would double the baseline cost
UPDATE_WARMUP = 500
UPDATE_MEASURED = 5_000


LEGACY_INDEX_PREFIX = "e2idx_"   # names used by the first smoke runs (schema-global clash, D-32)


def index_name(strategy: str, table: str) -> str:
    """Per-table index name (PostgreSQL index names are unique per schema, not per table)."""
    name = f"{check_target(table[:2], table)}__{strategy.lower()}"
    if len(name) > 63:
        raise ValueError(f"index name too long: {name}")
    return name


def is_bench_index(name: str, table: str) -> bool:
    return name.startswith(f"{table}__") or name.startswith(LEGACY_INDEX_PREFIX)


def pg_form(strategy: str) -> str:
    """Query form a PostgreSQL strategy serves: containment for GIN, path otherwise."""
    return "containment" if strategy == "PC" else "path"


def pg_index_ddl(table: str, strategy: str, depth: int) -> str | None:
    t, n = qident(table), qident(index_name(strategy, table))
    if strategy == "P0":
        return None
    if strategy == "PA":
        return f"CREATE INDEX {n} ON {t} (({pg_text_expr(depth, 'category')}))"
    if strategy == "PB":
        return f"CREATE INDEX {n} ON {t} (({pg_text_expr(depth, 'category')}), ({pg_text_expr(depth, 'region')}))"
    if strategy == "PC":
        return f"CREATE INDEX {n} ON {t} USING gin (doc jsonb_path_ops)"
    raise ValueError(f"unknown PostgreSQL strategy {strategy!r}")


def mongo_index_keys(strategy: str, depth: int) -> list[tuple[str, int]] | None:
    if strategy == "M0":
        return None
    if strategy == "MA":
        return [(field_path(depth, "category"), 1)]
    if strategy == "MB":
        return [(field_path(depth, "category"), 1), (field_path(depth, "region"), 1)]
    raise ValueError(f"unknown MongoDB strategy {strategy!r}")


def engine_order(rep: int) -> tuple[str, str]:
    if not isinstance(rep, int) or rep < 1:
        raise ValueError("repetition numbers start at 1")
    return ("postgres", "mongo") if rep % 2 == 1 else ("mongo", "postgres")


def e2_cells() -> list[tuple[int, int, int, str]]:
    """(count, size_kb, depth, pair) for the 20k grid and the 200k scale cells."""
    cells = [(E2_COUNT, s, d, p) for s in E2_SIZES for d in E2_DEPTHS for p in PAIRS]
    cells += [(E2_SCALE_COUNT, s, d, p) for s in E2_SCALE_SIZES for d in E2_DEPTHS for p in PAIRS]
    return cells


def e2_plan(reps: int, seed: int = SEED, scale_reps: int | None = None) -> list[dict]:
    """Repetition-major run list; cell order shuffled per repetition (seed + rep), engine order by rep.
    The 200k scale cells run in repetitions 1..scale_reps (default: all)."""
    scale_reps = reps if scale_reps is None else scale_reps
    runs = []
    for rep in range(1, reps + 1):
        order = [c for c in e2_cells() if c[0] == E2_COUNT or rep <= scale_reps]
        random.Random(seed + rep).shuffle(order)
        for count, size, depth, pair in order:
            for engine in engine_order(rep):
                strategy = PAIRS[pair].get(engine)
                if strategy is None:
                    continue
                runs.append({"experiment": "e2", "rep": rep, "count": count, "size_kb": size, "depth": depth,
                             "pair": pair, "engine": engine, "strategy": strategy})
    for i, r in enumerate(runs, 1):
        r["order"] = i
    return runs


# ------------------------------------------------------------------ E3 grid
E3_SIZES = (1, 4, 16)
E3_DEPTHS = (1, 3, 5)
E3_BATCHES = (100, 1000)
E3_INDEX = ("none", "a")
E3_METHODS = {"pg_insert": "postgres", "pg_copy": "postgres", "mongo_insert_many": "mongo"}
E3_DEFAULT_COUNT = 20_000
E3_MIN_WINDOW_S = 10.0


def e3_strategy(engine: str, index: str) -> str:
    if index == "none":
        return "P0" if engine == "postgres" else "M0"
    return PAIRS["a"][engine]


def e3_plan(reps: int, counts: dict | None = None, seed: int = SEED) -> list[dict]:
    """counts: {(size_kb, depth, batch, index): n_docs}; default 20,000 for every cell."""
    counts = counts or {}
    cells = [(s, d, b, x) for s in E3_SIZES for d in E3_DEPTHS for b in E3_BATCHES for x in E3_INDEX]
    runs = []
    for rep in range(1, reps + 1):
        order = list(cells)
        random.Random(seed + 1000 + rep).shuffle(order)
        for size, depth, batch, index in order:
            methods = [m for e in engine_order(rep) for m, me in E3_METHODS.items() if me == e]
            for method in methods:
                runs.append({"experiment": "e3", "rep": rep, "size_kb": size, "depth": depth, "batch": batch,
                             "index": index, "method": method, "engine": E3_METHODS[method],
                             "n_docs": int(counts.get((size, depth, batch, index), E3_DEFAULT_COUNT))})
    for i, r in enumerate(runs, 1):
        r["order"] = i
    return runs


def window_count(seconds_at_default: float, default: int = E3_DEFAULT_COUNT, min_s: float = E3_MIN_WINDOW_S,
                 step: int = 10_000) -> int:
    """Smallest count (multiple of ``step``, >= default) whose estimated insert time is >= min_s."""
    if seconds_at_default <= 0:
        raise ValueError("insert time must be positive")
    if seconds_at_default >= min_s:
        return default
    need = default * min_s / seconds_at_default * 1.2     # 20 % margin against run-to-run variation
    return int(-(-need // step) * step)


# ------------------------------------------------------------------ plan checks
def pg_plan_nodes(plan_json) -> list[dict]:
    """Flatten an EXPLAIN (FORMAT JSON) result into its plan nodes."""
    root = plan_json[0]["Plan"] if isinstance(plan_json, list) else plan_json["Plan"]
    out, stack = [], [root]
    while stack:
        node = stack.pop()
        out.append(node)
        stack.extend(node.get("Plans", []))
    return out


def pg_plan_summary(plan_json) -> dict:
    nodes = pg_plan_nodes(plan_json)
    return {"node_types": sorted({n.get("Node Type") for n in nodes}),
            "indexes": sorted({n["Index Name"] for n in nodes if n.get("Index Name")})}


def mongo_plan_summary(explain: dict) -> dict:
    """Stages and index names of the winning plan (classic or SBE explain format)."""
    qp = explain.get("queryPlanner", {})
    win = qp.get("winningPlan", {})
    stages, indexes, stack = set(), set(), [win]
    while stack:
        node = stack.pop()
        if isinstance(node, dict):
            if "stage" in node:
                stages.add(node["stage"])
            if node.get("indexName"):
                indexes.add(node["indexName"])
            stack.extend(v for v in node.values() if isinstance(v, (dict, list)))
        elif isinstance(node, list):
            stack.extend(node)
    es = explain.get("executionStats", {})
    return {"stages": sorted(stages), "indexes": sorted(indexes),
            "totalKeysExamined": es.get("totalKeysExamined"), "totalDocsExamined": es.get("totalDocsExamined"),
            "nReturned": es.get("nReturned")}


def index_used(engine: str, strategy: str, summary: dict, table: str) -> bool:
    """Index-use assertion. Indexed strategies: the strategy's index appears in the plan.
    Baselines: no secondary index appears (PostgreSQL: none or the primary key; MongoDB: a full scan,
    COLLSCAN or a walk of _id_ examining every document, D-26)."""
    if strategy in BASELINES:
        if engine == "postgres":
            return not [i for i in summary["indexes"] if not i.endswith("_pkey")]
        if [i for i in summary["indexes"] if i != "_id_"]:
            return False
        if "COLLSCAN" in summary["stages"]:
            return True
        n = summary.get("collection_count")
        return n is not None and summary.get("totalDocsExamined") == n
    return index_name(strategy, table) in summary["indexes"]
