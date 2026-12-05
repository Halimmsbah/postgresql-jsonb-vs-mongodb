# D3 experiment — JSON path literal vs parameter and expression-index matching

**Question.** Can the PostgreSQL Q1/Q2/Q3 path queries use the M3 B-tree expression indexes
(P3 `category`, P4 `category, region`, P5 `score`) under both custom and generic prepared plans?

**Why it matters.** PostgreSQL uses an expression index only when the query expression is equal to the
index expression. An index built on `(doc #>> '{l2,l3,category}'::text[]) COLLATE "C"` contains a
constant path. A query `(doc #>> $1::text[]) COLLATE "C" = $2` contains a parameter instead. In a custom
plan the parameter value is folded into a constant before planning, so the expressions can match. In a
generic plan it stays a parameter, so they cannot. psycopg prepares a statement after 5 executions
(`prepare_threshold=5`), and PostgreSQL may then switch to a generic plan (`plan_cache_mode=auto`).

## Evidence so far (PostgreSQL 16.15, Claude's sandbox — not the project's PostgreSQL 19)

| File | What it shows |
|---|---|
| `param_vs_literal_explain.sql` → `param_vs_literal_explain_pg16_output.txt` | Hand-written statements, 20,000 synthetic rows, TEMP table, `plan_cache_mode` forced custom / forced generic / auto after 6 executions. |
| `d3_builder_explain.py` → `d3_builder_explain_pg16_output.txt` | SQL and index DDL produced by `bench.db.queries` (the code M2/M3 run), 20,000 generator documents (1 KiB), depths 1, 3, 5, one strategy at a time. |
| `check_builder_explain_output.py` | Parses the builder output; exit 0 only if every plan uses its expected index and has no Seq Scan. |

Results on PostgreSQL 16.15:

| Query form | force_custom_plan | force_generic_plan | auto (after 6 executions) |
|---|---|---|---|
| Path as parameter (`doc #>> $1::text[]`), Q1/Q2/Q3 — previous D3 patch | index used | **Seq Scan** (Filter on `$1`) | index used (custom plan kept) |
| Path as literal (`doc #>> '{l2,l3,category}'::text[]`), Q1/Q2/Q3 — current builder | index used | index used | index used |
| Literal path **without** `COLLATE "C"` vs. the C-collated index | **Seq Scan** | **Seq Scan** | – |

Builder check (`check_builder_explain_output.py`): **24/24** plans used the expected index
(depths 1, 3, 5 × {P3: Q1, P4: Q1, P4: Q2, P5: Q3} × {custom, generic}).

Result equivalence of the new SQL on the same server: for depths 1, 3 and 5 (20,000 documents each), all
504 queries per depth (Q1/Q2 in path and containment form, Q3 including the 4 digit-boundary ranges)
returned exactly the generator's expected ID lists.

Note: EXPLAIN prints the planner's internal form of `x COLLATE "C"` as `(x)::text`; the match shown
in the plans is with the C-collated index.

**Conclusion (PostgreSQL 16):** a parameterized path is not reliable — it depends on the plan-cache
mode. The builder therefore embeds the path as a validated literal and keeps only the values as
parameters. **This must be repeated on the project's PostgreSQL 19** before it is cited as evidence for
the study.

## Reproduce on DBResearch (PostgreSQL 19)

Only TEMP tables are created; nothing persistent is changed.

```bash
cd ~/db-benchmark && source .venv/bin/activate
set -a; source .env; set +a
DC="docker compose --env-file .env -f docker/compose.yaml"

# 1. parameter vs literal (hand-written statements)
$DC exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1 \
   < docs/experiments/D3/param_vs_literal_explain.sql > docs/experiments/D3/param_vs_literal_explain_pg19_output.txt

# 2. builder SQL, all depths, one strategy at a time
for d in 1 3 5; do
  python docs/experiments/D3/d3_builder_explain.py --depth $d --count 20000 \
    | $DC exec -T postgres psql -U "$POSTGRES_USER" -d "$POSTGRES_DB" -v ON_ERROR_STOP=1
done > docs/experiments/D3/d3_builder_explain_pg19_output.txt
python docs/experiments/D3/check_builder_explain_output.py docs/experiments/D3/d3_builder_explain_pg19_output.txt

# 3. the same check through psycopg (opt-in integration test)
BENCH_DB_TESTS=postgres python -m unittest \
   tests.test_db_integration.PostgresIntegration.test_expression_indexes_used_under_custom_and_generic_plans -v
```

## Local results — PostgreSQL 19.0 (DBResearch, 2026-12-05)

The experiment was repeated on the project's local PostgreSQL 19.0 instance.
These results supersede the earlier statement that the experiment still
needed to be repeated on PostgreSQL 19.

| File | What it shows |
|---|---|
| `param_vs_literal_explain_pg19_output.txt` | Hand-written parameterized and literal path statements, tested with forced custom, forced generic, and auto plan modes. |
| `d3_builder_explain_pg19_output.txt` | Builder-generated SQL and index DDL for depths 1, 3, 5, using 20,000 documents per depth. |

### PostgreSQL 19 findings

| Query form | force_custom_plan | force_generic_plan | auto (after 6 executions) |
|---|---|---|---|
| Parameterized JSON path, Q1/Q2/Q3 | Expected indexes used | **Seq Scan** | Custom plan retained; indexes used |
| Literal JSON path, Q1/Q2/Q3 | Expected indexes used | Expected indexes used | Indexes used |
| Literal text path without `COLLATE "C"` against the C-collated index | **Seq Scan** | **Seq Scan** | Not applicable |

The builder output checker reported **24/24 plans using their expected
indexes**, with no Seq Scan: depths 1, 3, 5 × P3/Q1, P4/Q1, P4/Q2,
P5/Q3 × forced custom and forced generic plans.

The parameter-versus-literal output also recorded the database default
collation as `en_US.utf8`.

### Interpretation and limits

The PostgreSQL 19 results confirm that parameterized JSON paths are not
reliably matched to these expression indexes under forced generic plans.
The validated literal paths generated by the current query builder match
the expected indexes under both forced custom and forced generic plans.
Text path expressions must retain `COLLATE "C"` to match the corresponding
C-collated expression indexes.

In the auto-plan test, the parameterized statement retained a custom plan
after six executions. This observation is specific to this experiment;
it does not establish when PostgreSQL will choose a generic plan in other
workloads.

These are query-plan and index-eligibility findings, not latency,
throughput, or storage-performance measurements. The PostgreSQL 19 builder
EXPLAIN experiment does not by itself repeat the PostgreSQL 16
504-query-per-depth result-equivalence test.

The local PostgreSQL 19 integration test
`test_expression_indexes_used_under_custom_and_generic_plans` also passed
as part of the 10-test PostgreSQL integration suite.
