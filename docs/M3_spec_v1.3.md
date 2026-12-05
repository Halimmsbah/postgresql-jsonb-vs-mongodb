# M3 — Benchmark Runner & Performance Evaluation
**Technical Specification v1.3 — approved decisions D1–D6, E1 decisions Q1–Q8 and Q10; Q9 open (supersedes v1.2)**

Approved by Abdelhalim Msbah on 2026-12-05 (approval E.1). E1 decisions: `docs/decisions/M3_E1_decisions_Q1-Q10.md`.

Status: approved specification. An E1 implementation (`bench/e1`, package R2b) is approved for import;
E2 and E3 are not implemented. **No performance results exist.** No calibration has been run.
Builds on M1 generator v0.2.0 and M2 `bench/db` v0.1.3 (the D3 query forms of v0.1.2 plus the E1
target-protection and write-concern extensions; approval E.2).

## 0. Changes

### v1.3 (from v1.2)

Base text: `M3_spec_v1.2.md`, SHA-256 `ef74789154333f86d8dd5afe284ff3c0306f51c559a3683ec347bec269272af4`.
Only the clauses listed here changed; all other text is v1.2 verbatim.

| Clause | v1.2 | v1.3 |
|---|---|---|
| Header | builds on M2 v0.1.1 | builds on M2 v0.1.3; E1 decision record referenced |
| §3.1 Operations | reads from `benchmark_documents`; MongoDB `find_one({"_id": Int64(id)})` returns `_id` | reads from the run's own `e1test_*` target; both engines return the document body only (PG `doc` column, `id` not selected; MongoDB projection `{_id: 0}`) |
| §3.3 Counts | N_w chosen so the slower engine needs ≥ 60 s; W = max(1,000, N_w/10) | exact calibration rule and approval gate of Q3 (multiples of 20, file-based approval, no command-line override) |
| §4 step 1, §9 | Docker Desktop closed "where available" | positive Docker identity and the Q1/Q2 Docker-safety rules; Docker Desktop check via WSL interop or operator attestation (flagged) |
| §4 step 7 | "Warm-up: W operations (not reported)" | warm-up/measure separation stated as approved; warm-up-state handling (`restore` / `reload`) stated as **unresolved (Q9)** |
| §4.1 E1 baseline | "drop and reload the target" | drop and reload the run's own `e1test_*` target only; protected names never reset |
| §10 Run order | configuration order randomized; engine order alternating | cell order by seeded Fisher–Yates shuffle written once; three-repetition counterbalanced alternating engine order, **not** strict ABBA (the "ABBA order" entry in the v1.1 change table is superseded) (Q4) |
| §10 Raw data | `results/m3/raw/<run_id>/`, `results/m3/summary/` | per-experiment roots `results/e1/`, `results/e2/`, `results/e3/`; non-result subtrees `calibration/`, `validation/`, `plans/` |
| §13 D6 | archive after each session (no mechanism) | mechanism defined: archive command, destination on a different filesystem, checksum re-verification at the destination, source never modified |
| §14 Limitations | — | Q9 open; MongoDB restore churn unmeasured; E1 physical diagnostics exist only for PostgreSQL 16 |
| §15 (new) | — | E1 decision record and the single open item (Q9) |

### v1.2
* §4 step 2 and §6.5 no longer conflict: baseline handling is defined per experiment (§4.1).
  E1 reloads before every repetition (C included), E2 keeps the loaded documents and rebuilds and
  re-verifies the index strategy, E3 uses a new empty target per repetition.
* D1–D6 approved (§13).

### v1.1 (from v1.0)

| Item | v1.0 | v1.1 |
|---|---|---|
| Workload read (A1) | Q1/Q2/Q3, index configuration unspecified | Point read by primary key, full document returned; Q1–Q3 only in the index experiment |
| Run length (A2) | 10 s warm-up + 60 s fixed duration | Fixed operation counts (warm-up W, measured N), identical for both engines |
| Key distribution (A3) | unspecified | Uniform random IDs from a deterministic schedule function |
| Post-load state (A4) | unspecified | Fixed stabilization procedure before every run |
| Insert benchmark (A5) | once, no indexes | Once per index strategy (insert slowdown, RQ2) |
| PG query forms (A6) | unspecified | Path form for B-tree, containment form for GIN; support matrix; both forms measured |
| Planner statistics (A7) | unspecified | `ANALYZE` after every `CREATE INDEX` |
| Parallelism, collation (B1, B2) | unspecified | PG parallel workers 0; binary text comparison in both engines |
| Plan caching (B3) | unspecified | Engine/driver defaults kept and recorded |
| Percentiles, run order, monitoring, validity | partial | Thresholds, ABBA order, 1 Hz monitoring, explicit validity criteria |

## 1. Experiments and research questions

| Experiment | Question | What is timed | Indexes |
|---|---|---|---|
| **E1 — Workloads** | RQ1 (size, depth), RQ3 (workload mix) | Point reads and updates by ID under workloads C, B, A | Primary key only |
| **E2 — Index/query** | RQ2 | Q1, Q2, Q3 under each index strategy; index build time | One strategy at a time |
| **E3 — Bulk insert** | RQ1 (insert), RQ2 (insert slowdown) | Bulk ingestion into a fresh target per index strategy | Strategy created on the empty target first |

The relational PostgreSQL baseline stays out of scope until it is confirmed against the submitted proposal.

## 2. Factors and fixed settings

### 2.1 Factors
Document size 1, 4, 16 KiB × nesting depth 1, 3, 5 × engine {PostgreSQL JSONB, MongoDB}.
Dataset: 20,000 documents (pilot). Larger datasets only after the pilot and a resource/disk check.
Data source: M1 generator (seed 42), loaded and validated with M2.

### 2.2 Engine and session settings (applied by the runner, verified and recorded per run)

| Setting | PostgreSQL | MongoDB |
|---|---|---|
| Durability | `fsync=on`, `synchronous_commit=on` (verified with `SHOW`) | write concern `{w: 1, j: true}` for inserts and updates (set on the collection handle; recorded from the handle) |
| Transactions | autocommit; each update is its own committed transaction | single-document operations, no sessions |
| Parallel query (B1) | `SET max_parallel_workers_per_gather = 0` per session | n/a (single-threaded per query) |
| Index build parallelism | `SET max_parallel_maintenance_workers = 0` in the index-build session only (**D2**) | default; recorded |
| Text comparison (B2) | `COLLATE "C"` on every text expression in queries **and** B-tree expression indexes (identical expressions) | `simple` (binary) collation; verify the collection and indexes have no non-simple collation |
| Plan caching (B3) | defaults kept: psycopg `prepare_threshold=5`, `plan_cache_mode=auto`; recorded | default plan cache; recorded |
| Buffer/cache memory | defaults (`shared_buffers`, OS page cache) recorded | default WiredTiger cache recorded |
| Background work | autovacuum and checkpoints left on; activity recorded | checkpoints left on; activity recorded |

Session settings change nothing on the server; Docker Compose, server configuration files, `.env` and
volumes are not modified. Cache equivalence between engines is **not** claimed (§9).

## 3. Operation schedules (E1)

### 3.1 Operations
* **Target (v1.3):** every E1 run reads and updates its own target `e1test_s{size}kb_d{depth}`.
  E1 never uses `benchmark_documents` or `m2test_d3_plan` as a target; only names matching
  `e1test_[a-z0-9_]+` are accepted by E1, and `m2test_d3_plan` is a protected name that no code path
  may reset (M2 v0.1.3). Like every M2 load, an E1 load records its status in the shared load-metadata
  table/collection `benchmark_metadata`, in the row keyed by its own `e1test_*` target name; rows of
  other targets are never written or deleted.
* **Read:** PostgreSQL `SELECT doc FROM <e1test target> WHERE id = $1` (`id` is not selected);
  MongoDB `find_one({"_id": Int64(id)}, {"_id": 0})`. Both engines return the document body only,
  without the lookup key, and the driver decodes it (JSON text in psycopg, BSON in PyMongo).
  Sampled-read verification rejects a payload that contains `_id`.
* **Update:** the three M1 operations (`set_status`, `set_counter`, `increment_counter`) executed
  server-side with the M2 builders (`pg_update`, `mongo_update`). Size-invariant by construction.

### 3.2 Schedule function
The schedule is a pure function `op(seed, workload, phase, i) -> (kind, id, update_op, value)`,
evaluated on demand (never materialized), using only `random.Random(int).random()` seeded from
BLAKE2b(seed, workload, phase, i) (same reproducibility rule as M1).

* **IDs:** uniform over `[0, count)`.
* **Mix:** blocks of 20 operations with exact proportions; positions inside each block are a
  deterministic permutation:

| Workload | Reads per block | Updates per block |
|---|---|---|
| C (read-only) | 20 | 0 |
| B (read-heavy) | 19 | 1 |
| A (balanced) | 10 | 10 |

* **Update types:** the k-th update of a schedule uses `("set_status", "set_counter", "increment_counter")[k mod 3]`.
  Values: status drawn from the allowed set; counter from the M1 counter domain.
* **Phases:** `warmup` and `measure` use different salts, so warm-up never replays measured operations.
* The same schedule (same seed) is used for both engines and all repetitions. A schedule digest
  (SHA-256 of the first N operations) is recorded with every run.

### 3.3 Operation counts (A2)
* Measured phase: **N_w operations per workload** (C, B, A), identical for every configuration and both engines.
* Warm-up: **W_w = max(1,000, N_w / 10)** operations of the same workload mix (`warmup` phase).
* N_w is fixed after the mini-pilot (§12) so the slower engine at 4 KiB / depth 3 needs ≥ 60 s.
  The runner flags any measured phase shorter than 30 s; flagged runs are reviewed, not silently kept.
* **Calibration rule (Q3, v1.3):** N_w = ⌈60 × slower-engine rate × 1.10⌉, the product rounded to
  6 decimals first, then rounded up to a multiple of 20. W_w = max(1,000, ⌈N_w / 10⌉), rounded up to a
  multiple of 20. Values are written to `config/e1_calibration.json` unapproved; an explicit
  `approve-calibration --by NAME` records the approval with a SHA-256 of the approved content; any later
  calibration clears it. Measured runs read N_w and W_w only from an approved, unmodified file; there is
  no command-line override. Calibration runs are written under `results/e1/calibration/` and are never
  experimental results.
* Throughput = N_w / measured wall time. With one worker in a closed loop, throughput ≈ 1 / mean
  latency; the two are reported together, not as independent evidence.

## 4. Run protocol (every run, every experiment)

1. **Environment check** (§9): positive Docker identity (Q1), only the measured engine's container
   running, Docker Desktop closed (Q2), memory/swap/disk recorded. Fail → run not started.
2. **Baseline:** prepared as defined for the experiment in §4.1 (reload for E1, kept documents for E2,
   new empty target for E3). Loads use the M2 loader (`--reset` semantics, batch 1,000, benchmark
   write concern). E1 resets only its own `e1test_*` target.
3. **Fast validation:** count, ID range/uniqueness (Int64 in MongoDB), full content checksum vs. the
   generator (M2 `compare_content`). Query equivalence is validated once per dataset and index strategy (E2).
4. **Stabilization (A4):** PostgreSQL `VACUUM (ANALYZE)` then `CHECKPOINT`; MongoDB `fsync`.
5. **E2 only:** create the strategy's indexes (timed separately), PostgreSQL `ANALYZE`, verify index
   inventory, record query plans (§6.4).
6. **Settings check:** apply §2.2 session settings; record `SHOW` / handle values.
7. **Warm-up:** W operations (not reported).
   * *Approved:* warm-up never contaminates the measured phase. Warm-up and measured operations come
     from separate schedule streams with different phase salts (§3.2), so no warm-up operation is a
     prefix of, or repeated in, the measured schedule, and warm-up operations are never reported.
   * *Unresolved (Q9):* how the state left by the warm-up is handled before the measured phase. Two
     modes are implemented and one must be named explicitly on every run (`--warmup-mode`, no default):
     `restore` (untimed writes return every warm-up-modified field to its generator value; no reload)
     and `reload` (drop, reload, re-validate and re-stabilize the target). Neither mode is designated
     primary in this specification. The modes leave different physical states — dead tuples, TOAST
     growth and autovacuum timing in PostgreSQL; record-version and cache churn in MongoDB; and, in
     every workload including read-only C, different cache contents, relation statistics, prepared
     statements and visibility state. They are therefore **not** treated as equivalent for any
     workload. Measured runs of workloads A and B require a resolution of Q9 (§15).
8. **Measured phase:** N operations, one worker, one persistent connection.
9. **Post-run checks:** zero errors; every update matched exactly one document; read results verified
   (§5); after E1 runs with updates, M2 validation with `allow_updated` (stable checksum, domains, sizes).
10. **Write raw results** (§10). A run failing any check in §11 is recorded as rejected, never deleted.

### 4.1 Baseline handling per experiment

| Experiment | Before every repetition | Steps of §4 that run |
|---|---|---|
| **E1 — Workloads** | Drop and reload the run's own `e1test_*` target, for every workload including read-only C (**D4**). Protected names (`m2test_d3_plan`) and M1/M2 targets are never reset | 1–4, 6–10 |
| **E2 — Index/query** | Keep the loaded, validated documents. Drop all secondary indexes, re-create the strategy's indexes, `ANALYZE` (PostgreSQL), re-verify the index inventory and re-record plans. Documents are not reloaded | 1, 5–10 (steps 2–4 once per configuration and engine, before its first strategy) |
| **E3 — Bulk insert** | New empty target, strategy indexes created on it, then the timed load (§7) | 1, 2 (empty target), 5 (indexes on the empty target), 6, then §7 and 9–10 |

Loading time never enters an E2 measurement, and no reload is performed where documents are unchanged.
If an E2 post-run check finds the documents changed (checksum mismatch), the run is rejected and the
dataset is reloaded and re-validated before the next run.

Warm-cache methodology: OS caches are not dropped between runs; container restarts between engines
reset engine buffers but not the OS page cache. This is stated in every report.

## 5. Timing boundaries

| Included in each timed operation | Excluded |
|---|---|
| Sending the request; server execution; commit (updates); receiving the full result; driver decoding (`json.loads` in psycopg, BSON decoding in PyMongo); for MongoDB cursors, iterating to the end; for PostgreSQL, `fetchone`/`fetchall` | Document generation; schedule evaluation; parameter generation; connection setup; result verification; logging; report writing; index creation (timed separately); data loading (except in E3) |

Timer: `time.perf_counter_ns()` immediately before the driver call and after the last result is decoded.

Result verification runs outside the timer for every operation: reads must return a document
(sampled content check every 100th read against the generator, accounting for prior updates via the
stable checksum rule); queries in E2 must return the expected ID set (digest compared with M2 ground truth).

Driver decoding cost differs between psycopg and PyMongo and is part of client-observed latency;
it is listed as a threat to validity.

## 6. E2 — Index/query experiment

### 6.1 Strategies (exactly one strategy present; all other secondary indexes dropped)

| PostgreSQL strategy | Definition |
|---|---|
| P0 none | primary key only |
| P1 GIN `jsonb_ops` | `CREATE INDEX … USING gin (doc)` |
| P2 GIN `jsonb_path_ops` | `CREATE INDEX … USING gin (doc jsonb_path_ops)` |
| P3 B-tree category | `((doc #>> '{…,category}') COLLATE "C")` |
| P4 B-tree category, region | `((doc #>> '{…,category}') COLLATE "C", (doc #>> '{…,region}') COLLATE "C")` |
| P5 B-tree score | `(((doc #> '{…,score}')::numeric))` (identical to the M2 Q3 expression) |

| MongoDB strategy | Definition |
|---|---|
| M0 none | `_id_` only |
| M1 category | `{"…category": 1}` |
| M2 category, region | `{"…category": 1, "…region": 1}` |
| M3 score | `{"…score": 1}` |

Plain `CREATE INDEX` / `createIndex` (not concurrent). Record build duration, `maintenance_work_mem`,
`max_parallel_maintenance_workers`, MongoDB `maxIndexBuildMemoryUsageMegabytes`.

### 6.2 Query forms and support matrix

| Strategy | Q1 | Q2 | Q3 |
|---|---|---|---|
| P1, P2 GIN | containment `@>` | containment `@>` | not supported |
| P3 | path form | partial (index on category, region filtered) | not supported |
| P4 | path form (leading column) | path form | not supported |
| P5 | not supported | not supported | path form (numeric) |
| M1 | supported | partial | not supported |
| M2 | supported (prefix) | supported | not supported |
| M3 | not supported | not supported | supported |

All PostgreSQL Q1/Q2 combinations are measured in **both** forms (path and containment) under every
strategy, including P0; Q3 in the numeric path form only. "Not supported" pairs are measured and labelled
as baselines. Index use is never forced; plans show what the optimizer chose.

### 6.3 Queries
Parameters: the 100 distinct Q1, Q2 and Q3 parameters from `make_params(cfg)`. Measured phase: R rounds
over the parameter list (R fixed in the mini-pilot), warm-up: 1 round. Results are reported per query
kind and form, never only as an aggregate. Returned rows: **id and full document** (**decision D1**);
the ID set is checked against M2 ground truth outside the timer.

### 6.4 Plan recording
PostgreSQL `EXPLAIN (FORMAT JSON)` (no `ANALYZE`) for every parameter; MongoDB
`explain("queryPlanner")`. Recorded per (strategy, kind, form): plan node types, index name used,
fraction of parameters whose plan used the strategy's index. Diagnostic `EXPLAIN (ANALYZE, BUFFERS)`
runs only outside measured phases and is labelled diagnostic.

### 6.5 Dataset reuse
Queries do not change data, so one loaded and validated dataset per configuration and engine is reused
across strategies and repetitions (§4.1): drop all secondary indexes → create the strategy's indexes →
`ANALYZE` → verify inventory → record plans → warm-up → measure. Index creation is re-done for every
repetition, so build duration is measured three times per strategy.

## 7. E3 — Bulk insert

For each configuration, engine and strategy (P0–P5, M0–M3), per repetition:
1. Fresh empty target (drop + create), create the strategy's indexes on the empty target (time recorded, not part of insert time).
2. Generate each batch of 1,000 documents **before** its timer starts; time only the write call
   (PostgreSQL `COPY` per batch + commit; MongoDB ordered `insert_many`, `{w:1, j:true}`).
   Client-side serialization (JSON text for COPY, BSON inside `insert_many`) is inside the timer for both.
3. Insert time = sum of batch times; documents/s = count / insert time; wall time also recorded.
4. Afterwards: count, fast validation, M2 storage report (logical vs physical, index sizes).

Reported as a comparison of the selected bulk-ingestion strategies, not of identical commands.
Insert slowdown per strategy = insert time(strategy) / insert time(none), per engine.

## 8. Metrics and statistics

Per run: operations, errors, wall time, throughput, mean, SD, min, P50, P95, P99, max latency,
separately per operation type (read, each update type, each query kind and form).

* Percentiles from all per-operation latencies of the measured phase (`numpy.percentile`, linear method).
* **P95 only if ≥ 200 operations; P99 only if ≥ 1,000 operations** of that type; otherwise "not reported".
* Across repetitions: mean, SD and 95 % t-interval of the per-run metrics; coefficient of variation.
  CV > 10 % triggers investigation (and possibly more repetitions) before results are used.
* No statistical-significance claims from three repetitions.
* Storage: M2 storage reports (logical vs physical kept separate; `$bsonSize` = logical BSON incl. `_id`;
  `pg_column_size` = stored JSONB value, not the full row size).
* **Data-to-cache ratio** per run: physical data size / configured engine cache (and / available memory).
* Background activity per run: PostgreSQL `autovacuum_count`, `n_tup_upd`, `n_tup_hot_upd`, checkpoints
  (`pg_stat_checkpointer` / bgwriter view as available); MongoDB checkpoint count from `serverStatus`.

## 9. Resource and environment controls

Sampling at 1 Hz in a separate process during warm-up and measured phases (overhead documented):
measured container CPU and memory (cgroup v2), host CPU, memory available, swap in/out (psutil),
disk read/write bytes (`/proc/diskstats`), client process CPU.

Recorded per run: engine versions, all §2.2 settings, `shared_buffers`, `effective_cache_size`
(planner estimate only), WiredTiger cache size, CPU model, WSL memory, disk free before/after,
Python and driver versions, git commit, schedule digest, run order position.

**Validity criteria** (failure → run rejected, kept as rejected):
* swap-in or swap-out activity during the measured phase;
* memory available below 1 GiB at any sample;
* the other engine's container running, or any additional container started during the run;
* Docker Desktop not closed. v1.3 (Q2): checked through WSL interop (`tasklist.exe`); a running Docker
  Desktop aborts the run. If interop is unavailable the run aborts unless the operator attests that
  Docker Desktop is closed (`--attest-docker-desktop-closed`); the status is then `attested`, never
  `verified`, and the run is flagged;
* Docker identity not positively established (Q1, v1.3): `DOCKER_HOST` unset or a local unix socket,
  `DOCKER_CONTEXT` unset or `default`, the engine not a Docker Desktop engine, and container names,
  compose project/service labels, images and named volumes matching `docker/compose.yaml` — any
  mismatch aborts the run;
* client process CPU ≥ 90 % for more than 10 % of samples (client-bound measurement) — flagged for review.

Threats recorded in every report: warm-cache methodology; engine caches not equivalent; pilot data fits
in memory (results describe the in-memory regime); WSL2 virtual-disk flush behaviour affects absolute
commit costs for both engines; single client worker; laptop thermal/power state (AC power and
high-performance power plan required, recorded).

## 10. Run order and raw data

* Cell order (v1.3, Q4): the cells (configuration × workload) are ordered by a BLAKE2b-seeded
  Fisher–Yates shuffle with a recorded plan seed; the plan is written once (`results/e1/plans/`) and
  never overwritten.
* Engine order: alternating per repetition (rep 1 PG→Mongo, rep 2 Mongo→PG, rep 3 PG→Mongo). This is a
  three-repetition counterbalanced alternating order, **not** a strict ABBA design (Q4, v1.3).
* Container switching (Q2, v1.3): the only permitted Docker mutations are
  `docker compose --env-file .env -f docker/compose.yaml -p dbresearch {start|stop} {postgres|mongo}`;
  `down`, `rm`, `prune`, `rmi`, `kill` and volume operations are never used. A started engine must pass
  a readiness check and exclusivity is re-checked; every transition is logged in the run record.
* Raw data (v1.3): one root per experiment — `results/e1/`, `results/e2/`, `results/e3/`. Run folders
  `results/<exp>/raw/<run_id>/` contain `run.json` (configuration, settings, environment, schedule
  digest, validation results), `latencies.csv.gz` (op index, type, latency ns, ok), `resources.csv.gz`,
  `plans.json` (E2), and `SHA256SUMS`. Folders are written under a temporary name and renamed when
  complete; files are read-only; an existing folder is never overwritten. Written once, never modified.
* Non-result subtrees: `results/<exp>/calibration/` (calibration runs), `results/<exp>/validation/`
  (non-performance validation pilots), `results/<exp>/plans/` (run-order plans). They are never
  reported as experimental results.
* Derived summaries in `results/<exp>/summary/`, reproducible from raw data by a script.
* Retention: `results/<exp>/` is not committed to Git (`.gitignore`); archiving follows D6 (§13).
  The retention of the M2 reports in `results/m2/` is a separate, open review item.

## 11. Acceptance and failure conditions

A run is accepted only if all hold:
* document count, ID set and content checksum match the generator before measurement;
* every E2 query returned the expected ID set; selectivity recorded;
* the expected index inventory was verified (E2, E3);
* zero driver/database errors; every update matched exactly one document; E3 final count = target count;
* post-run M2 validation passed (E1 runs with updates: `allow_updated`);
* all §2.2 settings verified as intended;
* validity criteria of §9 met;
* measured intervals contained no setup, loading or index creation (except E3 insert time).

## 12. Mini-pilot (before the full pilot)

Configuration 4 KiB / depth 3, 20,000 documents, both engines:
1. E1 with provisional counts (C, B, A) → choose N_w and W_w (§3.3).
2. E2 with P0/P3/P5 and M0/M1/M3 → choose R; check plan recording and ID verification.
3. E3 with P0 and M0 → check timing boundaries and storage reports.
4. Three repetitions each → CV, monitoring overhead, validity checks, total-time estimate.
Go/no-go for the full 20k pilot is decided on these numbers; mini-pilot numbers are not reported as results.

## 13. Decisions (approved 2026-12-05)

| # | Decision | Status |
|---|---|---|
| D1 | E2 query result shape | **approved:** id + full document; IDs verified against M2 ground truth |
| D2 | PostgreSQL index-build parallelism | **approved:** `SET max_parallel_maintenance_workers = 0` in the index-build session only; verified with `SHOW` and recorded |
| D3 | Binary text comparison | **approved:** M2 v0.1.2 path form `(doc #>> path) COLLATE "C" = value`; identical expression in B-tree indexes; M2 equivalence re-run |
| D4 | Baseline before repetitions | **approved:** per §4.1 (E1 reload incl. C; E2 keep documents; E3 new empty target) |
| D5 | Operation counts | **approved:** one N_w per workload for all configurations; runs < 30 s flagged |
| D6 | Raw-result retention (C7) | **approved:** archive `results/m3/raw` run folders with SHA256SUMS outside the WSL disk after each session. v1.3 path: `results/<exp>/raw` (§10); mechanism below |

**D6 mechanism (v1.3).** `python -m bench.e1 archive --to <destination> [--kind raw|calibration|validation]`
(default `raw`):
* only complete run folders are archived (no temporary `.partial` folders); the source checksums and
  the file set (exactly the files listed in `SHA256SUMS`, plus `SHA256SUMS`) are verified first;
* the destination must be on a different filesystem from `results/<exp>/` (for example a Windows drive
  under `/mnt/<drive>/`), otherwise the command refuses;
* each folder is copied to `<destination>/<kind>/<run_id>` through a temporary name, its checksums are
  re-verified at the destination, then it is renamed into place;
* an existing destination folder with identical content is reported as already archived; one with
  different content is an error and is never overwritten;
* the source is never modified, moved or deleted. Removing local copies is a separate manual decision.
Until the command has been used for a session, archiving for that session is not considered done.

## 14. Limitations

* No performance results exist yet. Mini-pilot numbers are calibration only.
* Q9 (warm-up state handling) is unresolved; measured runs of workloads A and B wait for its
  resolution. No workload is assumed to be unaffected by the choice of mode (§4 step 7). (v1.3)
* MongoDB 8.0 behaviour under `restore` churn has not been measured anywhere. (v1.3)
* The E1 physical-state diagnostics (`docs/experiments/E1_Q9/`) exist only for PostgreSQL 16.15 in a
  non-project environment; they are hypotheses until repeated on the project's PostgreSQL 19.0. (v1.3)
* 20,000 documents fit in memory for both engines; pilot results do not describe larger-than-memory behaviour.
* Cache settings are engine defaults and not equivalent; documented, not equalized.
* Bulk ingestion compares engine-specific loading mechanisms.
* One client worker; no concurrency sweep in M3.
* Relational baseline excluded pending confirmation.

## 15. E1 decisions and open items (v1.3)

The E1 implementation decisions Q1–Q10 are recorded in `docs/decisions/M3_E1_decisions_Q1-Q10.md`
(approver Abdelhalim Msbah, 2026-12-05). Q1–Q8 and Q10 are approved; Q5–Q8 and Q10 implement clauses
of this specification (§4 step 4, §2.2, §9, §5, §2.2 B3).

**Open: Q9 — warm-up state handling (`restore` / `reload`).** Not resolved by this specification.
Not approved: the proposed 36-run restore/reload control, any calibration run, and any measured run.
Diagnostic plans for PostgreSQL 19 and MongoDB 8.0 are to be reviewed before anything is executed.
