# M2 – Implementation Report and Test Report

Package: `bench/db` v0.1.3 on top of M1 generator v0.2.0 (unchanged). Design: `docs/M2_design.md`.

**Status:** implemented. Two kinds of test evidence exist and are kept separate:

* **Cloud workspace** (Claude's environment; no PostgreSQL, no MongoDB, no psycopg/pymongo): unit tests
  only, reported in "Test report" below.
* **Local validation on DBResearch**: PostgreSQL and MongoDB integration tests passed before D3 (see
  "Local validation addendum"). M2 v0.1.2 (D3) was then verified locally on PostgreSQL 19.0 ("D3 local
  validation addendum") and validated on both engines with the pilot dataset ("M2 v0.1.2 validation
  reports" addendum). At v0.1.3 both integration suites passed on PostgreSQL 19.0 and MongoDB 8.0.18
  ("M2 v0.1.3 integration validation" addendum).

## Files

New (nothing existing was modified):

```
bench/db/__init__.py  __main__.py  base.py  connections.py  queries.py  updates.py
bench/db/postgres.py  mongo.py  loader.py  equivalence.py  storage.py  cli.py
tests/m2_fakes.py               in-memory FakeStore (not a test module)
tests/test_db_adapters.py       connections, secrets, names/reset rules, Int64 mapping, adapters with mocks
tests/test_loader.py            batching, streaming, existing-data safety, reset, failures, size guard
tests/test_equivalence.py       canonical form, content/ID/metadata/index checks, report comparison
tests/test_queries.py           Q1-Q3 specs, ground truth, numeric Q3, SQL/filter builders
tests/test_db_updates.py        update builders vs M1 semantics, size invariance through the store
tests/test_storage.py           storage parsers (PostgreSQL and MongoDB fixtures)
tests/test_db_cli.py            CLI compare, missing credentials, argument validation
tests/test_db_integration.py    opt-in tests against the local containers (m2test_* objects only)
tests/test_db_integration_optin.py  proves the opt-in suite errors (never skips) once enabled
docs/experiments/D3/                D3 EXPLAIN experiment (scripts, PostgreSQL 16 outputs, README)
docs/M2_design.md  docs/M2_implementation.md
```

Not changed: M1 code and config, `.env`, `.env.example`, `docker/compose.yaml`, `README.md`,
`requirements.txt` (psycopg and pymongo are already pinned), `.gitignore`.

## Test report (cloud workspace, Python 3.13.18, no drivers, no databases)

`python3 -m unittest discover -s tests -v` ends with `Ran 154 tests … OK (skipped=4)`. Those 4 skip
entries are of two different kinds and must not be added together:

* **2 individual test skips** (counted inside the 154): pymongo is not installed in Claude's workspace.
* **2 class-level skips** (not counted inside the 154): `setUpClass` of the two integration classes
  skipped because `BENCH_DB_TESTS` is unset. Their 19 tests were never executed.

| Suite | Tests run | Passed | Skipped (pymongo missing) | Failed / errors |
|---|---|---|---|---|
| M1 generator (`test_generator`) | 39 | 38 | 1 | 0 |
| M2 unit tests (8 modules) | 115 | 114 | 1 | 0 |
| **Total (= "Ran 154")** | **154** | **152** | **2** | **0** |

| Not run | Skip entries | Tests not executed | Reason |
|---|---|---|---|
| M2 integration (`test_db_integration`) | 2 (class-level) | 19 (10 PostgreSQL, 9 MongoDB) | `BENCH_DB_TESTS` unset; no databases in Claude's workspace |

No database integration test can run in Claude's workspace. They run only on DBResearch with
`BENCH_DB_TESTS=postgres` or `mongo`; the local results are in the addendum below.

All skip entries and reasons:

| Skip entry | Kind | Reason | Expected locally |
|---|---|---|---|
| `test_generator.TestBsonSize.test_matches_pymongo_if_installed` | individual test | pymongo not installed | runs (pymongo in `.venv`) |
| `test_db_adapters.TestIdMapping.test_real_bson_int64` | individual test | pymongo/bson not installed | runs |
| `setUpClass (test_db_integration.PostgresIntegration)` | class (10 tests) | not enabled | runs with `BENCH_DB_TESTS=postgres` |
| `setUpClass (test_db_integration.MongoIntegration)` | class (9 tests) | not enabled | runs with `BENCH_DB_TESTS=mongo` |

Expected local result without `BENCH_DB_TESTS` (v0.1.2): `Ran 154 … OK (skipped=2)` (only the two class-level skips).
From v0.1.3 the suite also contains the E1 package's tests and `tests/test_db_v013.py`; the local figures are
recorded in the v0.1.3 entry of the change log.

### Integration skip/fail policy (v0.1.1)

| Situation | Result |
|---|---|
| `BENCH_DB_TESTS` unset, or names only the other engine | class **skipped** (only allowed skip) |
| Unknown value (e.g. `postgress`) | **error** in both classes |
| Enabled, driver not importable (e.g. `.venv` not active) | **error** |
| Enabled, missing credentials / `.env` | **error** |
| Enabled, connection refused or authentication failed | **error** |
| Enabled, load or any other setup step fails | **error**; `m2test_*` objects created so far are dropped first |
| Setup fails **and** dropping a created `m2test_*` object also fails | **one error** (`IntegrationCleanupError`) naming every object that could not be dropped and its drop error; the original setup exception is in the message and chained as the direct cause, so its traceback appears in the report too |
| Cleanup (`tearDownClass`) cannot drop a test object | **error** (`IntegrationCleanupError`) naming the object |

`tests/test_db_integration_optin.py` (13 tests) runs the integration classes in-process with the
database factory patched and asserts errors, not skips, for each case. Mutation checks: re-introducing
"convert setup exceptions to SkipTest" makes 7 of those tests fail; re-introducing "ignore cleanup
errors after a setup failure" makes `test_setup_failure_plus_cleanup_failure_reports_both` fail.

Coverage of the required areas:

| Area | Where |
|---|---|
| ID mapping, BSON Int64 | `test_db_adapters.TestIdMapping`, integration `test_bigint_ids`, `test_int64_ids`, `test_bson_logical_size_with_int64_id` |
| Batch boundaries, streaming | `test_loader.TestBatched`, `test_complete_load_all_batch_sizes`, `test_streaming_holds_at_most_one_batch` |
| Duplicate prevention, existing-data safety | `test_loader` (refuse existing data / metadata / failed loads, reset allowlist, duplicates), integration `test_refuses_reload_without_reset`, `test_research_target_untouched` |
| Query equivalence | `test_queries`, `test_equivalence.TestValidateAndCompare`, integration `test_full_validation_passes`, `test_containment_and_path_forms_agree` |
| Numeric Q3 | `test_queries.TestNumericQ3` (incl. a deliberately string-comparing store that must fail), integration `test_numeric_q3_boundaries` |
| Update-size invariance | `test_db_updates` (logical JSON and BSON), integration `test_updates_preserve_document_sizes` |
| Per-document size semantics | `test_db_adapters.TestDocumentSizeMetric` |
| Storage metric parsing | `test_storage`, integration `test_storage_report_16kb` |
| Error handling | `test_loader`, `test_db_adapters`, `test_db_cli`, `test_db_integration_optin` |

No test measures or asserts time.

## Commands

Global options (`--env-file`, `--config`, `--out`) go **before** the command. Reports are written to
`results/m2/` as JSON. Credentials are read from `.env`.

```bash
# PostgreSQL only running
python -m bench.db load     --db postgres --size-kb 1 --depth 3 --count 20000
python -m bench.db status   --db postgres
python -m bench.db validate --db postgres --size-kb 1 --depth 3 --count 20000
python -m bench.db storage  --db postgres --size-kb 1 --depth 3 --count 20000

# then MongoDB only running
python -m bench.db load     --db mongo --size-kb 1 --depth 3 --count 20000
python -m bench.db validate --db mongo --size-kb 1 --depth 3 --count 20000
python -m bench.db storage  --db mongo --size-kb 1 --depth 3 --count 20000

# no database needed
python -m bench.db compare --a results/m2/postgres_<dataset>_validation_<ts>.json \
                           --b results/m2/mongo_<dataset>_validation_<ts>.json

# deliberate reload of the same target only
python -m bench.db load --db postgres --size-kb 4 --depth 3 --count 20000 --reset
```

`validate` options: `--query-limit N` (first N parameters per query kind; useful for a first 16 KB run,
because unindexed queries scan and detoast every document), `--no-boundaries`, `--allow-updated`,
`--skip-queries`, `--batch-size`. Exit codes: 0 pass, 1 validation failure, 2 refused/configuration error.

## Unresolved methodological concerns

1. **Local verification of v0.1.2 is partial.** The PostgreSQL and MongoDB integration tests
   (driver calls, COPY, server-side cursors, `$bsonSize`, update pipelines, storage reports) passed on
   DBResearch for the pre-D3 code (see addendum). At v0.1.2 the PostgreSQL integration suite (10 tests)
   passed and both engines validated the pilot dataset. At v0.1.3 both integration suites passed
   (PostgreSQL 10/10, MongoDB 9/9) — see the v0.1.3 integration validation addendum (updated 2026-12-05).
2. **Per-document sizes under updates.** Per-document metrics are explicit about what they measure
   (`DocumentSizeMetric`): PostgreSQL `pg_column_size(doc)` is the stored JSONB value (level
   `stored_value`); MongoDB `$bsonSize` is logical uncompressed BSON (level `logical_bson`), not on-disk
   storage. For 1 KB documents (stored uncompressed inline) the integration test asserts the PostgreSQL
   stored-value size is unchanged after every supported update. For compressed 4 KB / 16 KB values,
   recompression can change the stored-value size by a few bytes even though logical JSON and BSON sizes
   are identical; this is not asserted. MongoDB exposes no per-document on-disk size at all; WiredTiger
   compression is visible only at collection level.
3. **Load method affects M3.** PostgreSQL loads with COPY and MongoDB with ordered `insert_many`. If M3
   measures load or insert performance, the method (COPY vs INSERT, batch size, write concern) is a
   methodological choice to fix in the M3 policy, not inherited silently from M2.
4. **Write concern / durability.** M2 loads use the MongoDB server default. For M3 the write concern is
   fixed by the M3 specification (§2.2) and decision Q6: `{w: 1, j: true}` on the collection handle, recorded
   in the load metadata; memory and cache settings stay at engine defaults and are recorded per run, not
   equalized (`docs/M3_spec_v1.3.md`). Review items B2, C2, C3, C4, C8 are addressed there (updated 2026-12-05).
5. **Metadata objects.** `benchmark_metadata` (table and collection) is created in the research
   databases on first load. It holds only load metadata; `dbStats` totals include it (noted in reports).
6. **Report retention (C7).** `results/m2/` is not covered by `.gitignore`; reports contain no secrets,
   but a retention/commit policy is still to be decided.
7. **Storage stats timing.** MongoDB sizes are read after `fsync`; PostgreSQL sizes are read without
   `VACUUM`/`CHECKPOINT` (file sizes are current, visibility maps are not). Record the procedure with
   every storage report and keep it identical across configurations.
8. **Data-to-cache ratio.** Storage reports provide table/collection-level physical sizes; the ratio needs the cache sizes from
   the resource policy (not set yet).

## Change log

### v0.1.3 (M3 E1 support; approval E.2, 2026-12-05)

The code changes arrived with the E1 package R2b (imported verbatim, commit "M3 E1: import implementation
package R2b verbatim"); this version records them and adds regression tests.

* `bench/db/base.py`: `E1_TEST_PREFIX = "e1test_"` — `e1test_*` targets are resettable;
  `PROTECTED_NAMES = frozenset({"m2test_d3_plan"})` — never resettable; new refusal message.
* `bench/db/mongo.py`: optional `MongoStore(..., write_concern=None)`; when given, applied to the document
  and metadata collections with `with_options` and exposed as `write_concern_document`. `None` keeps v0.1.2.
* `bench/db/loader.py`: if the store exposes a non-`None` `write_concern_document`, the metadata gains
  `write_concern` and `method` names the explicit concern. Otherwise the metadata is exactly v0.1.2's
  (16 keys, same `method` text).
* `bench/db/__init__.py`: `__version__ = "0.1.3"`. `bench/db/equivalence.py` now takes `M2_VERSION` from
  the package version instead of a separate literal, so reports cannot carry a stale version.
* Backward compatibility: reports keep the same structure; `compare_reports` does not depend on
  `m2_version`, so a v0.1.2 report and a v0.1.3 report of the same data compare as equivalent (tested).
  Existing reports in `results/m2/` and the `m2test_d3_plan` data are unchanged.
* `tests/test_db_v013.py` (new; existing test files unchanged):
  1. `m2test_d3_plan` is a valid name but never resettable; the error names it.
  2. `e1test_` prefix boundary (`e1test_x` yes; `e1test`, `e1testx`, `xe1test_a` no); `e1test_` alone passes
     the M2 rule but is rejected by E1's own target check.
  3. `drop_target` / `prepare(reset=True)` on `m2test_d3_plan` make **no driver call** (PostgreSQL and
     MongoDB mocks), and `load_dataset(..., reset=True)` refuses before any write.
  4. Without a write concern: `write_concern_document is None`, no `with_options`, metadata = the 16 v0.1.2
     keys with the v0.1.2 `method`; reports stamped 0.1.2 and 0.1.3 compare as equivalent.
  5. With `WriteConcern(w=1, j=True)` (real pymongo; skipped if not installed): applied to both
     collections and recorded as `{"w": 1, "j": true}`.
  6. The loader records `write_concern` only when present, and persists it.
  7. The existing M2 test suite runs unchanged.
  Mutation checks: removing the protected name fails tests 1 and 3; always adding write-concern metadata
  fails tests 4 and 6.

### v0.1.1 (review corrections)

1. **Opt-in integration tests fail loudly.** `tests/test_db_integration.py`: `integration_mode()` parses
   `BENCH_DB_TESTS` and rejects unknown values; `_require_driver()` turns a missing driver into an error
   after opt-in; `setUpClass` no longer converts exceptions into `SkipTest`, and drops any `m2test_*`
   object it already created before re-raising; `tearDownClass` reports objects it could not drop.
   New `tests/test_db_integration_optin.py` (11 tests) proves the behaviour.
2. **Per-document size API made unambiguous.** `physical_document_size()` was removed from the
   interface and both adapters. Replaced by `document_size_metric()` returning `DocumentSizeMetric`
   (`bench/db/base.py`), plus explicit engine methods `PostgresStore.jsonb_stored_size()` and
   `MongoStore.bson_logical_size()`. `is_on_disk_storage` is always `False`. Integration tests renamed:
   `test_updates_preserve_document_sizes`, `test_bson_logical_size_with_int64_id`. New
   `TestDocumentSizeMetric` unit tests (5).
3. Versions: `bench.db.__version__` and report field `m2_version` = 0.1.1.

Unchanged: schema, queries and their semantics, loader, equivalence logic, storage parsers, CLI,
M1 files, Docker Compose, `.env`, `.env.example`, requirements.

### v0.1.1 follow-up (test-only fix; package version unchanged)

* `tests/test_db_integration.py`: when `setUpClass` fails and `_cleanup()` also reports objects it
  could not drop, an `IntegrationCleanupError` is raised naming those objects and their drop errors,
  with the original setup exception chained (`raise … from setup_exc`). Previously the cleanup errors
  were discarded. `tearDownClass` raises the same error type. If cleanup succeeds, the original
  setup exception is re-raised unchanged, as before.
* `tests/test_db_integration_optin.py`: +2 tests: `test_setup_failure_plus_cleanup_failure_reports_both`
  (enabled class, load fails after an `m2test_*` object exists, dropping it fails; asserts a single
  ERROR, no skip, the object name, the drop error, the setup error and the chained-cause traceback) and
  `test_teardown_cleanup_failure_is_an_error`.
* Test report wording: individual (pymongo) skips and class-level (integration) skips are now listed
  separately. No application code changed in this follow-up, so the package version was not changed
  at that point (it became 0.1.2 with D3, below).

## Local validation addendum (DBResearch)

Results reported from runs on the local DBResearch WSL distribution, against the isolated Docker Engine
environment (PostgreSQL 19.0, MongoDB 8.0.18), with **M2 before D3** (v0.1.1-fix code, repository
HEAD `257669e`). They were not produced in Claude's workspace.

| Check | Result |
|---|---|
| `BENCH_DB_TESTS=postgres python -m unittest tests.test_db_integration -v` | PostgreSQL integration: **9 tests passed** |
| `BENCH_DB_TESTS=mongo python -m unittest tests.test_db_integration -v` | MongoDB integration: **9 tests passed** |
| `python -m unittest discover -s tests -v` (opt-in disabled) | `Ran 149` tests, `skipped=2`; the 2 skip entries are the two integration classes (opt-in disabled) |

**Not yet verified locally:** M2 v0.1.2 (D3). After applying it, re-run the unit suite (expected
`Ran 154 … OK (skipped=2)`), both integration suites (PostgreSQL now 10 tests, MongoDB 9), the D3
EXPLAIN experiment (`docs/experiments/D3/README.md`), and `validate` for the pilot dataset, and append
the results here.

> Superseded (2026-12-05): see "D3 local validation addendum" and "M2 v0.1.2 validation reports" below.
> Still open at v0.1.2: the MongoDB integration suite.

### v0.1.2 (M3 decision D3: binary text comparison, literal JSON paths)

* `bench/db/queries.py`:
  * PostgreSQL Q1/Q2 path form: `(doc #>> '{…}'::text[]) COLLATE "C" = %s`
    (was `doc #>> %s::text[] = %s`). Equality results are unchanged; the comparison is binary.
  * The JSON path is now an embedded, validated `text[]` literal in Q1, Q2 **and Q3**; only values are
    parameters (Q1/Q2: category/region; Q3: the integer bounds). Q3 keeps its numeric semantics
    (`(doc #> '{…,score}'::text[])::numeric >= %s AND … < %s`); only the path changed from a parameter to
    a literal, for the same index-matching reason as Q1/Q2.
  * New helpers: `pg_path_literal`, `pg_text_expr`, `pg_score_expr`, `pg_btree_index_expressions`,
    `pg_btree_index_ddl` (M3 strategies P3, P4, P5; not executed by M2).
  * Containment form (`doc @> %s::jsonb`) unchanged.
* Evidence (`docs/experiments/D3/`, PostgreSQL 16.15 in Claude's sandbox, TEMP tables, 20,000 rows):
  parameterized path → expression index used with custom plans, **Seq Scan with generic plans**;
  literal path → index used with custom, generic and auto plans; builder-generated SQL and DDL:
  24/24 plans used the expected index (depths 1, 3, 5; P3/P4/P5; custom and generic); the new SQL returned
  the generator's expected IDs for all 504 queries per depth. Not yet repeated on PostgreSQL 19 at the time
  of this change; the EXPLAIN part was later repeated on PostgreSQL 19.0 ("D3 local validation addendum").
* `tests/test_queries.py`: exact SQL for Q1/Q2/Q3; query expressions equal index expressions (depths
  1, 3, 5); index DDL; path-literal validation; values never enter the SQL text;
  `COLLATE "C"` only on text path comparisons.
* `tests/test_db_integration.py`: new opt-in PostgreSQL test
  `test_expression_indexes_used_under_custom_and_generic_plans` (EXPLAIN FORMAT JSON through psycopg;
  one strategy at a time; asserts the expected index and no Seq Scan). PostgreSQL integration now has 10 tests.
* Versions: `bench.db.__version__` and report `m2_version` = 0.1.2. Validation reports made with
  0.1.1 must be regenerated: run the PostgreSQL integration tests and `validate` again.
* MongoDB: unchanged (default simple collation). The M3 runner verifies the collection and indexes
  have no non-simple collation.

### D3 local validation addendum — PostgreSQL 19 (2026-12-05)

This addendum supersedes the earlier statement that D3 had not yet been
verified locally. Results below were produced on the isolated DBResearch
environment using PostgreSQL 19.0 (Debian 19.0-2.pgdg12+1), not Claude's
workspace.

| Check | Result |
|---|---|
| `python -m unittest discover -s tests -v` | **152 tests passed (154 run)**, 2 skipped (the two opt-in integration classes); 34.271 seconds |
| `BENCH_DB_TESTS=postgres python -m unittest tests.test_db_integration -v` | **10 PostgreSQL integration tests passed**, MongoDB class skipped; 3.973 seconds |
| Builder EXPLAIN, depths 1, 3, 5; P3/P4/P5; custom and generic plans | **24/24 plans used the expected index**, with no Seq Scan |
| Parameterized JSON paths under forced generic plans | Seq Scan for Q1, Q2 and Q3 |
| Literal JSON paths under forced generic plans | Expected indexes used |
| Literal path without `COLLATE "C"` against C-collated index | Seq Scan under both custom and generic plans |

The builder experiment used 20,000 generated documents per depth and the
project query/index builders. Raw output:
- `docs/experiments/D3/d3_builder_explain_pg19_output.txt`
- `docs/experiments/D3/param_vs_literal_explain_pg19_output.txt`

The hand-written parameter-versus-literal experiment also confirmed that
the database default collation is `en_US.utf8`. The results support keeping
validated literal JSON paths and explicit `COLLATE "C"` in text path
comparisons. Query values remain bound parameters.

These are query-plan correctness and index-eligibility results, not latency
or throughput measurements. They do not establish that an index is faster.

**Still pending on v0.1.2:** MongoDB integration tests, pilot dataset
re-validation, and any M3 performance measurements.

> Update (2026-12-05): the pilot dataset was re-validated at v0.1.2 on both engines — see the next
> addendum. Still pending on v0.1.2: the MongoDB integration suite, and any M3 performance measurement.

### M2 v0.1.2 validation reports (DBResearch, 2026-12-05)

Reports written by `python -m bench.db` v0.1.2 (`m2_version` = `0.1.2`) for dataset
`s4kb_d3_n20000_seed42` (4 KiB, depth 3, 20,000 documents, seed 42, generator 0.2.0), loaded into the
test target **`m2test_d3_plan`** (not `benchmark_documents`). The JSON files are kept locally in
`results/m2/`; they are not committed (retention is a separate review item).

| Report | Engine / server | Result |
|---|---|---|
| `postgres_s4kb_d3_n20000_seed42_queries_20261205-175902.json` | PostgreSQL 19.0 | 304 query specs, 504 executions (path and containment forms), 504 matched, 0 mismatches |
| `mongo_s4kb_d3_n20000_seed42_validation_20261205-194837.json` | MongoDB 8.0.18 | passed: metadata, ids (20,000 BSON int64, 0–19999), content (20,000 compared), index inventory `_id_` only, queries 304/304 |
| `postgres_s4kb_d3_n20000_seed42_validation_20261205-194951.json` | PostgreSQL 19.0 | passed: metadata, ids (0–19999, distinct), content (20,000 compared), primary key only, queries 504/504 |
| `compare_s4kb_d3_n20000_seed42_comparison_20261205-195012.json` | both | `equivalent: true`; counts 20,000 / 20,000; full checksum `f26566eb1d19c5ffb3197566fb504ec9ff9836458cfabf87040d5317d0ddeacb`; query-suite digest `68b38fbc515fdee628c868da4df20aac583f99509eebc07cf867a4d36c28f2bc` |

Load metadata: PostgreSQL COPY per batch of 1,000, 2026-12-05 17:56:29–17:56:31 (+0200); MongoDB ordered
`insert_many` per batch of 1,000 with the server-default write concern, 19:48:04–19:48:06 (+0200).

Read-only inspection of the live databases on 2026-12-05 (no writes): both engines hold `m2test_d3_plan`
with 20,000 documents (ids 0–19999; MongoDB `_id` all int64, simple collation), primary-key / `_id_`
indexes only, and one `benchmark_metadata` row/document keyed `m2test_d3_plan` with status `complete`.
`benchmark_documents` does not exist in either engine: tables and collections are created only by
`load`, and every load so far used `--target m2test_d3_plan`.

`m2test_d3_plan` is retained permanently as M2 validation evidence and must not be reset, reloaded or
dropped. Loading `benchmark_documents` is deferred (decision E.8, 2026-12-05).

These are logical-equivalence checks, not performance measurements.

### M2 v0.1.3 integration validation (DBResearch, 2026-12-05)

Code: commit `904f890` (`bench/db` v0.1.3) on branch `m3-e1-workload`. Approval E.6 (restricted), granted
by Abdelhalim Msbah for the M2 integration suites only. Evidence (copied from the session's temporary
directory, verified byte-identical, read-only, with checksums):
`results/m2/integration_v0.1.3_20261205/` — `m2_integration_postgres.txt`, `m2_integration_mongo.txt`,
`snapshot_before.json`, `snapshot_after.json`, `SHA256SUMS`.

**Results.** The suites ran sequentially, PostgreSQL first and MongoDB only after PostgreSQL passed. No
failures or errors. In each run the other engine's class was skipped as designed (opt-in not set for it).

| Suite | Engine | Command | Result |
|---|---|---|---|
| `tests.test_db_integration` | PostgreSQL 19.0 (Debian 19.0-2.pgdg12+1) | `BENCH_DB_TESTS=postgres` | **Ran 10, OK** (skipped=1: `MongoIntegration`), 3.780 s |
| `tests.test_db_integration` | MongoDB 8.0.18 | `BENCH_DB_TESTS=mongo` | **Ran 9, OK** (skipped=1: `PostgresIntegration`), 2.184 s |

The test file was run unchanged through a small runner that only logged each target name passed to the
test's `_new()`; the names below come from that log.

**Temporary targets** (all created, used and dropped by the suites; none remained):

| Engine | Target | Operations |
|---|---|---|
| PostgreSQL | `m2test_f28237b8` | load (1 KiB, depth 3, 1,000 docs); validation, queries, id checks |
| PostgreSQL | `m2test_f28237b8_r` | load, then reset and reload |
| PostgreSQL | `m2test_f28237b8_u` | load; server-side updates; size checks |
| PostgreSQL | `m2test_f28237b8_s` | load (16 KiB, depth 5, 1,000 docs); storage report |
| PostgreSQL | `m2test_f28237b8_x` | load (1 KiB, depth 3, 20,000 docs); B-tree expression indexes P3/P4/P5 created one at a time, `ANALYZE`, `EXPLAIN (FORMAT JSON)` under custom and generic plans, index dropped |
| MongoDB | `m2test_89cfd21d` | load (1 KiB, depth 3, 1,000 docs); validation, queries, int64 id checks |
| MongoDB | `m2test_89cfd21d_r` | load, then reset and reload |
| MongoDB | `m2test_89cfd21d_u` | load; pipeline updates; size checks |
| MongoDB | `m2test_89cfd21d_s` | load (16 KiB, depth 5, 1,000 docs); storage report including `fsync` (no lock) |

Read-only: the existence and load metadata of `benchmark_documents` (`test_research_target_untouched`).

**`benchmark_metadata` activity** (rows keyed only by the temporary targets; no other row written):

| Engine | Observed (after − before) | Explanation |
|---|---|---|
| PostgreSQL | `n_tup_ins` 17 → 23 (+6), `n_tup_upd` 17 → 23 (+6), `n_tup_hot_upd` 17 → 23 (+6), `n_tup_del` 16 → 22 (+6), `n_dead_tup` 17 → 23 (+6) | 6 loads (base, `_r` twice, `_u`, `_s`, `_x`): each inserts its row (`loading`) and updates it (`complete`); 6 deletes = the `_r` reset + 5 cleanups. Each update and delete leaves a dead row version, hence `n_dead_tup` +6. Expected effects of the test operations; autovacuum reclaims them. No `VACUUM` was run. |
| MongoDB | write operations on the collection 17 → 32 (+15) | 5 loads (base, `_r` twice, `_u`, `_s`) × 2 upserts (`loading`, `complete`) = 10, + 5 deletes (`_r` reset + 4 cleanups) |

The counters are cumulative since the last statistics reset (PostgreSQL) / server start (MongoDB); the
"before" values include earlier M2 sessions.

**Before/after verification** (read-only snapshots: PostgreSQL session with
`default_transaction_read_only = on`; MongoDB read commands only; `docker ps`). The only differences
between the two snapshots are the six `benchmark_metadata` activity counters above.

| Check | Before = after |
|---|---|
| `m2test_d3_plan`, PostgreSQL | 20,000 rows, ids 0–19999 distinct; ordered content MD5 `a4bd01785d84a66a461c5715ea096845`; sizes heap 1,212,416 / table 63,635,456 / indexes 466,944 / total 64,102,400 bytes; primary key only; `n_tup_upd` 0, `n_tup_del` 0 |
| `m2test_d3_plan`, MongoDB | 20,000 documents, all `_id` int64, 0–19999; `dbHash` `c7faba5e56922c4f1e3a4a06702acaf6`; `_id_` only; simple collation; collection write operations 20 (unchanged) |
| `m2test_d3_plan` metadata | PostgreSQL row MD5 `054b58deab2bb8781ded9e7f2a187b6c`, `updated_at` 2026-12-05 15:56:31.768511+00; MongoDB document SHA-256 `9d1d921b…efd3`; `benchmark_metadata` `dbHash` `0cb18fbc33d1627117e8195f6d52d10f` |
| `benchmark_documents` | absent in both engines |
| Tables / collections | only `benchmark_metadata` and `m2test_d3_plan` in each engine; no `m2test_*` (other than the protected one) or `e1test_*` object remains |
| Containers | `dbresearch-postgres` (`e34e7e63d544`) and `dbresearch-mongo` (`77b16ced3216`) running throughout; not started, stopped, restarted or switched |

**Not executed:** E1 integration tests, workload A/B/C validation runs, Q9 diagnostics, calibration,
benchmarks, container switching, and any write to `m2test_d3_plan`. These are correctness checks, not
performance measurements.
