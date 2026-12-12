# Section III: Methodology Evidence Sheet (E1)

**Date:** 2026-12-06.
**Purpose:** verified source facts for writing Section III. This is not Section III text.
**Scope:** experiment E1 as actually executed. E2 and E3 are designed but **not executed**, and nothing here describes them as executed.
**Method:** I read the approved specifications, the decision records, the code, the calibration and results reports, all 162 raw `run.json` records, the run plan, the dataset manifests and the Docker Compose file. Aggregates over the 162 runs were computed read-only from `results/e1/raw/*/run.json`.

---

## 0. Evidence hierarchy (how conflicts were resolved)

Later dated and approved records supersede earlier ones.

| Rank | Source | Date | Status |
|---|---|---|---|
| 1 | Raw run records, `results/e1/raw/<run_id>/run.json` (162 folders) | 2026-12-06 05:52–10:11 +0200 | Primary evidence of what was executed |
| 2 | `docs/M3_E1_results_report.md` | 2026-12-06 (commit `f59e084`) | Consolidated E1 report |
| 3 | `docs/M3_E1_calibration_report.md`, `config/e1_calibration.json` | 2026-12-06; calibration approved 01:16:59 +0200 | Approved calibration |
| 4 | `docs/decisions/M3_E1_Q9_resolution.md`, `config/e1_q9_resolution.json` | 2026-12-06; approved 00:49:27 +0200 | Q9 resolved as `reload` |
| 5 | `docs/decisions/M3_E1_decisions_Q1-Q10.md` | 2026-12-05, updated 2026-12-06 | Q1–Q10 approved, including Q9 |
| 6 | `docs/M3_spec_v1.3.md` | approved 2026-12-05 | Specification. Its status lines ("Q9 open", "no results") are superseded by ranks 1–5. |
| 7 | `docs/M3_E1_design.md`, `docs/M3_E1_implementation.md` | 2026-12-05/06 | Implementation design; partly stale (see §6) |
| — | `incidents/20261205T2127Z_e1_gate_mutation/` and `results/e1/validation/20261205T232709_…` | 2026-12-05 | **Quarantined; not evidence** (`QUARANTINE.md`) |

Abbreviations used in the evidence column:

| Abbreviation | File |
|---|---|
| **RUN** | the 162 `run.json` files (aggregated) |
| **RES** | results report |
| **CAL** | calibration report |
| **Q9R** | Q9 resolution |
| **DEC** | decision record Q1–Q10 |
| **SPEC** | spec v1.3 |
| **DES** | E1 design document |

---

## 1. Verified facts (summary)

| # | Fact | Evidence |
|---|---|---|
| F1 | E1 measures primary-key point reads and point updates only; no secondary index exists | SPEC §1 table (E1 row: "Primary key only"); `bench/db/postgres.py:90` (`id BIGINT PRIMARY KEY, doc JSONB NOT NULL`); no index creation in `bench/e1/` |
| F2 | Factors: document size {1, 4, 16 KiB} × nesting depth {1, 3, 5} × workload {C, B, A} × engine {PostgreSQL JSONB, MongoDB} | SPEC §2.1; DES §1; RUN (`dataset.size_kb`, `dataset.depth`, `workload`) |
| F3 | 27 cells × 3 repetitions × 2 engines = **162 measured runs**. All 162 are `accepted`; 0 flagged, 0 rejected, 0 aborted. | RES header ("Outcome"); RUN: `status` = accepted ×162, `kind` = raw ×162 |
| F4 | 81 PostgreSQL runs and 81 MongoDB runs; 54 runs per workload; 54 per repetition | RUN (`engine`, `workload`, `rep`) |
| F5 | 20,000 documents per target, seed 42 | RUN `dataset.count` = 20000 ×162, `dataset.seed` = 42; SPEC §2.1 |
| F6 | Executed 2026-12-06, from 05:52:02 to 10:11:47 +0200, sequentially, with one client | RUN (`started_at` min, `finished_at` max); RES header |
| F7 | All runs used code commit `bc34826`. `dirty: true` comes only from untracked non-code files. | RUN `environment.git.commit`; RES header ("Code"); CAL environment note |
| F8 | Warm-up state handling was `reload` in all 162 runs, under an approved Q9 gate | RUN `warmup_mode`, `extra.calibration.q9_resolution.mode` = reload ×162; `config/e1_q9_resolution.json` |
| F9 | Operation counts came from the approved calibration (content SHA-256 `f768e742…`) in all 162 runs | RUN `extra.calibration.calibration_sha256`; `config/e1_calibration.json` `approval` |
| F10 | Insertion performance was **not** measured. Loading is untimed preparation before every run. | SPEC §1 (insertion belongs to E3); Q9R "Steps 1–4 and 6 are untimed"; DES §4 ("Nothing outside the two loops is timed") |

---

## 2. Experimental procedure

### 2.1 Design, scope and research questions

| Fact | Evidence |
|---|---|
| E1 addresses RQ1 (size and depth effects on reads and updates) and RQ3 (workload mix). It does not address RQ2 (indexing) or the insertion part of RQ1. | SPEC §1 table; `docs/paper/sections/01_introduction.md` §F |
| E2 (indexing strategies, RQ2) and E3 (bulk insert) are specified but not implemented or executed | SPEC header ("E2 and E3 are not implemented"); SPEC §6, §7 (design only) |
| Experimental unit: one run = one engine × one configuration × one workload × one repetition. Cell = configuration × workload. | DES §1 |
| The relational (normalized) PostgreSQL baseline is excluded | SPEC §1 (last line), §14 |

### 2.2 Run order

| Fact | Evidence |
|---|---|
| Cell order is a BLAKE2b-seeded Fisher–Yates shuffle. The plan seed is 42, and the plan was written once to `results/e1/plans/plan_seed42.json`. | DEC Q4; SPEC §10; plan file (`seed`: 42, `cells`: 27, `runs`: 162) |
| Engine order within a cell: rep 1 PostgreSQL→MongoDB, rep 2 MongoDB→PostgreSQL, rep 3 PostgreSQL→MongoDB. This is a three-repetition counterbalanced alternating order, **not** strict ABBA. | DEC Q4; SPEC §10; plan file `engine_order` |
| The 162 runs were executed in exactly the plan order | RES header ("executed in plan order"); RUN sorted by `started_at` matches `plan_seed42.json` `runs` (checked read-only) |
| Only one engine container runs during a run. The switch uses `docker compose … stop <other>` and `start <selected>`, followed by a readiness check (`SELECT 1` or an authenticated `ping`) and an exclusivity re-check. | DEC Q2; DES §7; RUN `containers.running`, `container_log` |

### 2.3 Per-run protocol (Q9 = `reload`)

This sequence applied to every run, both engines and all workloads, including read-only C:

> reload → validate → stabilize → full workload-matched warm-up → measured phase on the same session → final-state verification

| Step | What was done | Timed? | Evidence |
|---|---|---|---|
| 1 | **Environment check:** Docker identity, Docker Desktop closed, container switch, available memory ≥ 1 GiB | No | DES §4 step 1; RUN `docker_identity`, `docker_desktop`, `memory_precheck` |
| 2 | **Reload:** the run's own target `e1test_s{size}kb_d{depth}` is reset and reloaded from the deterministic generator (M2 loader, batches of 1,000). PostgreSQL: `COPY … FROM STDIN` per batch, one transaction per batch. MongoDB: ordered `insert_many` per batch with `{w:1, j:true}`. | No | Q9R protocol step 1; RUN `dataset_validation.load` (method, batch size 1000) |
| 3 | **Validation:** metadata, ID set (count 20,000, min 0, max 19,999) and the full logical content checksum against the generator | No | Q9R step 2; RUN `dataset_validation` (`passed` true ×162) |
| 4 | **Stabilization:** PostgreSQL `VACUUM (ANALYZE)` then `CHECKPOINT`. MongoDB `{fsync: 1}`, with the WiredTiger checkpoint counter recorded before and after. | No | DEC Q5; RUN `stabilization` |
| 5 | **Warm-up:** W operations of a separate warm-up schedule (own BLAKE2b phase salt) with the same read/update mix as the measured phase, on the session that the measured phase also uses. Excluded from the statistics. | Per-operation latencies are recorded only to detect errors; excluded from the statistics | Q9R step 4; DES §4 step 6; RUN `warmup_checks`, `n_warmup` |
| 6 | **No reset between warm-up and measurement:** no reload, `VACUUM`, `CHECKPOINT`, `fsync` or reconnect. Only one untimed read-only diagnostics snapshot. | — | Q9R step 5; DEC "Implemented sequence" step 5; RUN `warmup_state.reset_between_warmup_and_measurement` = false ×162, `same_session` = true ×162 |
| 7 | **Measured phase:** N operations of the measured schedule, one worker, one persistent connection | **Yes** | SPEC §4 step 8; Q9R step 5 |
| 8 | **Post-run checks:** zero errors; exactly one matched document per update; every 100th read verified against the generator; final state equals a replay of the warm-up and measured schedules; no open transaction | No | DES §4 step 9; RUN `post_checks` (all passed ×162) |
| 9 | **Write the raw folder:** `run.json`, `latencies.csv.gz`, `resources.csv.gz` and `SHA256SUMS`. The folder is read-only and written once. | No | SPEC §10; DES §4; RES header ("all 162 `SHA256SUMS` verify") |

**Starting state of the measured phase:** the generator output plus the warm-up's updates, identical for both engines. Warm-up updates are not undone: W/2 updates in A, W/20 in B and none in C.
*Evidence:* Q9R "Cache state and remaining limitations"; RUN `warmup_state.expected_state_sha256`.

### 2.4 Q9 decision (final)

| Fact | Evidence |
|---|---|
| **Resolved:** `reload` for every E1 measured run, both engines, all workloads | Q9R "Decision"; DEC Q9 row (status "Approved (2026-12-06)") |
| Approved by Abdelhalim Msbah, 2026-12-06T00:49:27+0200. The gate file stores the SHA-256 of the decision record, so any edit to the record blocks measured runs. | `config/e1_q9_resolution.json`; Q9R header ("Gate") |
| `restore` remains in the code but is refused for measured runs | Q9R "Decision"; DES §4 step 7 |
| The 36-run restore/reload control was **not** run | Q9R requirement 7; DEC conformance row 7; DES §8.5 ("Not to be run") |
| The rationale rests on mechanisms and on a PostgreSQL **16.15** diagnostic in a non-project environment. No PostgreSQL 19 or MongoDB 8.0 measurement of restore vs. reload exists. | Q9R rationale 3–4 and "Evidence limits"; DES §8.1 |

**Q9 status: resolved. No unresolved methodological decision blocks E1.**

### 2.5 Calibration (not experimental results)

| Fact | Evidence |
|---|---|
| Reference configuration: 4 KiB, depth 3, 20,000 documents, seed 42, `reload` mode | CAL header; `config/e1_calibration.json` `reference` |
| One provisional run per engine per workload: N = 20,000 and W = 2,000. Six runs in total, executed 2026-12-06 01:07–01:11 +0200. | CAL header and "Runs" table |
| Formula (Q3): N_w = ⌈60 × slower-engine rate × 1.10⌉ (product rounded to 6 decimals first), then rounded up to a multiple of 20. W = max(1,000, ⌈N_w/10⌉), rounded up to a multiple of 20. | DEC Q3; SPEC §3.3; CAL "Calculation" |
| The slower engine was MongoDB in all three workloads. Rates (ops/s), PostgreSQL / MongoDB: C 2822.295 / 2161.939; B 2398.770 / 1859.960; A 1144.004 / 914.231. | CAL "Result"; `config/e1_calibration.json` `rates_ops_s` |
| Approved counts: **C** N = 142,700, W = 14,280; **B** N = 122,760, W = 12,280; **A** N = 60,340, W = 6,040 | `config/e1_calibration.json`; CAL "Result"; RUN `n_measured`/`n_warmup` (matches in all 162 runs) |
| Approved by Abdelhalim Msbah on 2026-12-06T01:16:59+0200; content SHA-256 `f768e742…` | `config/e1_calibration.json` `approval`; CAL status row |
| The six calibration runs were all `flagged` only for duration under 30 s, which is expected for provisional runs. They are stored under `results/e1/calibration/` and are not experimental results. | CAL "Runs" and note; SPEC §3.3 |
| There is no command-line override of N or W. Measured runs read only the approved, unmodified file. | DEC Q3; DES §3 |

### 2.6 Repetitions

| Fact | Evidence |
|---|---|
| 3 repetitions per cell and engine. Every repetition reloads its own target (D4). | DEC Q4; SPEC §4.1, §13 D4; RUN `rep` |
| Across-repetition summaries actually reported: the median of the three runs, with the min–max range; the ratio of median throughputs. No significance claims. | RES "How values are aggregated"; `results/e1/figures/README.md`; SPEC §8 ("No statistical-significance claims from three repetitions") |
| **Author decision (2026-12-06):** the median and the range (minimum–maximum) of the three repetitions are the primary descriptive statistics. They are used descriptively because there are only three repetitions per cell. No statistical-significance claims are made. | Author instruction in this session, 2026-12-06 (not yet in a decision record in the repository) |
| **Disclosure — deviation from the specification.** SPEC §8 asks for the mean, SD, 95 % t-interval and coefficient of variation (CV) across repetitions, and says a CV above 10 % "triggers investigation (and possibly more repetitions) before results are used". The executed results report uses the median and the range instead and does not compute the CV or t-intervals. No additional repetitions were run. The investigation of the cells whose range exceeds 10 % is documented in §5.4. | SPEC §8 (lines 276–277); RES "How values are aggregated", "Repetition spread"; §5.4 below |

---

## 3. Environment and configuration

### 3.1 Hardware and operating system

| Item | Value | Source |
|---|---|---|
| CPU | AMD Ryzen 5 5600H with Radeon Graphics, 12 logical CPUs visible to WSL2 | RUN `environment.cpu_model`, `logical_cpus` (identical ×162) |
| **Memory visible inside WSL2** | 7,192,399,872 B (**6.70 GiB**) | RUN `environment.memory_total_bytes`, `memory_precheck.total_bytes` (identical ×162); CAL host line |
| Swap inside WSL2 | 2,147,483,648 B (2 GiB) | RUN `memory_precheck.swap_total_bytes` |
| **Host physical RAM** | 17,179,869,184 B (**16 GiB installed**); 14,877,257,728 B (13.86 GiB) reported usable by Windows | **Not in the E1 run records.** Read-only query on 2026-12-06 after the runs (PowerShell `Win32_PhysicalMemory`, `Win32_ComputerSystem`). It must be cited as a host specification, not as a run record. |
| WSL memory limit | No `.wslconfig` file was found in the Windows user profile, so the WSL2 default applies. The effective limit is the 6.70 GiB recorded above. | Read-only check on 2026-12-06 (file absent); RUN `memory_total_bytes` |
| Host OS | Microsoft Windows 11 Home, version 10.0.26300; Lenovo laptop, model 82K2 | Read-only query on 2026-12-06; not in run records |
| WSL | WSL 2.6.1.0; kernel 6.6.87.2-microsoft-standard-WSL2 | RUN `environment.platform`, `proc_version`; `wsl.exe --version` (2026-12-06) |
| Linux distribution | Ubuntu 24.04.5 LTS (WSL2) | RUN `docker_identity.engine.OperatingSystem` |
| Docker | Docker Engine 29.10.1 running inside WSL2, not Docker Desktop. Docker Desktop was verified closed (`tasklist.exe` via WSL interop) in all 162 runs. | RUN `docker_identity.engine.ServerVersion`, `docker_desktop.status` = verified_closed ×162 |
| Container resource limits | None declared in `docker/compose.yaml`, so containers are limited only by the WSL2 VM | `docker/compose.yaml` (no `cpus`/`mem_limit`/`deploy` keys) |
| Network | Client connects through `127.0.0.1` port mappings: PostgreSQL 5433→5432, MongoDB 27018→27017 | `docker/compose.yaml`; DES §9 ("Platform") |
| Free disk on the project filesystem | about 1.02 TB at run start (example run) | RUN `environment.disk_free_bytes_project_fs` |

### 3.2 Software versions

| Component | Version | Source |
|---|---|---|
| PostgreSQL server | **19.0 (Debian 19.0-2.pgdg12+1)**, image `postgres:19.0-bookworm` | RUN `engine_settings.server_version` (×81); `docker/compose.yaml` |
| MongoDB server | **8.0.18**, image `mongo:8.0.18` | RUN `engine_settings.server_version` (×81); `docker/compose.yaml` |
| Python | 3.12.3 | RUN `environment.python` |
| PostgreSQL driver | psycopg 3.3.9 | RUN `engine_settings.driver` |
| MongoDB driver | PyMongo 4.20.2 | RUN `engine_settings.driver` |
| Benchmark code | `bench/e1` v0.1.0, `bench/db` (M2) v0.1.3, `bench/generator` (M1) v0.2.0 | RUN `e1_version`; `bench/db/__init__.py:7`; `bench/generator/__init__.py:5` |

### 3.3 PostgreSQL configuration (recorded per run; identical in all 81 runs)

| Setting | Value | Source |
|---|---|---|
| `fsync`, `synchronous_commit`, `full_page_writes` | `on` (verified; the run aborts otherwise) | RUN `engine_settings.verified`; DEC Q6 |
| `max_parallel_workers_per_gather` | `0` (per session) | RUN `engine_settings.verified`; SPEC §2.2 |
| Transactions | autocommit; each update is its own committed statement; isolation `read committed` | RUN `engine_settings.autocommit`, `default_transaction_isolation`, `update_ack` |
| `shared_buffers` | `128MB` (server default, not tuned) | RUN `engine_settings.shared_buffers` |
| `effective_cache_size` | `4GB` (planner estimate only) | RUN `engine_settings.effective_cache_size`; SPEC §9 |
| `wal_sync_method` | `fdatasync` | RUN `engine_settings.wal_sync_method` |
| Autovacuum | `on`; naptime 1 min; `vacuum_scale_factor` 0.2; `vacuum_threshold` 50 (defaults, left active) | RUN `diagnostics_*.autovacuum_settings`; DES §9 |
| Plan caching | `plan_cache_mode = auto`; psycopg `prepare_threshold` 5, `prepared_max` 100 (defaults) | RUN `engine_settings`; DEC Q10 |
| Table | `id BIGINT PRIMARY KEY, doc JSONB NOT NULL`; no other index | `bench/db/postgres.py:90` |
| Server configuration files, Compose file, `.env`, volumes | Not modified; settings applied per session only | SPEC §2.2 (last paragraph) |

### 3.4 MongoDB configuration (recorded per run; identical in all 81 runs)

| Setting | Value | Source |
|---|---|---|
| Write concern | `{w: 1, j: true}` on the collection handle for loading and updates; effective concern verified | RUN `engine_settings.write_concern`, `dataset_validation.load.write_concern`; DEC Q6 |
| Operations | Single-document operations, no sessions or transactions | SPEC §2.2 |
| Collation | `simple` (default); no index with a non-simple collation | RUN `engine_settings.collation` |
| WiredTiger cache, maximum configured | 3,058,696,192 B (about 2.85 GiB; engine default, not tuned) | RUN `diagnostics_after_load.cache["maximum bytes configured"]` (identical ×81) |
| Indexes | default `_id_` only; `_id` stored as BSON Int64 | SPEC §1; `bench/db/loader.py:79`; DES §5 |

### 3.5 Durability equivalence (stated, not claimed identical)

Both engines acknowledge an update only after the WAL or journal flush: PostgreSQL `synchronous_commit=on`, MongoDB `j:true`. Group-commit behaviour differs between them.
*Evidence:* DES §9 ("Durability"); RUN `engine_settings.update_ack`.

---

## 4. Workload and measurement definitions

### 4.1 Dataset

| Fact | Evidence |
|---|---|
| Deterministic streaming generator (M1 v0.2.0), seed 42; the same data for both engines | SPEC §2.1; `config/generator.toml`; `docs/M1_generator.md` "Determinism" |
| **Size:** compact UTF-8 JSON bytes of the document body, document ID excluded; 1 KiB = 1,024 B; tolerance ±2 %. In practice every document is exact: 1,024 / 4,096 / 16,384 B, with min = max in all nine datasets. | `docs/M1_generator.md` "Definitions"; `results/datasets/*_n20000_seed42/manifest_20261204-1749*.json` `sizes_json_bytes` |
| BSON size is reported separately and is slightly larger. Mean BSON body size ranges from 1,032.7 B (1 KiB, d1) to 16,439.2 B (16 KiB, d5). | Same manifests, `sizes_bson_bytes` |
| **Depth:** object nesting levels; a flat document has depth 1; arrays of scalars add no depth. Validated for every document (0 depth failures). | `docs/M1_generator.md` "Definitions"; manifests `depth.failures` = 0 |
| **Layout:** each level k < d has `name, seq, active, tags[3], text, l{k+1}`. The deepest level holds `category, region, score, status, counter, text`. Padding text is split evenly across levels. | `docs/M1_generator.md` "Document layout" |
| **Updated fields lie at the deepest level**, so their path length grows with depth: `status`, `l2.l3.status`, `l2.l3.l4.l5.status`. This is part of the depth factor and must be stated in the paper. | `docs/M1_generator.md` (line 23–24, field table) |
| **Update operations:** `set_status` (five statuses of equal length: queued, active, review, closed, frozen); `set_counter` (six-digit integers 100001–999999, last four digits ≠ 0000); `increment_counter` (wraps and skips xx0000). All three are size-invariant by construction. | `docs/M1_generator.md` "Supported updates"; `config/generator.toml` |
| PostgreSQL update form: `UPDATE … SET doc = jsonb_set(doc, path, to_jsonb(value), false) WHERE id = …`. MongoDB uses `$set` for status and counter, and a pipeline `$set` with `$add`/`$cond` for the increment. Both run server-side. | `bench/db/updates.py:37–67`; SPEC §3.1 |
| The generator also defines a 200,000-document default and a manifest exists for one 200k dataset. **E1 used 20,000 documents only.** | `config/generator.toml` `default_count`; RUN `dataset.count` |

### 4.2 Workloads

| Workload | Reads : updates per block of 20 | Name in spec v1.3 | Name in results report / Section I | N (measured) | W (warm-up) |
|---|---|---|---|---|---|
| C | 20 : 0 (100 % reads) | read-only | read-only | 142,700 | 14,280 |
| B | 19 : 1 (95 % reads) | "read-heavy" | "read-mostly" | 122,760 | 12,280 |
| A | 10 : 10 (50 % reads) | "balanced" | "update-heavy" | 60,340 | 6,040 |

*Evidence:* SPEC §3.2 table; DES §1; RES section headings; `config/e1_calibration.json`; RUN `schedules.*.reads_per_block`, `updates_per_block`.

**Schedule:**
- Each operation is a pure function of (seed, workload, phase, index), seeded by BLAKE2b into `random.Random`. Python's `hash()` is not used. *Evidence:* SPEC §3.2; DES §2; RUN `schedules.*.seeding`.
- Document IDs are uniform over [0, 20,000). *Evidence:* SPEC §3.2; DES §2.
- Each block of 20 operations has the exact ratio, and update positions within a block are a seeded permutation. *Evidence:* SPEC §3.2; DES §2.
- Update type cycles `set_status → set_counter → increment_counter`. *Evidence:* SPEC §3.2; RUN `schedules.*.update_ops_cycle`.
- Warm-up and measured streams use different phase salts, so warm-up operations are never a prefix of, or repeated in, the measured stream. *Evidence:* SPEC §3.2, §4 step 7; DEC Q9 background.
- Both engines and all repetitions ran byte-identical schedules; the SHA-256 digests are recorded per run. *Evidence:* RUN `schedules.warmup.sha256`, `schedules.measure.sha256`; CAL "Checks per run".

**Operations timed:**
- Read: PostgreSQL `SELECT doc FROM <target> WHERE id = $1`, where `id` is not selected; MongoDB `find_one({_id: Int64(id)}, {_id: 0})`. Both return the document body only, without the lookup key. *Evidence:* SPEC §3.1; DES §5 table; RUN `engine_settings.read_statement`.
- Update: one of the three M1 update operations, server-side, single document. *Evidence:* SPEC §3.1.

### 4.3 Timing boundaries

| Fact | Evidence |
|---|---|
| All request objects are built before the loop. Each iteration does `t0 = perf_counter_ns(); call; t1 = perf_counter_ns()` and stores the latency in a preallocated int64 array. There is no validation, logging or result allocation inside the loop. | DEC Q8; DES §5 |
| **Included:** sending the request, server execution, commit (updates), receiving the result, and driver decoding (psycopg JSON loader; PyMongo BSON decoder) | SPEC §5 table |
| **Excluded:** generation, schedule evaluation, connection setup, verification, logging, loading, stabilization, warm-up | SPEC §5; Q9R ("Steps 1–4 and 6 are untimed") |
| Latency is therefore *client-observed* latency, including engine-specific decoding (JSON text vs. BSON) | SPEC §5 (last paragraph); DES §9 |

### 4.4 Metrics

| Metric | Definition | Evidence |
|---|---|---|
| Throughput | Completed measured operations / wall time of the measured loop (one worker, closed loop, so throughput ≈ 1/mean latency; not independent evidence). Sum of latencies reported separately. | RUN `statistics.throughput_definition`; SPEC §3.3 (last bullet); DEC Q8 |
| Latency | Per operation type (all, read, update, each update type): mean, SD, min, P50, P95, P99, max. Percentiles use `numpy.percentile`, linear method. P95 requires ≥ 200 operations and P99 ≥ 1,000; this threshold was met in every E1 group (0 "unavailable"). | SPEC §8; DES §5; RUN `statistics.latency.*` |
| Across repetitions (as reported) | Median of the three runs per cell and engine; range (max − min)/median; PG/Mongo ratio of medians; per-repetition ratios where direction differs | RES "How values are aggregated", "Repetition spread" |
| Measured durations | A 45.7–154.1 s; B 43.6–71.2 s; C 43.8–70.5 s. Overall 43.6–154.1 s; no run under 30 s. | RUN `statistics.wall_time_s`; RES "Limitations" |

### 4.5 Monitoring (untimed, separate process)

| Fact | Evidence |
|---|---|
| A 1 Hz monitor runs in a spawned process. It samples available memory, swap in/out, host CPU, client (runner) CPU as % of one core, disk read/write bytes, and database-container CPU and memory from cgroup v2. All samples are stored. | DEC Q7; DES §6; `resources.csv.gz` header; RUN `monitor` (interval 1.0, cgroup found, exit 0 ×162) |
| Per-run physical diagnostics are taken at four untimed points (after load, after warm-up, before measurement, after measurement). PostgreSQL: dead and live tuples, HOT updates, autovacuum counts, heap/TOAST/index sizes, checkpointer. MongoDB: WiredTiger checkpoints, cache and dirty bytes, history store, collection and storage sizes. | DES §8.4; RUN `diagnostics_*`, `physical_summary` |
| Database internals are **not** sampled inside the measured window; autovacuum overlap is inferred from the snapshots | DES §8.4 caveats |

---

## 5. Validation and run acceptance

### 5.1 Acceptance and validity rules

| Rule | Outcome if violated | Evidence |
|---|---|---|
| Count, ID set and content checksum match the generator before measurement | rejected | SPEC §11; DES §4 step 3 |
| Zero errors; every update matched exactly one document | rejected | SPEC §11; DES §4 step 9 |
| Sampled reads (every 100th) equal the generator content and contain no `_id` | rejected | SPEC §5; DES §5 |
| Final state equals a replay of the warm-up and measured updates | rejected | DES §4 step 9; Q9R step 6 |
| All session settings verified (`fsync`, `synchronous_commit`, `full_page_writes`, write concern) | abort/rejected | DEC Q6; SPEC §11 |
| Swap activity in the measured window; available memory < 1 GiB; no monitor samples | rejected | DEC Q7; DES §6 |
| Docker identity not positively established; Docker Desktop running; other engine's container running | abort | DEC Q1, Q2; SPEC §9 |
| Client CPU > 90 % in > 10 % of samples; too few samples; run < 30 s; attested (not verified) Docker Desktop check | flagged (reviewed, not rejected) | DEC Q3, Q7; DES §4 status definitions |

### 5.2 Outcome of the 162 measured runs

| Check | Result | Evidence |
|---|---|---|
| Status | 162 accepted; 0 flagged; 0 rejected; 0 aborted | RUN `status`; RES header |
| Failures and warnings | 0 in every run | RUN `failures`, `warnings`, `validity.invalid_reasons`, `validity.warnings` |
| Dataset validation before measurement | passed ×162 | RUN `dataset_validation.passed` |
| Post-run checks (final state, sampled reads, updates, idle transaction) | passed ×162. 302–1,427 sampled reads per run. | RUN `post_checks` |
| Swap in/out during the measured window | 0 B in all runs | RUN `validity.swap_in_bytes`, `swap_out_bytes` |
| Minimum available memory | ≥ 4.75 GiB in every run (threshold 1 GiB) | RUN `validity.min_available_bytes` (min over runs) |
| Client CPU > 90 % share | 0.0 in all runs | RUN `validity.client_cpu_high_share`; RES |
| Monitor samples | 44–154 per run; cgroup found; exit code 0 | RUN `validity.samples`, `monitor` |
| Docker Desktop | verified closed ×162 | RUN `docker_desktop.status` |
| Raw-folder integrity | all 162 `SHA256SUMS` verify | RES header |
| PostgreSQL autovacuum overlapping the measured phase | 8 of 81 runs, all at 1 KiB, workload A (d1: reps 1–3; d3: reps 1–3; d5: reps 1–2). 0 runs overlapped the warm-up. Recorded, not suppressed. | RUN `physical_summary.autovacuum.overlapped_measurement`/`overlapped_warmup`; RES "Validity and background activity" |
| MongoDB WiredTiger checkpoints during the measured phase | 1 checkpoint in 76 runs, 2 in 5 runs; 1 during the warm-up in 4 runs | RUN `physical_summary.checkpoints_during_*`; RES |

### 5.3 Rejected, flagged and quarantined records

- **Measured E1 runs:** none were rejected or flagged. *Evidence:* RES header.
- **Calibration runs:** all 6 were flagged for short duration, as expected, and are not experimental results. *Evidence:* CAL "Runs".
- **Quarantined records:** two `raw` runs from 2026-12-05 (made by a mutation test with a disabled gate, using `restore` mode and fixture approvals) and one aborted validation record, `results/e1/validation/20261205T232709_validation_s1kb_d1_C_r1_postgres` (`status: aborted`, `warmup_mode: restore`). They are **invalid for research analysis** and must not be cited as E1 data. *Evidence:* `incidents/20261205T2127Z_e1_gate_mutation/QUARANTINE.md`; Q9R "Evidence limits".

### 5.4 Cells with repetition variability above 10 % (investigation, 2026-12-06)

**Variability measure.** For each cell and engine: throughput range = (max − min) / median of the three repetitions. This is the measure RES uses; it is not the spec's CV. Seven of the 27 cells exceed 10 % in at least one engine. *Evidence:* RES "Repetition spread"; recomputed read-only from RUN `statistics.throughput_ops_s` (same seven cells).

**What was examined.** Everything below was read-only analysis of the existing records; no run was repeated and no new measurement was made.
- **Run records** (`run.json`): status, throughput, latency percentiles, autovacuum overlap, PostgreSQL checkpointer counters, MongoDB checkpoints, cache bytes, validity fields, container transitions.
- **Resource samples** (`resources.csv.gz`) within the measured window: host CPU, database-container CPU, disk-write rate, minimum available memory.
- **Per-operation latencies** (`latencies.csv.gz`, measured phase): median per tenth of the run, and a rolling median of 200 consecutive updates. The timestamps used to locate events are approximate: the start of the measured window plus the cumulative latency.
- **Run order:** position in `plan_seed42.json`.

#### 5.4.1 Per-cell findings

Throughput is in ops/s for repetitions 1 / 2 / 3. † marks a PostgreSQL run whose measured phase overlapped autovacuum.

| Cell | Range PG / Mongo | PostgreSQL throughput | MongoDB throughput | What the records show |
|---|---|---|---|---|
| 1 KiB d1 A | 54.8 % / 17.3 % | 1,317† / 1,288† / 610† | 1,035 / 1,032 / 857 | The slow runs (PG r3, Mongo r3) show an elevated-update-latency episode starting part-way through: PG from about +16 s of 99 s, Mongo from about +33 s of 70 s. Read P50 changed little (PG 0.34 → 0.39 ms). Autovacuum overlapped **all three** PG repetitions, fast and slow alike. One MongoDB checkpoint in every run. |
| 1 KiB d5 A | 17.9 % / 24.0 % | 1,079† / 1,187† / 994 | 950 / 973 / 745 | Episodes in PG r3 (from about +43 s of 61 s) and Mongo r3 (from about +22 s of 81 s). The slowest PG run (r3) had **no** autovacuum overlap; the two overlapping runs were faster. |
| 4 KiB d1 A | 49.9 % / 40.8 % | 1,212 / 1,190 / 619 | 698 / 918 / 633 | PG r3 is elevated from the start of the measured phase (99 % of it); its update P50 was 2.66 ms against 1.20 ms in r1 and r2. Mongo r1 (31 %) and r3 (58 %) had episodes; Mongo r2 did not. No autovacuum overlap; no PG checkpoint during measurement. |
| 16 KiB d1 A | 42.9 % / 24.0 % | 610 / 872 / 613 | 676 / 858 / 759 | Episodes in every PG run (31 % / 20 % / 74 % of the measured phase) and in Mongo r1 (30 %) and r3 (13 %). The fastest repetition in each engine had the smallest or no elevated share. No autovacuum overlap. A requested PG checkpoint occurred during the measured phase in all three PG runs, fast and slow alike. |
| 16 KiB d1 C | 0.6 % / 14.1 % | 2,652 / 2,636 / 2,640 | 2,126 / 2,126 / 2,424 | Read-only, so no updates are involved. Mongo r3 was **faster**: read P50 was 0.39 ms against 0.46 ms in r1 and r2, uniformly through the whole measured phase and already in its warm-up (0.40 ms). One checkpoint and the same cache size (341 MiB) in all three Mongo runs. No recorded diagnostic differs between Mongo r3 and r1/r2. |
| 16 KiB d3 A | 3.4 % / 24.3 % | 393 / 405 / 392 | 424 / 404 / 507 | Both engines are elevated for most of every run (PG 87–100 %, Mongo 89 / 93 / 65 %). The faster Mongo r3 had the smallest elevated share. PG is consistently slow, with update P99 of 11–35 ms. Two MongoDB checkpoints per run; a requested PG checkpoint in every PG run. |
| 16 KiB d5 A | 12.4 % / 11.5 % | 723 / 798 / 708 | 825 / 735 / 784 | Short episodes near the end of PG runs (17 / 18 / 38 %) and in Mongo r2 (11 %) and r3 (12 %). A requested PG checkpoint occurred during the measured phase in all three PG runs. |

*Evidence:* RUN `statistics`, `physical_summary`, `diagnostics_before`/`diagnostics_after.checkpointer`, `containers.transitions`; `resources.csv.gz`; `latencies.csv.gz`. All values were recomputed read-only on 2026-12-06.

#### 5.4.2 Patterns across the records

These are observations only. None of them establishes a cause.

1. **Two-level update latency.** In the affected runs, the rolling median update latency moves from about 1.1–1.5 ms to about 2.5–3.0 ms and usually stays elevated until the run ends. Read latency changes much less. The throughput of a run follows the share of its measured phase spent at the elevated level.
2. **Not limited to the seven cells.** An episode (rolling median above 2 ms for more than 5 % of the measured phase) occurs in **25 of the 108 runs with updates**:
   - by engine and workload: 12 PostgreSQL A, 11 MongoDB A, 2 PostgreSQL B (each at the 5 % threshold);
   - by size, among workload-A runs: 16 at 16 KiB, 3 at 4 KiB, 4 at 1 KiB.
3. **Both engines, clustered in time.** The episodes occur in both engines and fall in blocks of consecutive plan positions that span both engines' runs: positions 5–13, 19–24, 44–48, 113–114 and 121–126. Between these blocks, runs of the same cells and engines show no episode.
4. **Background-activity diagnostics do not separate fast and slow repetitions:**
   - Autovacuum overlapped both fast and slow PG runs (1 KiB d1 A) and was absent from slow ones (1 KiB d5 A r3, 4 KiB d1 A r3).
   - Requested PG checkpoints occurred in all nine PG 16 KiB A runs, fast and slow, and in no other PG run.
   - MongoDB checkpoint counts are the same (1 or 2) in fast and slow repetitions of each cell.
5. **No resource-validity problem.** In all runs of these cells:
   - swap was 0 B;
   - minimum available memory was ≥ 4.78 GiB;
   - host CPU averaged 2–10 % and client-CPU saturation was 0.

   During elevated episodes the disk-write rate and the container CPU rate fall, in proportion to the lower operation rate.
6. **Container restarts and order.** PG r3 and Mongo r2 follow a run of the same engine without a container restart. PG r3 is the slowest PG repetition in 1 KiB d1 A, 1 KiB d5 A and 4 KiB d1 A, but Mongo r2 is never the slowest Mongo repetition. With n = 3, this co-occurrence cannot be separated from chance, and it is not offered as an explanation.

#### 5.4.3 Status of the investigation (stated honestly)

| Item | Status |
|---|---|
| Cause of the variability | **Not established.** The existing records locate it, mainly to episodes of elevated update latency in workload A and one whole-run read-latency shift in MongoDB (16 KiB d1 C). They do not identify a mechanism. |
| Instrumentation gaps | The commit/flush path is not instrumented: there is no per-operation WAL-flush or journal-flush timing and no host or Windows-side disk-latency record. Database internals are not sampled inside the measured window (DES §8.4). Host power and thermal state are not recorded (U3). A shared host-level factor can therefore be neither confirmed nor excluded. |
| Variability resolved? | **No.** No additional repetitions or control runs were made. All affected runs are `accepted` under the approved validity rules and are kept; none was removed or replaced. |
| Consequence for reporting | Report these cells with all three per-repetition values. The 5 workload-A cells whose faster engine differs between repetitions are inconclusive about which engine is faster (RES "Interpretation"). The median and range describe the observed spread; they are not inferential. |

*Evidence:* RES "Repetition spread", "Variability in workload A"; this section's analysis of RUN, `resources.csv.gz` and `latencies.csv.gz`.

---

## 6. Limitations and unresolved issues

### 6.1 Limitations to state in Section III

| # | Limitation | Evidence |
|---|---|---|
| L1 | Only primary-key point reads and updates; no secondary indexes, so **no indexing-strategy results** (RQ2 unanswered) | SPEC §1; Q9R "Scope"; Section I §F |
| L2 | **No insertion measurement** (the insertion part of RQ1 is for E3); loading time is untimed preparation | SPEC §1, §7; Q9R |
| L3 | 20,000 documents per target, which fits in memory for both engines: results describe the in-memory, warm-cache regime. At 16 KiB the PostgreSQL relation (about 199 MiB after load) exceeds the default `shared_buffers` (128 MB). All datasets are below the WiredTiger cache (about 2.85 GiB). | SPEC §14; Q9R "Cache state"; RUN `diagnostics_after_load` sizes (PG 23–27 / 61 / 199 MiB; MongoDB storage + index 11.1–11.4 / 46.0–47.2 / 181.7–199.7 MiB for 1 / 4 / 16 KiB) |
| L4 | Engine cache settings are defaults and not equivalent; documented, not equalized. The OS page cache is not dropped between runs. | SPEC §2.2, §4.1 (last paragraph), §14 |
| L5 | Warm-up updates remain in the measured starting state (W/2 in A, W/20 in B), identically for both engines; the measured phase is not a steady state | Q9R "Warm-up churn remains"; DES §8.5 limitation 4 |
| L6 | The Q9 choice rests on mechanisms and on PostgreSQL 16.15 evidence only; restore vs. reload bias on PostgreSQL 19 and MongoDB 8.0 is unmeasured | Q9R "Evidence limits"; SPEC §14 |
| L7 | Single client worker and one connection; no concurrency effects | SPEC §14; DES §9 |
| L8 | Client-observed latency includes engine-specific decoding (JSON text in psycopg vs. BSON in PyMongo) and Docker networking via `127.0.0.1` | SPEC §5; DES §9 |
| L9 | WSL2 virtualization and the virtual-disk flush behaviour affect absolute commit costs for both engines; no bare-metal equivalence is claimed | SPEC §9 (threats); RUN `environment.note` |
| L10 | psycopg server-side prepared statements after 5 executions; PyMongo has no equivalent | DEC Q10; DES §9 |
| L11 | Durability settings are comparable but not identical in mechanism (group commit differs) | DES §9 |
| L12 | Calibration on 4 KiB / depth 3 only, one short run per engine per workload; other cells ran longer or shorter (43.6–154.1 s) | CAL "Notes"; RES "Limitations" |
| L13 | Three repetitions only: median and range are used descriptively, with no significance claims. 7 cells exceed a 10 % throughput range: 6 in workload A, up to 54.8 % PostgreSQL and 40.8 % MongoDB, plus 16 KiB d1 C for MongoDB at 14.1 %. 5 workload-A cells are inconclusive about which engine is faster. The variability is located (episodes of elevated update latency in both engines, clustered in time), but its **cause is not established** and it was not resolved by further runs. | RES "Repetition spread", "Interpretation", "Variability in workload A"; §5.4 |
| L16 | The spec's across-repetition statistics (mean, SD, 95 % t-interval, CV with a 10 % investigation trigger) were not used. The median and range replace them by the author's decision, and this deviation must be disclosed. | SPEC §8; §2.6; §5.4 |
| L17 | The commit/flush path and host-level disk latency are not instrumented, so episodes of elevated update latency cannot be attributed to an engine-internal or a host-level mechanism | §5.4.3; DES §8.4 |
| L14 | Autovacuum is left on and overlapped 8 PostgreSQL measured phases, all at 1 KiB, workload A | RES; RUN |
| L15 | Single host (laptop); thermal and power state not recorded (see U3) | SPEC §9; RUN (no such field) |

### 6.2 Unresolved issues and contradictions found

| # | Issue | Details | Evidence | Suggested handling |
|---|---|---|---|---|
| U1 | **Spec v1.3 status text is stale** | Its header, §14 and §15 say "No performance results exist", "No calibration has been run" and "Q9 open". These are superseded by the Q9 resolution (2026-12-06 00:49), the calibration approval (01:16:59) and the 162 measured runs (05:52–10:11). No spec v1.4 was issued. | SPEC lines 2, 6–7, 384–386, 402–404; Q9R; CAL; RES | Cite the spec for design clauses only, and the decision records and reports for execution status |
| U2 | **Design document status is stale** | DES says "There are no E1 performance results. Calibration has not been run". DES §8.4 says the integration tests have not run on PostgreSQL 19 or MongoDB 8.0. The 162 runs themselves record the §8.4 diagnostics on PostgreSQL 19.0 and MongoDB 8.0.18. | DES lines 7–8, 351–353; RUN | Do not cite these status lines |
| U3 | **Power and thermal state not recorded** | SPEC §9 lists "AC power and high-performance power plan required, recorded", but no run record contains a power or thermal field | SPEC lines 311–312; RUN (field absent) | State it as unrecorded; do not claim AC power or a power plan |
| U4 | **Data-to-cache ratio not recorded per run** | SPEC §8 requires it per run; no such field exists. The inputs (relation and storage sizes, `shared_buffers`, WiredTiger cache maximum) are recorded, so it is derivable. | SPEC line 281; RUN | Derive it if reported, labelled as derived |
| U5 | **Across-repetition statistics differ from spec §8.** *Decided 2026-12-06; variability cause still open.* | SPEC §8 asks for mean, SD, 95 % t-interval and CV, with CV > 10 % triggering investigation. The author decided that the median and range (min–max) are the primary descriptive statistics, with no significance claims. The 7 cells above 10 % were investigated read-only (§5.4): the variability is located but its cause is not established, and no further repetitions were run. The decision is recorded only in this sheet, not in a repository decision record. | SPEC lines 276–277; RES lines 19, 63–97; §2.6; §5.4 | Disclose the deviation and the unresolved cause in Section III; report per-repetition values for the affected cells |
| U6 | **Spec §12 mini-pilot only partly executed** | §12 envisaged E1, E2 and E3 parts and three repetitions with CV and a go/no-go. What was executed is the Q3 calibration: E1 only, one run per engine per workload. No go/no-go record for a "full pilot" was found. | SPEC §12; CAL | Describe only the executed calibration; do not mention a mini-pilot of E2/E3 |
| U7 | **Workload naming inconsistent** | Spec: B "read-heavy", A "balanced". Results report and Section I: B "read-mostly" (95 %), A "update-heavy" (50 % reads). | SPEC §3.2; RES headings; `01_introduction.md` §F | Use the Section I terms consistently and always give the ratio |
| U8 | **Dataset scale labelled "pilot" in spec** | SPEC §2.1 calls 20,000 documents the pilot and allows larger datasets after a resource check. E1 was executed only at 20,000. | SPEC §2.1; RUN | State 20,000 plainly; do not imply larger-scale results |
| U9 | **Calibration and measured runs used different commits** | Calibration ran at `7352c90`; the measured runs at `bc34826`, which only fixed the MongoDB 8.0 checkpoint-counter diagnostic. The calibration runs keep `null` MongoDB checkpoint counts. Timing, checks and N/W are unaffected according to CAL. | CAL "Recording gap"; RUN `environment.git.commit` | Disclose briefly if commit provenance is mentioned |
| U10 | **Host hardware facts not in run records** | Host RAM (16 GiB installed, 13.86 GiB usable), Windows build, WSL version and laptop model come from a read-only query on 2026-12-06, not from the E1 records. The records hold only the 6.70 GiB visible to WSL2. | §3.1 above | Distinguish clearly: "host with 16 GiB RAM; 6.70 GiB available to the WSL2 VM" |
| U11 | **Imported text still calls `restore` the primary protocol** | DES and the implementation document (R2b) originally called `restore` "the approved primary protocol". DEC explicitly supersedes this. | DEC "Note on the imported text" | Use `reload` only |

**Q9:** resolved (`reload`, approved). The statistical procedure (U5) is decided: median and range, descriptive only. No open methodological decision blocks the description of E1. What remains open is not a decision but a limitation: the **cause of the repetition variability** in the seven cells (§5.4.3, L13, L17).

---

## 7. Source file index

| File | Used for |
|---|---|
| `results/e1/raw/*/run.json` (162) | Versions, settings, environment, counts, validity, checks, diagnostics |
| `results/e1/raw/*/resources.csv.gz`, `latencies.csv.gz` | Monitor columns; per-operation latency format (phase, op_index, kind, update_op, doc_id, value, latency_ns, matched) |
| `results/e1/plans/plan_seed42.json` | Cell order, engine order, run order |
| `results/e1/summary/e1_runs_summary.csv` | Per-run summary (162 rows) |
| `results/e1/figures/README.md` | Aggregation definitions for the figures |
| `docs/M3_E1_results_report.md` | Outcome, aggregation method, spread, background activity |
| `docs/M3_E1_calibration_report.md`, `config/e1_calibration.json` | Calibration procedure, rates, N/W, approval |
| `docs/decisions/M3_E1_Q9_resolution.md`, `config/e1_q9_resolution.json` | Q9 decision, protocol, limitations, gate |
| `docs/decisions/M3_E1_decisions_Q1-Q10.md` | Q1–Q10, implementation conformance |
| `docs/M3_spec_v1.3.md` | Design clauses (§1–§14) |
| `docs/M3_E1_design.md` | Protocol detail, timing, monitoring, diagnostics, threats |
| `docs/M1_generator.md`, `config/generator.toml`, `results/datasets/*_n20000_seed42/manifest_20261204-1749*.json` | Dataset definitions, sizes, depth, updates |
| `docker/compose.yaml` | Images, ports, absence of resource limits |
| `bench/db/postgres.py:90`, `bench/db/updates.py:37–67`, `bench/db/loader.py:79` | Table definition, update statements, ID storage |
| `incidents/20261205T2127Z_e1_gate_mutation/QUARANTINE.md` | Excluded records |

## Addendum (Step 5, 2026-12-12): III-A, III-D, III-J, III-K

| Text | Source |
|---|---|
| Generator fields per level; deepest level adds category/region/score/status/counter | DECISIONS D-42 (generator walk); `bench/generator/builder.py` |
| Depth 1: 1 object, 10 keys, 12 scalars; depth 3: 3, 22, 26; depth 5: 5, 34, 40 | D-42, D-46 |
| Padding split equally over `text` fields from a fixed word corpus; 846 B (1 KiB d1), 16,206 B (16 KiB d1), five ≈ 3.2 KB (16 KiB d5) | D-42 |
| `category` 1,000 values, `region` 20 values, balanced | `bench/generator/config.py` (`category_cardinality`, `region_cardinality`); `validate.py` balance checks |
| `track_wal_io_timing` on for E2/E3 only; overhead vs E2's own baselines | D-05, D-20; reset confirmed in D-48 |
| `/proc/diskstats` 1 s sampling; WAL/journal counters | D-05, D-06 |
| E2 datasets; 200k addition; > `shared_buffers` | D-09, D-27 |
| Index DDL: `#>>` path text, `COLLATE "C"`; GIN `jsonb_path_ops`; Mongo key patterns | RAW-E2 `run.json` `index_build.ddl` / `keys` |
| Build settings: `maintenance_work_mem` 64MB, `max_parallel_maintenance_workers` 2; Mongo `maxIndexBuildMemoryUsageMegabytes` 200 | RAW-E2 `index_build.settings` |
| Q1/Q2 selectivity 0.1 % / 0.005 %; 100 parameters each; id + full document; `ORDER BY id` / `sort({_id: 1})` | D-11, D-27, D-31; `bench/e2e3/sessions.py` (`query_request`, `run_query`); RAW-E2 `query_examples` |
| Containment form for PG-GIN | RAW-E2 `query_examples` (PC: `doc @> %s::jsonb`) |
| First measured round checked against expected ids | `bench/e2e3/runs.py` (`keep_ids=first_round`, `query_ids_wrong`) |
| Plans: 200 per run; PG custom + generic; Mongo `executionStats`; assertion; never forced | D-04, D-26, D-31; `runs.py` |
| Baseline plan shapes: PG Seq Scan + Sort; Mongo `_id_` walk, no SORT | D-26, D-31 |
| Run sequence; ANALYZE untimed after CREATE INDEX | `runs.py` `execute_e2_run`; RAW-E2 `index_build.analyze_s` separate from `build_s` |
| Warm-up: 1 round (indexed), 10 per kind (baselines); 20 / 2 measured rounds; Q1 then Q2 per round | `bench/e2e3/design.py` (`WARMUP_ROUNDS`, `BASELINE_WARMUP_QUERIES`, `INDEXED_ROUNDS`, `BASELINE_ROUNDS`); `runs.py` (`meas_specs`) |
| 500 warm-up + 5,000 measured updates | `design.py` (`UPDATE_WARMUP`, `UPDATE_MEASURED`); D-13 |
| 182 runs; repetition-major, seed 42 + rep, engine order alternating | D-25, D-34; `design.e2_plan` |
| E2 11 Dec 2026 15:37–19:28; commit `bd4124a` | RAW-E2 `started_at`; `code.commit` (all 182 runs) |
| Window definition (orders 29–79; > 1.35 × typical; none outside) | D-40, D-44 |
| E3 methods, per-batch commit / `{w: 1, j: true}`; factors; index created on empty target | D-15, D-16; `runs.py` `execute_e3_run` |
| E3 run order repetition-major, own shuffle (seed 42 + 1000 + rep) | `design.e3_plan` |
| Calibration 0.32–8.06 s; count = 20,000 × 10 / t × 1.2 rounded up to 10,000 | D-33; `design.window_count` |
| 15 of 18 groups differ | D-43 |
| 10 s target not a validity criterion | D-49; `runs.py` (short window is a warning, not a failure) |
| Timer encloses serialization + write per batch; insertion time = sum of batch times; MB/s on compact JSON bytes | D-15, D-17; `runs.py` (`statistics.definition`) |
| Post-insert id and content validation; storage; target dropped | `runs.py`; D-29 |
| First pass 151 runs, stopped by > 5 % rule; settle wait (< 50 MiB, no swap-out over two 5 s samples, ≤ 60 s); one retry | D-24, D-35, D-36, D-37, D-38 |
| E3 11–12 Dec 2026; commits `bd4124a` (first pass) and `b523731` (continuation). Runs after the restart record `830b80c`, which differs from `b523731` only in documentation (`git diff b523731 830b80c -- bench tests scripts` is empty) | RAW-E3 `code.commit`; D-47 |
