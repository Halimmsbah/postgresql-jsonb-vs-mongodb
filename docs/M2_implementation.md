# M2 – Implementation Report and Test Report

Package: `bench/db` v0.1.1 on top of M1 generator v0.2.0 (unchanged). Design: `docs/M2_design.md`.

**Status: implemented and unit-tested in Claude's cloud workspace only.** That workspace has no
PostgreSQL, no MongoDB and no psycopg/pymongo, so the database code paths have **not** been executed
against real servers yet. The integration tests (`tests/test_db_integration.py`) are the first real
check and must be run on DBResearch. No local validation is claimed here.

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
docs/M2_design.md  docs/M2_implementation.md
```

Not changed: M1 code and config, `.env`, `.env.example`, `docker/compose.yaml`, `README.md`,
`requirements.txt` (psycopg and pymongo are already pinned), `.gitignore`.

## Test report (cloud workspace, Python 3.13.18, no drivers, no databases)

`python3 -m unittest discover -s tests -v` ends with `Ran 149 tests … OK (skipped=4)`. Those 4 skip
entries are of two different kinds and must not be added together:

* **2 individual test skips** (counted inside the 149): pymongo is not installed in Claude's workspace.
* **2 class-level skips** (not counted inside the 149): `setUpClass` of the two integration classes
  skipped because `BENCH_DB_TESTS` is unset. Their 18 tests were never executed.

| Suite | Tests run | Passed | Skipped (pymongo missing) | Failed / errors |
|---|---|---|---|---|
| M1 generator (`test_generator`) | 39 | 38 | 1 | 0 |
| M2 unit tests (8 modules) | 110 | 109 | 1 | 0 |
| **Total (= "Ran 149")** | **149** | **147** | **2** | **0** |

| Not run | Skip entries | Tests not executed | Reason |
|---|---|---|---|
| M2 integration (`test_db_integration`) | 2 (class-level) | 18 (9 PostgreSQL, 9 MongoDB) | `BENCH_DB_TESTS` unset; no databases in Claude's workspace |

**No real database integration test has been run.** They run only on DBResearch with
`BENCH_DB_TESTS=postgres` or `mongo`.

All skip entries and reasons:

| Skip entry | Kind | Reason | Expected locally |
|---|---|---|---|
| `test_generator.TestBsonSize.test_matches_pymongo_if_installed` | individual test | pymongo not installed | runs (pymongo in `.venv`) |
| `test_db_adapters.TestIdMapping.test_real_bson_int64` | individual test | pymongo/bson not installed | runs |
| `setUpClass (test_db_integration.PostgresIntegration)` | class (9 tests) | not enabled | runs with `BENCH_DB_TESTS=postgres` |
| `setUpClass (test_db_integration.MongoIntegration)` | class (9 tests) | not enabled | runs with `BENCH_DB_TESTS=mongo` |

Expected local result without `BENCH_DB_TESTS`: `Ran 149 … OK (skipped=2)` (only the two class-level skips).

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

1. **Not yet executed against real databases.** Driver calls (psycopg COPY, named cursors,
   `pg_column_toast_chunk_id`, `$collStats`, `$bsonSize`, update pipelines) follow the documented APIs
   but are unverified until the integration tests run on DBResearch.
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
4. **Write concern / durability.** M2 uses the MongoDB server default; the planned `{w: 1, j: true}` and
   all memory/cache limits (review items B2, C2, C3, C4, C8) are still open and must be settled before M3.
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
  separately. No application code changed, so `bench.db.__version__` stays 0.1.1.
