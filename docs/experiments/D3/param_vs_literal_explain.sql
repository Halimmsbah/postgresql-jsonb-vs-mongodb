-- D3 experiment: can a parameterized JSON path match a fixed-path expression index?
-- Safe to run on the research database: uses a TEMP table only (dropped at session end).
-- Run:  psql ... -v ON_ERROR_STOP=1 -f D3_expression_index_explain.sql
\pset pager off
SELECT version();
SET max_parallel_workers_per_gather = 0;

CREATE TEMP TABLE d3_explain (id BIGINT PRIMARY KEY, doc JSONB NOT NULL);
INSERT INTO d3_explain
SELECT i, jsonb_build_object('name', 'x', 'l2', jsonb_build_object('name', 'y', 'l3', jsonb_build_object(
         'category', 'c' || lpad((i % 1000)::text, 4, '0'),
         'region',   'r' || lpad(((i / 1000 + i % 1000) % 20)::text, 2, '0'),
         'score',    (i * 50) % 1000000,
         'text',     repeat('lorem ipsum ', 70))))
FROM generate_series(0, 19999) AS i;

-- Index definitions exactly as planned for M3 (P3, P4, P5), fixed literal paths.
CREATE INDEX d3_p3 ON d3_explain (((doc #>> '{l2,l3,category}'::text[]) COLLATE "C"));
CREATE INDEX d3_p4 ON d3_explain (((doc #>> '{l2,l3,category}'::text[]) COLLATE "C"),
                                  ((doc #>> '{l2,l3,region}'::text[]) COLLATE "C"));
CREATE INDEX d3_p5 ON d3_explain ((((doc #> '{l2,l3,score}'::text[]))::numeric));
ANALYZE d3_explain;

-- A: CURRENT builder form (path is a parameter)
PREPARE q1_param(text[], text) AS
  SELECT id, doc FROM d3_explain WHERE (doc #>> $1::text[]) COLLATE "C" = $2 ORDER BY id;
PREPARE q2_param(text[], text, text[], text) AS
  SELECT id, doc FROM d3_explain WHERE (doc #>> $1::text[]) COLLATE "C" = $2
                                   AND (doc #>> $3::text[]) COLLATE "C" = $4 ORDER BY id;
PREPARE q3_param(text[], int, text[], int) AS
  SELECT id, doc FROM d3_explain WHERE (doc #> $1::text[])::numeric >= $2
                                   AND (doc #> $3::text[])::numeric < $4 ORDER BY id;
-- B: PROPOSED builder form (validated path embedded as a literal; values stay parameters)
PREPARE q1_lit(text) AS
  SELECT id, doc FROM d3_explain WHERE (doc #>> '{l2,l3,category}'::text[]) COLLATE "C" = $1 ORDER BY id;
PREPARE q2_lit(text, text) AS
  SELECT id, doc FROM d3_explain WHERE (doc #>> '{l2,l3,category}'::text[]) COLLATE "C" = $1
                                   AND (doc #>> '{l2,l3,region}'::text[]) COLLATE "C" = $2 ORDER BY id;
PREPARE q3_lit(int, int) AS
  SELECT id, doc FROM d3_explain WHERE (doc #> '{l2,l3,score}'::text[])::numeric >= $1
                                   AND (doc #> '{l2,l3,score}'::text[])::numeric < $2 ORDER BY id;

\echo '===== plan_cache_mode = force_custom_plan ====='
SET plan_cache_mode = force_custom_plan;
EXPLAIN (COSTS OFF) EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXPLAIN (COSTS OFF) EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXPLAIN (COSTS OFF) EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXPLAIN (COSTS OFF) EXECUTE q1_lit('c0001');
EXPLAIN (COSTS OFF) EXECUTE q2_lit('c0001', 'r01');
EXPLAIN (COSTS OFF) EXECUTE q3_lit(50000, 51000);

\echo '===== plan_cache_mode = force_generic_plan ====='
SET plan_cache_mode = force_generic_plan;
EXPLAIN (COSTS OFF) EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXPLAIN (COSTS OFF) EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXPLAIN (COSTS OFF) EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXPLAIN (COSTS OFF) EXECUTE q1_lit('c0001');
EXPLAIN (COSTS OFF) EXECUTE q2_lit('c0001', 'r01');
EXPLAIN (COSTS OFF) EXECUTE q3_lit(50000, 51000);

\echo '===== plan_cache_mode = auto (default): 6 executions each, then EXPLAIN (what psycopg sees after prepare_threshold) ====='
SET plan_cache_mode = auto;
\o /dev/null
EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXECUTE q1_lit('c0001');
EXECUTE q1_lit('c0001');
EXECUTE q1_lit('c0001');
EXECUTE q1_lit('c0001');
EXECUTE q1_lit('c0001');
EXECUTE q1_lit('c0001');
EXECUTE q2_lit('c0001', 'r01');
EXECUTE q2_lit('c0001', 'r01');
EXECUTE q2_lit('c0001', 'r01');
EXECUTE q2_lit('c0001', 'r01');
EXECUTE q2_lit('c0001', 'r01');
EXECUTE q2_lit('c0001', 'r01');
EXECUTE q3_lit(50000, 51000);
EXECUTE q3_lit(50000, 51000);
EXECUTE q3_lit(50000, 51000);
EXECUTE q3_lit(50000, 51000);
EXECUTE q3_lit(50000, 51000);
EXECUTE q3_lit(50000, 51000);
\o
EXPLAIN (COSTS OFF) EXECUTE q1_param('{l2,l3,category}', 'c0001');
EXPLAIN (COSTS OFF) EXECUTE q2_param('{l2,l3,category}', 'c0001', '{l2,l3,region}', 'r01');
EXPLAIN (COSTS OFF) EXECUTE q3_param('{l2,l3,score}', 50000, '{l2,l3,score}', 51000);
EXPLAIN (COSTS OFF) EXECUTE q1_lit('c0001');
EXPLAIN (COSTS OFF) EXECUTE q2_lit('c0001', 'r01');
EXPLAIN (COSTS OFF) EXECUTE q3_lit(50000, 51000);

\echo '===== Only P3 present (P4 dropped): literal-path Q1, generic plan ====='
DROP INDEX d3_p4;
SET plan_cache_mode = force_generic_plan;
EXPLAIN (COSTS OFF) EXECUTE q1_lit('c0001');
\echo '===== Literal path WITHOUT COLLATE "C" (default collation) against the C-collated index, generic and custom ====='
PREPARE q1_nocollate(text) AS
  SELECT id, doc FROM d3_explain WHERE (doc #>> '{l2,l3,category}'::text[]) = $1 ORDER BY id;
EXPLAIN (COSTS OFF) EXECUTE q1_nocollate('c0001');
SET plan_cache_mode = force_custom_plan;
EXPLAIN (COSTS OFF) EXECUTE q1_nocollate('c0001');
SELECT datcollate AS database_default_collation FROM pg_database WHERE datname = current_database();

DEALLOCATE ALL;
DROP TABLE d3_explain;
