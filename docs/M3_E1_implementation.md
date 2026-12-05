# M3 — Experiment E1: implementation report

Package `bench/e1` v0.1.0. The design and the Q9 analysis are in `docs/M3_E1_design.md`.

**Status: implemented and unit-tested only.**

| Item | Status |
|---|---|
| Integration with PostgreSQL 19 / MongoDB 8.0 | Not run yet |
| Docker checks on DBResearch | Not run yet |
| Calibration | Not run, not approved |
| Measured runs | None |

## Files

### New: `bench/e1/`

| File | Purpose |
|---|---|
| `schedule.py` | Engine-independent BLAKE2b-seeded operation schedules: exact per-block ratios, update-type cycle, separate warm-up/measure streams, warm-up formula |
| `planning.py` | Calibration formula; calibration file with approval and tamper check; repetition order; seeded cell plan (27 cells / 162 runs) |
| `targets.py` | `e1test_` naming; refuses M2/protected objects |
| `sessions.py` | Timed-path sessions; both engines return the document body only (MongoDB projects out `_id`). PostgreSQL: autocommit, durability checks, no parallel workers, psycopg prepare settings recorded. MongoDB: explicit `{w:1, j:true}`, simple-collation check, acknowledged writes. Both: stabilization (`VACUUM (ANALYZE)` + `CHECKPOINT` / `fsync`) and physical diagnostics |
| `runner.py` | Timed loop (`perf_counter_ns`, preallocated arrays, every 100th read kept, match counts) |
| `verify.py` | Post-run checks; replay of schedules on the generator; minimal restore plan |
| `stats.py` | Latency summaries (numpy linear; P95 needs ≥ 200 ops, P99 ≥ 1000) and throughput |
| `results.py` | Immutable raw folders (`.partial` → rename, read-only files, deterministic gzip, `SHA256SUMS`) |
| `environment.py` | Docker identity checks; compose `start`/`stop` allowlist; Docker Desktop check via `tasklist.exe` or attestation; readiness; memory; environment record |
| `monitor.py` | 1 Hz resource sampler in a spawned process; validity rules |
| `orchestrate.py` | 10-step run protocol, warm-up modes `restore`/`reload`, both-engine cells |
| `cli.py`, `__main__.py` | `python -m bench.e1 …` |

### New: tests and other files

* **Tests:**
  * `tests/test_e1_schedule.py` (12)
  * `test_e1_physical.py` (6, Q9 diagnostics and summary)
  * `test_e1_planning.py` (9)
  * `test_e1_runner.py` (6)
  * `test_e1_sessions.py` (12)
  * `test_e1_environment.py` (15)
  * `test_e1_verify_script.py` (7, verification-script control flow)
  * `test_e1_verify_results.py` (17)
  * `test_e1_integration.py`: 5 per engine, opt-in through `BENCH_E1_TESTS`
* **Docs:**
  * `docs/M3_E1_design.md`
  * this file
  * `docs/experiments/E1_Q9/`: physical-effects script, PG 16.15 output and a provenance README
* **Verification script:** `scripts/e1_local_verify.sh`, the local verification run. It is
  **not read-only**: it changes container states and writes test data (see below).

### Changed (narrow, opt-in; M2 behaviour unchanged unless stated)

| File | Change |
|---|---|
| `bench/db/base.py` | `e1test_*` added to the reset allowlist. **`m2test_d3_plan` is now explicitly never resettable**, even though its prefix is allowed; this is the only behaviour change for M2 names. |
| `bench/db/mongo.py` | `MongoStore(..., write_concern=None)`. When given, it applies to the document and metadata collections, and the effective concern is exposed. The default (`None`) is the M2 behaviour. |
| `bench/db/loader.py` | Records `write_concern` and an amended `method` in load metadata **only** when the store has an explicit write concern. M2 loads write the same metadata as before. |
| `.gitignore` | Adds `results/e1/`, which covers raw, calibration, validation, plans and verification reports. |

## Revision 2 (after review, 2026-12-05)

1. **MongoDB read payload.** The MongoDB timed read now uses the projection `{_id: 0}`
   (`MONGO_READ_PROJECTION`) and still filters on `{_id: Int64(id)}`. Both engines now return
   only the generated document body. Sampled-read verification rejects any payload containing
   `_id` and checks the content against the generator for the requested id. Design §5 has a
   table of exactly what each engine returns.
2. **Q9 recording.** No protocol change: `restore` stays primary and `reload` stays available.
   * Physical diagnostics are now taken at four untimed points (after load, after warm-up,
     before measurement, after measurement).
   * Added for PostgreSQL: TOAST size, the last autovacuum/autoanalyze time, any (auto)vacuum in
     progress, and the effective autovacuum settings.
   * Added for MongoDB: a timestamp, and all history-store statistics are kept.
   * Each run gets a `physical_summary`, including an autovacuum-overlap flag for PostgreSQL.
   * Design §8 now separates the PostgreSQL 16 workspace diagnostic from the (not yet run)
     PostgreSQL 19 measurements, and lists the limitations of the 36-run control.
3. **Monitor.** A resource-monitor child that dies at start now aborts the run. A non-zero exit
   code at the end rejects the run, and the exit code is recorded. Before this change, a crashed
   monitor showed up only indirectly, as "no samples".

## Revision 2b (after second review, 2026-12-05)

* **Test report.** Corrected and made explicit (below). The pass count comes from unittest's own
  `addSuccess` count.
* **Verification script.**
  * Classified as **not read-only**, with every database write listed below.
  * It now restores container states after Ctrl-C, SIGTERM or SIGHUP as well.
  * A failed restore fails the script and appears in the summary.
  * It re-checks Docker Desktop before every engine switch.
  * Its control flow is tested (`tests/test_e1_verify_script.py`).
* **E1 integration tests.** They now verify the DBResearch Docker identity, that Docker Desktop
  is closed, and that exactly one engine is running, **before** any database connection. This
  also holds when they are run without the script.
* **Docker routing.** `verify_identity` refuses a non-default `DOCKER_CONTEXT`, as well as a
  foreign `DOCKER_HOST`.
* **Q9: unchanged and unresolved.** Both modes remain available, `restore` remains the approved
  primary, and no final recommendation is made until the control has run on PostgreSQL 19.0 and
  MongoDB 8.0 and its results have been reviewed (design §8).

## Tests run in Claude's workspace

**Environment.**
* Python 3.13.18, with numpy and psutil.
* Not installed: psycopg and pymongo.
* Not available: Docker, PostgreSQL 19 and MongoDB 8.0, and network for pip.

```
python3 -m unittest discover -s tests -v
Ran 238 tests in 45.1s
OK (skipped=6)
```

**How to read these numbers.** In `unittest`, `skipped=6` is **not** a subset of `Ran 238`:

* **Test-level skips (2).** A test method that raises `SkipTest` itself is counted in `Ran` and
  in `skipped`:
  * `test_db_adapters.TestIdMapping.test_real_bson_int64`: pymongo/bson not installed.
  * `test_generator.TestBsonSize.test_matches_pymongo_if_installed`: pymongo not installed.
* **Class-level skips (4).** A test class whose `setUpClass` raises `SkipTest` adds one entry to
  `skipped`, is **not** counted in `Ran`, and none of its methods are executed. The four classes
  and their reasons:
  * `test_db_integration.PostgresIntegration` (10 methods): `BENCH_DB_TESTS` unset.
  * `test_db_integration.MongoIntegration` (9 methods): `BENCH_DB_TESTS` unset.
  * `test_e1_integration.PostgresE1Integration` (5 methods): `BENCH_E1_TESTS` unset.
  * `test_e1_integration.MongoE1Integration` (5 methods): `BENCH_E1_TESTS` unset.

Exact result, from unittest's own counters (`TestResult.testsRun`, `addSuccess`, `failures`,
`errors`, `skipped`):

| | Count |
|---|---|
| Test methods defined | 267 |
| Executed (`Ran`) | **238** |
| Passed (`addSuccess`) | **236** |
| Skipped inside `Ran` | 2 |
| Failures | **0** |
| Errors | **0** |
| Class-level skips (not in `Ran`) | 4 entries = 29 methods not executed |
| `skipped` as printed by unittest | 6 = 2 + 4 |

Checks: 236 + 2 + 0 + 0 = 238 = `Ran`, and 238 + 29 = 267 methods.

**About 224.** "238 − 6 = 232" (or, for the previous run, "230 − 6 = 224") would subtract the
4 class-level skips from `Ran`, which never contained them. The correct previous-run figures were
`Ran 230`, 228 passed, 2 skipped inside `Ran`, plus 4 class-level skips, 0 failures, 0 errors.
The earlier report should have shown this breakdown explicitly.

Per module ("methods" = test methods defined; for the integration modules, "skipped" counts
class-level entries):

| module | methods | skipped | failed |
|---|---|---|---|
| test_db_adapters | 27 | 1 | 0 |
| test_db_cli | 4 | 0 | 0 |
| test_db_integration | 19 | 2 | 0 |
| test_db_integration_optin | 13 | 0 | 0 |
| test_db_updates | 8 | 0 | 0 |
| test_e1_environment | 15 | 0 | 0 |
| test_e1_integration | 10 | 2 | 0 |
| test_e1_physical | 6 | 0 | 0 |
| test_e1_planning | 9 | 0 | 0 |
| test_e1_runner | 6 | 0 | 0 |
| test_e1_schedule | 12 | 0 | 0 |
| test_e1_sessions | 12 | 0 | 0 |
| test_e1_verify_results | 17 | 0 | 0 |
| test_e1_verify_script | 7 | 0 | 0 |
| test_equivalence | 18 | 0 | 0 |
| test_generator | 39 | 1 | 0 |
| test_loader | 16 | 0 | 0 |
| test_queries | 21 | 0 | 0 |
| test_storage | 8 | 0 | 0 |

**Regression and opt-in behaviour.**
* **M1/M2:** no pre-existing test file was changed. On the unmodified base, the same command
  gives `Ran 154`: 152 passed, 2 skipped inside `Ran` (pymongo), plus 2 class-level skips (M2
  integration), with 0 failures and 0 errors. The same 154 tests give the same outcomes in this
  revision. The remaining 84 executed tests are new E1 tests, and all of them pass.
* **Misspelled engine:** `BENCH_E1_TESTS=postgress` → `FAILED (errors=2)`. A wrong value is an
  error, not a skip.
* **Missing driver:** `BENCH_E1_TESTS=postgres` with psycopg missing → an ERROR. Once enabled, a
  missing driver is loud.

**Not run anywhere so far:**
* any test against PostgreSQL 19.0 or MongoDB 8.0;
* any Docker command;
* `scripts/e1_local_verify.sh` against real Docker. Only its control flow was run, with a
  stand-in `python`.
* calibration;
* any measured run.

The Q9 diagnostic used a temporary **PostgreSQL 16.15** cluster in the workspace, with no timing.

## Verification script: classification and writes

`scripts/e1_local_verify.sh` is **not read-only** and **not a benchmark**. It changes container
running states, runs tests that write to the databases, and runs the E1 runner on a tiny
validation pilot.

### Everything it may write

| Where | Object | What happens | By |
|---|---|---|---|
| PostgreSQL + MongoDB | `e1test_s1kb_d1` | Reset (drop + reload, 1,000 docs), updated, validated; **left in place** | E1 integration tests, CLI validation pilot |
| PostgreSQL + MongoDB | `m2test_<8 hex chars>`, `…_r`, `…_u`, `…_s`, `…_x` | Created, loaded and queried; the D3 test creates expression indexes on them (PostgreSQL); **dropped at the end** (a drop failure is an ERROR) | M2 integration tests |
| PostgreSQL + MongoDB | `benchmark_metadata` | Only the rows/documents whose key is one of the names above are written or deleted. PostgreSQL creates the table if it is missing | M2 loader (both tests) |
| PostgreSQL | whole instance | `VACUUM (ANALYZE)` on `e1test_s1kb_d1`; `CHECKPOINT` (instance-wide flush, no data change) | E1 stabilization |
| MongoDB | whole instance | `fsync` (instance-wide flush, no data change) | E1 stabilization |
| Containers | `dbresearch-postgres`, `dbresearch-mongo` | Stopped/started; original states restored at exit | the script, via `bench.e1.environment` |
| Files (repo) | `results/e1/verification/<stamp>/`, `results/e1/validation/` | Logs, reports and the pilot's raw folder (git-ignored) | the script, CLI pilot |
| Files (temp) | system temp directory | Integration-test raw folders and monitor CSVs (temporary) | E1 integration tests |

### What it never writes

* **`benchmark_documents`**: read only (existence, count, load metadata), compared before and
  after.
* **`m2test_d3_plan`**: read only. It can never be reset: it is in
  `bench.db.base.PROTECTED_NAMES`, and E1 refuses it as a target. M2 test names are
  `m2test_` + 8 random hex characters, which cannot form `d3_plan`.

### Safety confirmations

Each item says how it is enforced and how it is tested. "Tested" means unit tests in this
workspace, not a run against your Docker.

1. **Docker Desktop and unrelated containers are never touched.**
   * The only Docker commands are:
     * `docker info`;
     * `docker inspect` of the two DBResearch containers;
     * `docker volume inspect` of their two volumes;
     * `docker compose --env-file .env -f docker/compose.yaml -p dbresearch start|stop postgres|mongo`.
   * Other verbs and services are refused (`Docker.compose` allowlist).
   * A Docker Desktop engine is refused: the run aborts on a foreign `DOCKER_HOST`, a non-default
     `DOCKER_CONTEXT`, or `docker info` reporting Docker Desktop.
   * Docker Desktop itself is only observed: `tasklist.exe` reads the Windows process list.
   * Tests: `test_e1_environment` (allowlist, identity mismatches, Desktop detection, context and
     host refusal), `test_e1_verify_script.test_no_destructive_docker_commands`, and a source scan
     of `bench/e1`.
2. **No volume is deleted or recreated.**
   * There is no `down`, `rm`, `kill`, `prune`, volume or image command anywhere in `bench/e1` or
     the script.
   * `compose start` only starts existing containers, and `compose stop` only stops them; neither
     creates or removes containers or volumes.
   * Identity checks require both named volumes to exist and be mounted. A missing one aborts the
     run; it is not created.
3. **`m2test_d3_plan` is never reset.** See "What it never writes" above. Tests:
   `test_e1_verify_results.TestTargetsAndM2`; and `test_e1_integration` compares its state before
   and after (when run).
4. **Original container states are restored, even after a failure.**
   * The states are recorded before the first change.
   * The `EXIT` trap restores them after a normal end, a test failure, a switch failure, Ctrl-C,
     SIGTERM or SIGHUP. Restoring stops first, then starts, then re-reads the states.
   * A mismatch or error fails the script and is reported. Nothing is deleted in that case.
   * Not possible after SIGKILL, a WSL shutdown or power loss.
   * Tests: `test_e1_verify_script` (success, test failure, switch failure, SIGTERM, failed
     restore).
5. **It stops before database mutations if identity checks fail.**
   * Order: unit tests (no database) → read-only `check-env` → **exit 1 if it fails**. No
     container action, no database connection.
   * Every switch re-runs the identity check and the Docker Desktop check. If a switch fails, no
     database test runs for that engine.
   * The E1 integration tests and every E1 run re-check identity before connecting.
   * The M2 integration tests (unchanged M2 code) do not check identity themselves. In the
     script they only run after `check-env` and a successful identity-checked switch.
   * Tests: `test_e1_verify_script` (identity failure → no further actions; switch failure → no
     database tests for that engine).

## Local verification (only after your approval to apply the patch)

```bash
cd ~/db-benchmark && source .venv/bin/activate
bash scripts/e1_local_verify.sh
# only if tasklist.exe interop is unavailable and Docker Desktop is confirmed closed:
# E1_ATTEST_DOCKER_DESKTOP_CLOSED=1 bash scripts/e1_local_verify.sh
```

The report goes to `results/e1/verification/<stamp>/` (git-ignored). The exit code is 0 only if
every step passed, including restoring the container states.

## Next phase (after local verification passes)

```bash
python -m bench.e1 plan --plan-seed <seed>            # once; record the seed
python -m bench.e1 calibrate --workload C --provisional-n 20000 --warmup-mode restore
python -m bench.e1 calibrate --workload B --provisional-n 20000 --warmup-mode restore
python -m bench.e1 calibrate --workload A --provisional-n 20000 --warmup-mode restore
python -m bench.e1 show-calibration                   # review; flag short runs
python -m bench.e1 approve-calibration --by "<name>"  # explicit approval
```

Before any measured run, the Q9 control (design §8.5) and its decision rule should be approved,
run on PostgreSQL 19.0 / MongoDB 8.0, and reviewed. Until then the primary warm-up protocol stays
unresolved: `restore` is the approved default, and `reload` is the control.

## D6 archive command (added after the R2b import, 2026-12-05)

Implements the D6 mechanism of `docs/M3_spec_v1.3.md` §13. Not part of package R2b.

```bash
python -m bench.e1 archive --to /mnt/<drive>/<archive-dir> [--kind raw|calibration|validation]
```

* `bench/e1/archive.py`: archives complete folders only (temporary `.<run_id>.partial` folders are
  ignored). A source folder must contain exactly the files listed in its `SHA256SUMS` plus
  `SHA256SUMS`, no subdirectory, and every digest must match; otherwise it is reported as failed and
  not copied.
* The destination must be an existing absolute directory, outside `results/e1/`, on a different
  filesystem (`st_dev`) from `results/e1/`. On DBResearch the repository is on the WSL ext4 disk and
  `/mnt/c` is the Windows drive (9p), so `/mnt/c/...` qualifies; `/tmp` or another path on the WSL
  disk is refused.
* Copy to `<dest>/<kind>/.<run_id>.partial`, verify the checksums again at the destination, then rename
  to `<dest>/<kind>/<run_id>` and make the files read-only where the mount allows it.
* An identical, verified destination folder is reported as already archived; a different one, or a
  leftover temporary folder, is a failure and is left as it is. Exit codes: 0 all archived or already
  archived, 1 some folders failed, 2 refused (bad destination, same filesystem, unknown kind).
* Nothing in the source is modified, moved or deleted, and nothing at the destination is deleted. The
  module contains no deletion call; the package scan for destructive Docker commands still passes.
* Tests: `tests/test_e1_archive.py` (10, temporary directories only): archive and source-unchanged
  snapshot, idempotence, same-filesystem refusal (real `st_dev`), destination inside results, bad
  destination and kind, corrupt and unlisted files not copied, existing different destination never
  overwritten, leftover temporary folder kept, nothing to archive, CLI registration and exit code 2.
