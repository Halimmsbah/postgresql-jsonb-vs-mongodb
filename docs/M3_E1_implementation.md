# M3 — Experiment E1: implementation report

Package `bench/e1` v0.1.0. The design and the Q9 analysis are in `docs/M3_E1_design.md`.

**Status: implemented and unit-tested only.**

| Item | Status |
|---|---|
| Integration with PostgreSQL 19 / MongoDB 8.0 | Not run yet |
| Docker checks on DBResearch | Not run yet |
| Q9 (warm-up state handling) | Resolved as `reload` (2026-12-06); registered and verified by `show-q9` |
| Calibration | Not run, not approved |
| Measured runs | None (blocked until a calibration is approved in `reload` mode) |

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
| `orchestrate.py` | 10-step run protocol (Q9 = `reload`: reload → validate → stabilize → workload-matched warm-up → measured phase on the same session → final-state verification); `restore` kept but refused for measured runs; both-engine cells |
| `q9.py` | Q9 resolution file, its approval command and the measured-run gate |
| `cli.py`, `__main__.py` | `python -m bench.e1 …` |

### New: tests and other files

* **Tests:**
  * `tests/test_e1_schedule.py` (12)
  * `test_e1_physical.py` (6, Q9 diagnostics and summary)
  * `test_e1_planning.py` (9)
  * `test_e1_runner.py` (6)
  * `test_e1_sessions.py` (12)
  * `test_e1_environment.py` (15)
  * `test_e1_verify_script.py` (4, general-verification control flow; H3)
  * `test_e1_verify_results.py` (17)
  * `test_e1_q9_gate.py` (Q9 execution gate; H2)
  * `test_e1_reload_protocol.py` (10, reload operation order, warm-up state, final-state replay
    and recording)
  * `test_e1_integration.py`: 3 per engine, opt-in through `BENCH_E1_TESTS`; no workload, no warm-up mode (H3)
* **Docs:**
  * `docs/M3_E1_design.md`
  * this file
  * `docs/experiments/E1_Q9/`: physical-effects script, PG 16.15 output and a provenance README
* **Verification script:** `scripts/e1_local_verify.sh`, general verification only (H3): guarded
  unit tests and read-only checks. It changes no container state and touches no database (see
  "Verification procedures" below).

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
2. **Q9 recording.** No protocol change: both `restore` and `reload` stay available. (The R2b
   text said `restore` stays primary; superseded by the decision record of 2026-12-05: Q9 is
   unresolved and neither mode is primary.)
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
* **Q9: unchanged and unresolved.** Both modes remain available and neither is primary or
  preferred (decision record, 2026-12-05; the R2b text called `restore` the approved primary).
  No final recommendation is made until the control has run on PostgreSQL 19.0 and
  MongoDB 8.0 and its results have been reviewed (design §8). *(Superseded on 2026-12-06: Q9 was resolved as
  `reload` without the control; see "Run protocol under the Q9 resolution".)*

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
* E1 functional validation (`validate-pilot`) against either engine.
* calibration;
* any measured run.

The Q9 diagnostic used a temporary **PostgreSQL 16.15** cluster in the workspace, with no timing.

## Verification procedures (H3, 2026-12-06)

Four separate procedures. None of them starts another, and each of 2–4 needs its own explicit
approval for that run. Earlier revisions combined 1–3 in one script that switched containers and
ran a fixed workload-A pilot in `restore` mode. That combined script was replaced.

| # | Procedure | Command | Containers | Databases | Workloads / warm-up mode |
|---|---|---|---|---|---|
| 1 | General verification | `bash scripts/e1_local_verify.sh` | read-only inspection; never started, stopped or switched | none | none |
| 2 | M2 integration tests | `BENCH_DB_TESTS=<engine> python -m unittest tests.test_db_integration -v` | the selected engine must already run; not managed | `m2test_<random>` objects, dropped at the end | none |
| 3 | E1 integration tests | `BENCH_E1_TESTS=<engine> python -m unittest tests.test_e1_integration -v` | identity, Docker Desktop and "exactly this engine runs" checked first; not managed | `e1test_s1kb_d1` reloaded and validated; protected objects read only | none |
| 4a | E1 functional validation | `python -m bench.e1 validate-pilot --engine <engine> --size-kb 1 --depth 1 --count 1000 --workload <W> --n 200 --warmup-mode <MODE> --no-manage-containers` | not managed with `--no-manage-containers` | `e1test_s1kb_d1` | `<W>` and `<MODE>` named explicitly by the operator; nothing is chosen by the code |
| 4b | Measured experiments | `python -m bench.e1 run` / `run-cell` | per spec v1.3 §4 | `e1test_*` | `--warmup-mode reload` only (Q9 resolution) and a calibration approved in `reload` mode; blocked until then |

**1. General verification** (`scripts/e1_local_verify.sh`). It runs:

* the repository state;
* the unit tests under the fail-closed guard (`docs/test_safety.md`; the integration classes are
  always skipped by that command);
* `python -m bench.e1 check-env`, which is read-only: `docker info`, `docker inspect` of the two
  DBResearch containers, `docker volume inspect` of their volumes, `tasklist.exe` and the memory
  check;
* `python -m bench.e1 show-q9`, which is read-only.

It writes only `results/e1/verification/<stamp>/`, which is git-ignored. Its control flow is
tested with a stand-in `python` (`tests/test_e1_verify_script.py`). The test also checks that the
script text contains no Docker or compose command, no integration test, no pilot, calibration or
run, and no workload or warm-up mode.

**2 and 3. Integration tests.**

* They run one engine at a time, with that engine already running, and never together with
  unit-test modules: under the guard they are skipped.
* The E1 integration tests check the E1 database layer only: target reload and validation,
  session semantics, and protected objects unchanged. They execute no workload and select no
  warm-up mode.

**4a. E1 functional validation.**

* This is a validation pilot, not a result (`results/e1/validation/`). It is the only procedure
  that executes a workload outside measured experiments.
* The operator names the workload and the warm-up mode explicitly on every invocation; the code
  implies no default. Q9 is resolved as `reload`, so a validation of the measured protocol uses
  `--warmup-mode reload`. `restore` remains accepted here because a pilot is not a result.

**Writes by procedures 2–4a.** None of them deletes or recreates volumes or touches Docker Desktop.

| Where | Object | What happens | By |
|---|---|---|---|
| PostgreSQL + MongoDB | `e1test_s1kb_d1` | Reset (drop + reload, 1,000 docs), validated; updated by a pilot; **left in place** | 3, 4a |
| PostgreSQL + MongoDB | `m2test_<8 hex chars>`, `…_r`, `…_u`, `…_s`, `…_x` | Created, loaded and queried; **dropped at the end** | 2 |
| PostgreSQL + MongoDB | `benchmark_metadata` | Only the rows/documents keyed by the names above | 2, 3, 4a |
| PostgreSQL | whole instance | `VACUUM (ANALYZE)` on the E1 target; `CHECKPOINT` | 4a (stabilization) |
| MongoDB | whole instance | `fsync` | 4a (stabilization) |
| Files | `results/e1/validation/`; system temp directory | pilot folders; integration-test temporary files | 3, 4a |

**Never written:**

* `benchmark_documents` and `m2test_d3_plan` are read only.
* `m2test_d3_plan` can never be reset: it is in `bench.db.base.PROTECTED_NAMES`, and E1 refuses it
  as a target.

**Docker.**

* The only Docker commands anywhere in `bench/e1` are `docker info`, `docker inspect` and
  `docker volume inspect`, plus the allowlisted `docker compose ... start|stop postgres|mongo`.
* `compose start|stop` is used only by `validate-pilot`, `calibrate` and `run` without
  `--no-manage-containers`. It is never used by procedures 1–3.
* Tests: `test_e1_environment` (allowlist, identity mismatches, Desktop detection, context and host
  refusal) and a source scan of `bench/e1`.

## Next phase (after the approved verification procedures pass)

```bash
# Q9 is resolved as reload (docs/decisions/M3_E1_Q9_resolution.md). Each step needs its own approval.
python -m bench.e1 show-q9                            # read-only: resolved, mode reload
python -m bench.e1 plan --plan-seed <seed>            # once; record the seed
python -m bench.e1 calibrate --workload C --provisional-n 20000 --warmup-mode reload
python -m bench.e1 calibrate --workload B --provisional-n 20000 --warmup-mode reload
python -m bench.e1 calibrate --workload A --provisional-n 20000 --warmup-mode reload
python -m bench.e1 show-calibration                   # review; flag short runs
python -m bench.e1 approve-calibration --by "<name>"  # accepted only if every workload was calibrated in reload mode
```

`--warmup-mode` is still required on every command; nothing defaults to `reload`. Measured runs
need the Q9 resolution and a calibration approved in `reload` mode (see "Q9 execution gate"
below). The 36-run Q9 control (design §8.5) is not to be run (resolution requirement 7).

## Run protocol under the Q9 resolution (`reload`, 2026-12-06)

`orchestrate.execute_run`, for both engines and all workloads including C:

1. **Reload.** Reset and reload `e1test_s{size}kb_d{depth}` with the M2 loader (once per run).
2. **Validate.** Metadata, id set, full logical content equal to the generator output.
3. **Stabilize.** One session is opened. PostgreSQL `VACUUM (ANALYZE)` + `CHECKPOINT`; MongoDB
   `fsync`. Diagnostics point 1 (`diagnostics_after_load`). The resource monitor starts.
4. **Full workload-matched warm-up.** W operations of the warm-up schedule (own BLAKE2b phase salt
   `"warmup"`; same mix as the measured phase: A 50/50, B 95/5, C 100/0) on that session.
   Excluded from statistics. Recorded: `warmup_checks` (operations, reads, update match checks)
   and diagnostics point 2 (`diagnostics_after_warmup`).
5. **No reset.** No reload, `VACUUM`, `CHECKPOINT`, `fsync` or reconnect. `warmup_state` records
   `reset_before_warmup: true`, `reset_between_warmup_and_measurement: false`,
   `same_session: true`, the expected number of documents the warm-up touched and the SHA-256 of
   their expected state (`verify.state_digest`). `diagnostics_before` is the point-2 snapshot.
6. **Measured phase** on the same session: N operations of the measured schedule. Then
   diagnostics point 4 and `physical_summary`, which records autovacuum (PostgreSQL) and
   checkpoints (MongoDB) separately for the warm-up and the measured windows.
7. **Final-state verification.** The logical state must equal a replay of the warm-up **and**
   measured schedules on the generator (`final_state.replayed_phases = ["warmup", "measure"]`),
   plus the other post-run checks (errors, update matches, sampled reads, no open transaction).

Tests: `tests/test_e1_reload_protocol.py` (operation order with fakes, deterministic warm-up
state, final-state replay, recording). No database is used.

## Q9 execution gate (H2, 2026-12-06)

Implemented in `bench/e1/q9.py`, `bench/e1/planning.py`, `bench/e1/orchestrate.py` and
`bench/e1/cli.py`. Tests: `tests/test_e1_q9_gate.py` and `tests/test_e1_planning.py`. Every
mode-dependent case is tested for both modes.

* **Measured runs are blocked while Q9 is unresolved.**
  * `run` and `run-cell` (result kind `raw`) need a verified resolution in
    `config/e1_q9_resolution.json`.
  * The check happens in `execute_run` before any environment, Docker or database action and
    before any result folder is created.
  * The CLI checks it again before calling `execute_run`.
  * Q9 was resolved as `reload` on 2026-12-06 and recorded with the command below.
    `show-q9` reports the resolution as verified and measured runs as allowed only with
    `--warmup-mode reload`; they remain blocked until a calibration is approved in that mode.
* **Recording a resolution.**
  * The resolution file is written only by
    `approve-q9-resolution --mode <MODE> --by <name> --decision-record docs/decisions/<file>`.
  * The decision record must lie under `docs/decisions/` and contain exactly one line
    `Q9 resolution: <MODE>`, matching `--mode`.
  * The file stores SHA-256 hashes of its own content and of the decision record. Any later edit
    to either re-blocks measured runs.
  * An existing resolution is never overwritten.
* **Calibration approval alone never authorizes a measured run.**
  * Each calibration entry records its `warmup_mode`.
  * `approve-calibration` is refused while Q9 is unresolved, and also when any workload was
    calibrated in another mode or without one.
  * `approved_counts` requires the resolved mode, an approval in that mode, and an unmodified
    calibration file.
  * A measured run must use exactly the approved N_w and W.
* **No implicit mode.**
  * `--warmup-mode` is required on `validate-pilot`, `calibrate`, `run` and `run-cell`.
  * `execute_run` has no default and rejects missing or unknown values.
  * `record_calibration` needs an explicit mode.
* **`restore` stays in code.** Validation pilots and calibration runs still accept it, because
  they are not experimental results. A calibration in `restore` mode cannot be approved, and a
  measured run in `restore` mode is refused.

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
