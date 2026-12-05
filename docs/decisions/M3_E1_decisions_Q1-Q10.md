# M3 Experiment E1 — Decision Record Q1–Q10

| | |
|---|---|
| Approver | Abdelhalim Msbah |
| Date of this record | 2026-12-05 |
| Specification | `docs/M3_spec_v1.3.md` (approval E.1) |
| Implementation | `bench/e1` v0.1.0, package R2b (approval E.5; imported verbatim) |

## Provenance

Q1–Q8 and Q10 were decided in the project discussion that produced the E1 implementation packages
R1, R2 and R2b. That discussion is not stored in this repository. On 2026-12-05 the approver confirmed
these decisions as previously approved and instructed that they be recorded here (approval E.3). The
proposed final values below were taken from the R2b implementation and its design document
(`docs/M3_E1_design.md`) and checked against the code. Q9 is recorded as unresolved on the
approver's instruction.

Status values: **approved (previous project decision)**; **approved (implements spec clause)** — the
decision is the implementation of an already-approved clause of the specification; **unresolved**.

## Decisions

| # | Decision | Final value | Source in code / spec | Status |
|---|---|---|---|---|
| Q1 | Docker identity | Before any action the environment is positively identified: `DOCKER_HOST` unset or a local unix socket; `DOCKER_CONTEXT` unset or `default`; the engine is not a Docker Desktop engine; `docker/compose.yaml` declares the expected project, container names and images; for each container the name, compose project/service labels, image, named volume (mounted and existing) and compose-file label match. Any mismatch aborts. | `bench/e1/environment.py`; `tests/test_e1_environment.py`; spec v1.3 §4 step 1, §9 | **Approved (previous project decision)** |
| Q2 | Permitted Docker actions and Docker Desktop | Only `docker compose --env-file .env -f docker/compose.yaml -p dbresearch {start\|stop} {postgres\|mongo}`; any other verb or service raises; a test scans the package for `down`, `rm`, `prune`, `rmi`, `kill`, `volume rm`; every transition is logged. Engine switch: stop the other engine, start the selected one, readiness check (`SELECT 1` / authenticated `ping`), re-check exclusivity. `--no-manage-containers` only verifies. Docker Desktop: checked via `/mnt/c/Windows/System32/tasklist.exe`; running → abort; interop unavailable → abort unless `--attest-docker-desktop-closed` (status `attested`, run flagged). | `bench/e1/environment.py`; spec v1.3 §9, §10 | **Approved (previous project decision)** |
| Q3 | Calibration and operation counts | N_w = ⌈60 × slower-engine rate × 1.10⌉ (product rounded to 6 decimals first), rounded up to a multiple of 20; W = max(1,000, ⌈N_w/10⌉) rounded up to a multiple of 20. Calibration on 4 KiB / depth 3 / 20,000 documents. Values in `config/e1_calibration.json`, unapproved until `approve-calibration --by NAME` (SHA-256 of the approved content stored); any later calibration clears the approval; measured runs take N and W only from an approved, unmodified file; no `--n` option. Runs < 30 s are flagged. | `bench/e1/planning.py`, `schedule.py`, `cli.py`; spec v1.3 §3.3 (consistent with D5) | **Approved (previous project decision)** |
| Q4 | Run order | 27 cells × 3 repetitions × 2 engines = 162 runs. Cell order: BLAKE2b-seeded Fisher–Yates shuffle, written once to `results/e1/plans/`, never overwritten. Engine order: rep 1 PG→Mongo, rep 2 Mongo→PG, rep 3 PG→Mongo — a three-repetition counterbalanced alternating order, **not** strict ABBA. | `bench/e1/planning.py`; spec v1.3 §10 | **Approved (previous project decision)** |
| Q5 | Stabilization | PostgreSQL `VACUUM (ANALYZE)` then `CHECKPOINT`; MongoDB 8.0 `fsync`, with the WiredTiger checkpoint counter recorded before and after (the 8.0 documentation does not promise a checkpoint). Errors abort the run. | `bench/e1/orchestrate.py`, `sessions.py`; spec §4 step 4 | **Approved (implements spec clause)** |
| Q6 | Sessions, write concern, load metadata | PostgreSQL autocommit; `synchronous_commit`, `fsync`, `full_page_writes` must be `on` or the run aborts. MongoDB collection handle with `WriteConcern(w=1, j=True)`, effective concern verified and recorded in the load metadata; M2 loads without an explicit concern and historical M2 metadata are unchanged. | `bench/e1/sessions.py`; `bench/db/mongo.py`, `loader.py` (M2 v0.1.3); spec §2.2 | **Approved (implements spec clause)** |
| Q7 | Resource monitoring and validity | 1 Hz monitor in a spawned process: available memory, swap in/out, runner CPU (% of one core), runner RSS, database-container CPU and memory from cgroup v2. Swap activity in the measured window, available memory < 1 GiB, or no samples → `rejected`; client CPU > 90 % in > 10 % of samples, or too few samples → `flagged`. All samples stored. | `bench/e1/monitor.py`, `orchestrate.py`; spec §9 | **Approved (implements spec clause)** |
| Q8 | Timing boundaries | All requests built before the loop; each iteration `t0 = perf_counter_ns(); call; t1 = perf_counter_ns()`; latencies in a preallocated int64 array; no validation, logging or result allocation inside the loop; throughput = N / wall time of the measured loop, reported with the sum of latencies. Reads return the body only in both engines. | `bench/e1/runner.py`, `sessions.py`; spec §5, v1.3 §3.1 | **Approved (implements spec clause)** |
| Q9 | Warm-up state handling (`restore` vs `reload`) | **No final value.** Both modes implemented; `--warmup-mode restore\|reload` is required on every run, with no default. | `bench/e1/orchestrate.py`, `cli.py`; design §8; spec v1.3 §4 step 7, §15 | **Unresolved** |
| Q10 | Plan caching | psycopg auto-prepare left at its defaults; `prepare_threshold` and `prepared_max` recorded per run. PyMongo has no equivalent. | `bench/e1/sessions.py`; spec §2.2 (B3) | **Approved (implements spec clause)** |

## Q9 — what is and is not decided

**Decided (spec §3.2, §4 step 7):** warm-up operations never contaminate the measured phase. Warm-up and
measured operations are separate schedule streams with different phase salts; no warm-up operation is
a prefix of, or repeated in, the measured schedule; warm-up operations are never reported. This holds
in both modes.

**Not decided:** which physical state the measured phase starts from.

* `restore` — untimed writes return every warm-up-modified field to its generator value; no reload.
* `reload` — drop, reload, re-validate and re-stabilize the target.

The modes are not equivalent in any workload. Even in read-only workload C, where `restore` writes
nothing, the measured phase starts from different physical states: under `reload` the caches hold
pages written by the load, the relation is new (new OID, `pg_stat_*` counters at zero, fresh
statistics and visibility map after `VACUUM (ANALYZE)`), and the reopened connection has no prepared
statements; under `restore` the caches hold pages read by the warm-up, and the relation, its counters
and the prepared statements carry over. In workloads A and B, `restore` additionally adds write churn
(dead tuples, TOAST rewrites, autovacuum timing in PostgreSQL; record versions and cache churn in
MongoDB).

Note on the imported text: `docs/M3_E1_design.md` and `docs/M3_E1_implementation.md` (R2b, imported
verbatim) describe `restore` as "the approved primary protocol". This record supersedes that statement:
as of 2026-12-05 no mode is designated primary.

## Not approved (as of 2026-12-05)

* The proposed 36-run restore/reload control (`docs/M3_E1_design.md` §8.5) and its decision rule.
* Any calibration run and any approval of calibration values.
* Any measured E1 run; in particular workloads A and B wait for Q9.
* Loading or creating `benchmark_documents` (approval E.8 deferred).
* Committing `results/m2/` (retention under separate review).

## Related approvals recorded on 2026-12-05

| # | Approval | Scope |
|---|---|---|
| E.1 | Adopt M3 specification v1.3 | `docs/M3_spec_v1.3.md` |
| E.2 | M2 v0.1.3 with seven regression tests | backward compatible with existing M2 reports |
| E.3 | This decision record | — |
| E.4 | Q9 resolution | **unresolved**; PostgreSQL 19 and MongoDB 8.0 diagnostic plans to be reviewed, not executed |
| E.5 | Import R2b verbatim | after the specification and decision-record commits, in its own commit |
| E.6 | Local verification | unit tests; database integration tests only after a reviewed execution plan, only on isolated `e1test_*` and specifically authorized `m2test_*` targets; `m2test_d3_plan` permanently protected; no destructive Docker commands, volume operations or Docker Desktop interaction |
| E.8 | `benchmark_documents` | not created or loaded at this stage |

Permanently protected evidence: `m2test_d3_plan` (table and collection, with its `benchmark_metadata`
rows) in PostgreSQL 19.0 and MongoDB 8.0.18, and all M1/M2 reports and archives.
