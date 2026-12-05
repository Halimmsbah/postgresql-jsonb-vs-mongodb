# M3 — Experiment E1: design of the implementation

Package: `bench/e1/` (v0.1.0). Spec: M3 v1.2 with decisions D1–D6 and the E1 decisions Q1–Q10.
M1 (`bench/generator`) and M2 (`bench/db`) are reused. M2 has only small opt-in changes, listed in
`docs/M3_E1_implementation.md`.

**Status.** This file describes code and one diagnostic experiment. There are **no E1
performance results**. Calibration has not been run or approved. No measured run exists.

## 1. Experimental unit

One *run* is one engine × one configuration (size 1/4/16 KiB × depth 1/3/5, 20,000 documents) ×
one workload × one repetition. Workloads are:

| Workload | Reads : updates per block of 20 |
|---|---|
| C | 20 : 0 |
| B | 19 : 1 |
| A | 10 : 10 |

A *cell* is one configuration × workload. There are 27 cells, 3 repetitions and 2 engines, so
162 runs.

| Rep | Engine order |
|---|---|
| 1 | PostgreSQL → MongoDB |
| 2 | MongoDB → PostgreSQL |
| 3 | PostgreSQL → MongoDB |

This is a three-repetition counterbalanced alternating order, not a strict ABBA design (Q4).
Cell order is a BLAKE2b-seeded Fisher–Yates shuffle. `python -m bench.e1 plan --plan-seed S`
writes it once to `results/e1/plans/` and never overwrites it.

## 2. Schedules (Q9)

`bench/e1/schedule.py`. Each operation `i` is a pure function of (dataset seed, workload, phase,
`i`). Every random draw comes from `random.Random` seeded by a BLAKE2b digest of these values.
Python's `hash()` is never used, and a test checks that the digest is the same under three
`PYTHONHASHSEED` values. The schedule has no engine parameter, so both engines, all three
repetitions and both warm-up modes run byte-identical operation lists. Each run records the
SHA-256 of the warm-up list and of the measured list.

* **Blocks.** Each block of 20 has exactly the workload ratio. Update positions inside a block
  come from a seeded shuffle.
* **Document ids.** Ids are uniform over `[0, count)`.
* **Update types.** Updates cycle `set_status → set_counter → increment_counter` over the run's
  update sequence. Values come from the M1 domains, the same ones used by `apply_update`.
* **Warm-up and measured streams.** These are separate streams with different phase labels, so
  warm-up operations are never a prefix of the measured schedule.
* **Counts.** N_w and W must be positive multiples of 20, with W = max(1000, ⌈N_w/10⌉) rounded up
  to a multiple of 20 (Q3).

## 3. Calibration (Q3)

`bench/e1/planning.py`. `calibrate` runs both engines on 4 KiB / depth 3 / 20,000 documents for
one workload, with a provisional N. It then computes:

* N_w = ⌈60 × slower-engine rate × 1.10⌉, rounded up to a multiple of 20. The product is rounded
  to 6 decimals first, so floating-point noise cannot add a block.
* W from N_w, as in §2.

These values go to `config/e1_calibration.json` and are **not approved**. `approve-calibration
--by NAME` approves all three workloads at once and stores a SHA-256 of the approved content.
`run` and `run-cell` accept N and W only from an approved, unmodified file; there is no `--n` on
the command line. Any later calibration clears the approval. Runs shorter than 30 s are flagged.
Calibration runs are written under `results/e1/calibration/` and are not experimental results.

## 4. Run protocol

`orchestrate.execute_run`. Nothing outside the two loops is timed.

1. **Environment** (§7): Docker identity, Docker Desktop closed, container switch,
   available memory ≥ 1 GiB.
2. **Load.** Reset and reload `e1test_s{size}kb_d{depth}` with the M2 loader. MongoDB uses
   explicit `{w:1, j:true}` for E1 loading and updates. This is recorded in the load metadata.
   Historical M2 metadata is unchanged (Q6).
3. **Validation.** Check the metadata, the id set, and that the full logical content equals the
   generator output (M2 equivalence checks).
4. **Stabilization (Q5).**
   * PostgreSQL: `VACUUM (ANALYZE)` then `CHECKPOINT`.
   * MongoDB: the 8.0 `fsync` command. The MongoDB 8.0 documentation describes it as flushing
     pending writes to disk and does not promise a checkpoint, so the WiredTiger checkpoint
     counter is recorded before and after.
   * Errors propagate and abort the run. They are never ignored.
   * Physical diagnostics point 1 (`diagnostics_after_load`, §8.4).
5. **Monitoring.** A 1 Hz resource monitor starts in a separate *spawned* process (§6).
6. **Warm-up.** W operations from the warm-up stream: its own BLAKE2b phase salt
   (`"warmup"`), the same workload mix and read/update ratio as the measured stream (A 50/50,
   B 95/5, C 100/0). It runs on the session opened after the reload, which the measured phase
   also uses. Warm-up operations are timed only to detect errors; they are excluded from the
   statistics. The run records the warm-up's operation, read and update counts and its update
   checks. Then diagnostics point 2 (`diagnostics_after_warmup`).
7. **Warm-up state handling.** `--warmup-mode` must be given; there is no default (§5). Q9 is
   resolved as **`reload`** (2026-12-06, `docs/decisions/M3_E1_Q9_resolution.md`), and measured
   runs accept only that mode (§8):
   * `reload`: the reset is steps 2–4 above (reset and reload, validation, stabilization), done
     **before** the warm-up. After the warm-up nothing is reset: no reload, `VACUUM`,
     `CHECKPOINT`, `fsync` or reconnect. The measured phase starts immediately on the same
     session, from the deterministic post-warm-up state (generator output plus the warm-up's
     updates). The run records the expected number of documents the warm-up touched and the
     SHA-256 of their expected state. Diagnostics point 2 is also point 3 (`diagnostics_before`):
     no work is done between them.
   * `restore` (kept in code; refused for measured runs by the Q9 gate): untimed
     `set_status`/`set_counter` writes put the generator values back in every field the warm-up
     changed, full content must then equal the generator output, then diagnostics point 3.
8. **Measured phase.** N operations from the measured stream, on the same session, then
   diagnostics point 4 (`diagnostics_after`) and the `physical_summary` (§8.4).
9. **Post-run checks.** There must be:
   * zero errors;
   * exactly one matched document per update;
   * a correct value for every 100th read (canonical content);
   * a final state equal to a replay on the generator, document by document, for status and
     counter, plus a logical checksum. In `reload` mode the replay covers the warm-up **and**
     the measured schedule, because the warm-up's updates persist; in `restore` mode it covers
     the measured schedule only;
   * no open transaction.
10. **Validity and output.** Check validity (§6) and duration, compute statistics, and write the
    raw folder.

**Status.**
* `accepted`: every check passed with no warnings.
* `flagged`: passed with warnings only, such as client CPU, a short run, an attested Docker
  Desktop check or no container cgroup.
* `rejected`: a check or the validity rule failed.
* `aborted`: the run stopped before the measured phase finished.

Every outcome, including aborts, is written as an immutable folder:
* `run.json`
* `latencies.csv.gz` (all operations, both phases, deterministic gzip)
* `resources.csv.gz`
* `SHA256SUMS`

Folders are written as `.partial` and renamed when complete, and the files are read-only.

## 5. Timing (Q8) and sessions (Q6, Q10)

`runner.run_phase`:
* All request objects (SQL text and parameters, or the Mongo filter and update) are built
  **before** the loop.
* Each loop iteration is `t0 = perf_counter_ns(); r = call(req); t1 = perf_counter_ns()`, and the
  latency goes into a preallocated `int64` array. The match count goes into an `int16` array, and
  every 100th read result is kept by reference. There is no validation, logging or allocation of
  results beyond this inside the loop.
* Throughput = N / (wall time of the measured loop). The wall time and the sum of latencies are
  reported separately.

Statistics (`stats.py`) use `numpy.percentile(method="linear")`. P95 needs ≥ 200 operations in
the group and P99 needs ≥ 1000; otherwise the value is `"unavailable"`. Groups are all
operations, reads, updates and each update type.

**What a timed read returns (both engines: the document body only).**

| | PostgreSQL | MongoDB |
|---|---|---|
| Request | `SELECT doc FROM <t> WHERE id = $1` | `find_one({_id: Int64(id)}, {_id: 0})` |
| Lookup | primary key `id` (B-tree) | primary key `_id` (`_id_` index) |
| Returned | one value: the `doc` column. `id` is **not** selected | one document **without** `_id` (projection `{_id: 0}`) |
| Content | exactly the generated body: the keys and values of `make_doc(id)`, with status/counter as left by earlier updates | same |
| Wire format / decoding | JSONB sent as JSON text, decoded by psycopg's JSON loader | BSON, decoded by PyMongo's BSON decoder |
| Key order | normalised by `jsonb` | insertion order (generator order) |

Neither engine returns its lookup key, so both decode the same logical payload. An earlier
version returned `_id` from MongoDB; this was corrected after review. Sampled-read verification
rejects any payload that contains `_id`. It also requires the canonical content to equal the
generator document for the requested id. The stable fields are seeded per id, so this also
confirms the right document was served. The remaining difference is the wire encoding and decoder
(JSON text versus BSON). It is inherent to the engines and stays inside the client-observed
latency (§9).

**PostgreSQL session.**
* Autocommit.
* `max_parallel_workers_per_gather = 0`.
* `synchronous_commit`, `fsync` and `full_page_writes` must be `on`; otherwise the run aborts.
* Reads: `SELECT doc … WHERE id = %s`. Updates: the M2 `jsonb_set` statements with literal
  paths (D3).
* psycopg auto-prepare stays at its defaults. `prepare_threshold` and `prepared_max` are
  recorded (Q10).

**MongoDB session.**
* The collection has explicit `WriteConcern(w=1, j=True)`, and the effective concern is
  verified.
* Collection and index collations must be simple.
* Reads use `find_one({_id: Int64(id)}, {_id: 0})`. The projection is a module constant
  (`MONGO_READ_PROJECTION`), so nothing is built inside the loop. Updates use the M2 pipeline
  updates, and the session checks `acknowledged` and `matched_count`.

## 6. Resources and validity (Q7)

The monitor samples once per second:
* host available memory and swap in/out;
* runner process CPU as % of **one core** (psutil, `cpu_percent(None)`);
* runner RSS;
* database-container CPU time and memory from cgroup v2 (`system.slice/docker-<id>.scope` or
  `docker/<id>`).

Baseline and after samples are also kept.

| Condition | Effect |
|---|---|
| Swap activity during the measured window | Invalid (`rejected`) |
| Available memory < 1 GiB | Invalid (`rejected`) |
| No samples | Invalid (`rejected`) |
| Client CPU > 90 % in more than 10 % of samples | Warning (`flagged`), not a rejection |
| Too few samples | Warning (`flagged`) |

All samples are stored.

## 7. Container management and Docker safety (Q1, Q2)

`environment.py`:

* **Identity.** Before any action, the environment must be positively identified:
  * `DOCKER_HOST` is unset or a local unix socket, and `DOCKER_CONTEXT` is unset or `default`.
  * The engine is not a Docker Desktop engine.
  * `docker/compose.yaml` declares the expected project name, container names and images.
  * For each container: the name, the compose project/service labels, the image, the named
    volume (mounted and existing) and the compose file label all match.

  Any mismatch aborts the run.
* **Allowed actions.** The only mutating commands are
  `docker compose --env-file .env -f docker/compose.yaml -p dbresearch {start|stop} {postgres|mongo}`.
  Other verbs or services raise an error, and a test scans the package for `down`, `rm`, `prune`,
  `rmi`, `kill` and `volume rm`. Every transition is logged in the run record.
* **Engine switch.** The other engine is stopped, the selected engine is started and must pass a
  readiness check (a driver connection: `SELECT 1` for PostgreSQL, an authenticated `ping` for MongoDB), and exclusivity is re-checked.
  `--no-manage-containers` only verifies that exactly the selected engine is running.
* **Docker Desktop.** `/mnt/c/Windows/System32/tasklist.exe` via WSL interop. If Docker Desktop
  is running, the run aborts. If interop is unavailable, the run aborts unless the operator
  passes `--attest-docker-desktop-closed`. The status is then `attested`, never `verified`, and
  the run is flagged.

## 8. Q9 — does the logical restoration bias the comparison?

**Status.** Q9 is **resolved as `reload`** (approved 2026-12-06; decision record
`docs/decisions/M3_E1_Q9_resolution.md`, registered in `config/e1_q9_resolution.json`). The
protocol for every measured run, both engines and all workloads including C, is:

> reload → validate → stabilize → full workload-matched warm-up → measured phase on the same
> session → final-state verification (§4).

`--warmup-mode` is still required on every run; there is no default. The Q9 gate
(`bench/e1/q9.py`, `planning.approved_counts`) refuses a measured run in any other mode and
requires a calibration approved in `reload` mode. The `restore` mode is kept in code for
reference and is not used for measured runs. The 36-run control in §8.5 is **not** to be run
(resolution requirement 7). §8.1–8.5 are the analysis that preceded the decision; they are kept
as its record.

Restoration makes the measured phase start from the **same logical state** (the generator
output) in both engines. It does **not** make the **physical** states equivalent. Each restore
update is a real write, so warm-up plus restore performs about twice the warm-up's write churn
before measurement. Each engine absorbs that churn through different mechanisms. These
mechanisms are not claimed to be equivalent, and their effects are not claimed to be identical.

### 8.1 PostgreSQL 16.15 diagnostic in Claude's workspace (not PostgreSQL 19)

> **Provenance.** The figures below come from a temporary **PostgreSQL 16.15** cluster in
> Claude's cloud workspace, not from the project's PostgreSQL 19.0 container. They are
> physical-state diagnostics with no timing. They are **not** results of the project
> environment and must not be cited as PostgreSQL 19 behaviour. Script and raw output:
> `docs/experiments/E1_Q9/`.

What was used: the real generator documents (20,000), the real warm-up schedules, the restore
plan and the M2 `jsonb_set` SQL, all at PostgreSQL 16 default settings.

| Case | Warm-up upd. | Restore upd. | Dead tuples after restore | HOT (cumulative) | Total size incl. TOAST | Rows moved |
|---|---|---|---|---|---|---|
| 4 KiB d3 A, N_w=20,000 | 1,000 | 931 | 449 | 1,627 / 1,931 | 56.8 → 62.2 MB | 972 |
| 4 KiB d3 A, N_w=66,000 | 3,300 | 2,972 | 582 | 5,839 / 6,272 | 56.8 → 74.2 MB (+31 %) | 3,031 |
| 4 KiB d3 B, N_w=66,000 | 330 | 315 | 272 | 453 / 645 | 56.8 → 58.6 MB | 329 |
| 1 KiB d3 A, N_w=66,000 | 3,300 | 2,972 | **5,239** | 2,301 / 6,272 | heap 27.5 → 32.8 MB; indexes 467 → 688 KB | 3,031 |
| 16 KiB d3 A, N_w=66,000 | 3,300 | 2,972 | 619 | 5,816 / 6,272 | 171.9 → 225.4 MB (+31 %) | 3,031 |

The N_w values are illustrative, not calibration results.

Mechanisms these PG16 observations suggest. They are hypotheses to be checked on PG19:

1. **TOAST rewrites at 4 and 16 KiB.** Every `jsonb_set` writes a new TOAST value. Restore
   therefore adds as much dead TOAST data as the warm-up, and the measured phase starts with a
   larger table than after a fresh load.
2. **Autovacuum timing at 1 KiB.** Heap tuples are not TOASTed and only about 37 % of updates were
   HOT. Dead tuples after restore (5,239) exceeded the default trigger for 20,000 rows
   (50 + 0.2 × 20,000 = 4,050), so autovacuum may start at or near the beginning of the measured
   phase in `restore` mode but not in `reload` mode. The direction of the effect on latency is
   unknown.
3. **Workloads B and C.** The effect in B is small; C has no updates, so restore is a no-op.

**What must be confirmed on PG19.** Whether the same TOAST, HOT and dead-tuple pattern appears,
and the effective autovacuum settings. The runs record these settings instead of assuming the
PG16 defaults (§8.4).

### 8.2 MongoDB 8.0: mechanisms only, not measured anywhere yet

MongoDB was not available in Claude's workspace, and nothing has been run against MongoDB 8.0.

* **What changes.** Restore updates create new WiredTiger record versions and churn in cache.
  Old versions go to the history store only while a snapshot needs them, and checkpoints write
  new blocks. Freed blocks are reused, so `storageSize` usually does not shrink.
* **What is not expected.** There is no equivalent of a dead-tuple count crossing an autovacuum
  threshold.
* **How large.** The size and direction of any effect are unknown until measured (§8.4).

### 8.3 Why a decision is needed before measured runs

In update-heavy cells, `restore` probably adds a systematic, engine-specific effect: in
PostgreSQL, TOAST bloat and earlier autovacuum (PG16 evidence); in MongoDB, different churn (not
measured). This was a **material fairness concern**. It was resolved by choosing `reload`
(§8, status), so no restore writes happen before a measured phase.

### 8.4 What every run records for the comparison

Diagnostics are taken at four untimed points:

1. `after_load`: after reload and stabilization, before the warm-up.
2. `after_warmup`: after the warm-up.
3. `before`: start of the measured phase. In `reload` mode this is the same snapshot as point 2,
   because nothing runs between the warm-up and the measured phase.
4. `after`: end of the measured phase.

`run.json` also holds a compact `physical_summary`.

| Engine | Recorded at each point |
|---|---|
| PostgreSQL | **Dead tuples** (`n_dead_tup`); `n_live_tup`; `n_tup_upd`; **HOT updates** (`n_tup_hot_upd`); **autovacuum** and autoanalyze counts; **last autovacuum / autoanalyze time** (epoch); **(auto)vacuum running on the table** (`pg_stat_progress_vacuum` phase); heap, table, **TOAST**, index and total sizes; checkpointer counters; **effective autovacuum settings** (`autovacuum`, threshold, scale factor, naptime) |
| MongoDB | **WiredTiger checkpoint count**; cache bytes, dirty bytes and eviction counters; **all history-store cache statistics** the server reports; collection `size`, `storageSize`, `freeStorageSize`, `totalIndexSize` |

The `physical_summary` adds:

* **PostgreSQL:** `autovacuum.overlapped_measurement`. It is true if the autovacuum count rose
  during the measured phase, if the last autovacuum finished inside the measured window, or if a
  vacuum was running at its start or end. The count delta and the individual indicators are kept
  too, so runs can be stratified by autovacuum overlap. The same indicators are recorded for
  the warm-up window (`count_delta_during_warmup`, `last_autovacuum_in_warmup_window`,
  `running_at_warmup_start_or_end`, `overlapped_warmup`).
* **MongoDB:** the number of checkpoints completed during the measured phase, and during the
  warm-up (`checkpoints_during_warmup`).

The resource monitor also samples database-container CPU and memory at 1 Hz (§6).

Caveats of this recording:

* **Lag and estimates.** `pg_stat_*` counters can lag by about a second, and `n_dead_tup` is an
  estimate.
* **Restarted counters.** The reload before each run creates a new relation, so its counters
  restart at 0 at point 1.
* **Instance-wide counters.** MongoDB `serverStatus` figures are instance-wide, not
  per-collection, and the history-store statistic names depend on the server version (all
  matching names are kept).
* **No sampling inside the window.** Database internals are **not** sampled during the measured
  window, because that would need a second connection that adds load. Autovacuum overlap is
  therefore inferred from the four snapshots.
* **Verification status.** The recording is unit-tested with mocks. The opt-in integration tests
  assert its presence and types, but they have **not yet run** against PostgreSQL 19 or
  MongoDB 8.0.

### 8.5 Proposed control (36 runs): design and limitations

**Not to be run.** Q9 was resolved as `reload` without this control (resolution requirement 7).
The design and limitations below are kept as the analysis that preceded the decision. Limitation 3
is updated to the implemented `reload` protocol.

**Design.** Not approved (decision record, 2026-12-05). In it, `restore` and `reload` are two conditions on an equal footing; neither is the
baseline.

* **Cells.**
  * 1 KiB/d3/A (autovacuum mechanism);
  * 16 KiB/d3/A (largest TOAST growth);
  * 4 KiB/d3/B (small-effect reference).
* **Runs.** Each cell × both engines × 3 repetitions × {`restore`, `reload`}, with the approved
  N_w/W. That is 36 runs.
* **Order.** Within a cell and repetition, the restore and reload runs of one engine are
  adjacent, and their order alternates across repetitions.
* **Outcomes.** Median throughput and P50/P95/P99 per operation type, read next to the §8.4
  diagnostics.
* **Proposed decision rule:** not approved. The R2b proposal ("`restore` stays primary
  unless …; otherwise `reload` becomes primary") presumed `restore` as the default, which the
  decision record does not accept. A rule that presumes neither mode must be written and approved
  before any control run.

**Limitations of this control.** These need to be weighed before relying on it:

1. **Low power, not an equivalence test.** Three repetitions per condition can only reveal large
   effects. The max(5 %, range) rule is a heuristic margin; passing it does not prove the modes
   are equivalent.
2. **3 of 27 cells.** Extending the result to the other cells assumes the mechanisms in §8.1–8.2
   dominate. Depth 5, other sizes and workload B at 1/16 KiB are not covered.
3. **`reload` is not a churn-free baseline.** In the implemented protocol the full warm-up
   runs after the reload, on the measurement session, so caches and psycopg's prepared
   statements are warmed by the workload itself, as in `restore`. What remains different is the
   physical state: `reload` starts the warm-up from a compact, freshly vacuumed table and carries
   the warm-up's own updates (about W/2 in A, W/20 in B, none in C) into the measured phase,
   whereas `restore` adds the restore writes on top. A restore−reload difference would therefore
   measure the restore churn only.
4. **Neither mode is steady state.** In workload A, the measured phase's own updates (about
   N_w/2) are likely to dominate the pre-measurement churn for long runs. The control measures
   whether that dilution is enough; it cannot be assumed.
5. **Autovacuum is stochastic.** Its start depends on the naptime (default 1 min) and the stats
   flush, so overlap can differ between repetitions of the same condition. The overlap flag is
   recorded so this can be seen, but three repetitions may not cover the distribution.
6. **Effects are inferred from outcomes.** For MongoDB the mechanism is unmeasured until these
   runs. The decision rule uses throughput and latency, so it covers MongoDB indirectly; the
   diagnostics explain the result, they do not decide it.
7. **Calibration interaction.** N_w/W are calibrated under one warm-up mode. If the resolved mode
   changes, run durations may shift; the 30 s flag catches short runs. This affects duration, not
   the restore/reload comparison itself.
8. **Not experimental results.** Control runs are a sensitivity analysis of the protocol. They can
   be reported as such in the paper's methodology, not as E1 results.

## 9. Threats to validity (implementation-related)

* **Platform.** WSL2 virtualisation and Docker networking via `127.0.0.1`. Both engines are
  affected; the latency floor is not the native one.
* **psycopg auto-prepare (Q10).** Server-side prepared statements after 5 executions.
  PyMongo has no equivalent.
* **Client-side decoding.** Both engines return the same logical payload: the body only, with
  no lookup key (§5). The encodings still differ, though: JSON text parsed by psycopg versus BSON
  decoded by PyMongo. That cost is part of the measured latency, differs by engine and document
  size, and is reported as part of "client-observed latency".
* **Warm state.** Measurements use a cache warmed by the workload-matched warm-up that follows
  the reload (§4 step 6). Cold-cache behaviour is not studied. The warm-up's updates (A, B)
  remain in the measured starting state, identically scheduled for both engines.
* **Single client.** Single-threaded, one connection; no concurrency effects.
* **Durability.** PostgreSQL `synchronous_commit=on` versus MongoDB `j:true`. Both acknowledge
  after the journal/WAL flush, but group-commit behaviour differs.
* **Autovacuum.** PostgreSQL autovacuum is left at its defaults, because it is part of normal
  operation. Its activity is recorded, not suppressed (see §8.1).
* **Calibration.** It is done on one configuration (4 KiB/d3). Runs in other cells can be
  shorter or longer than 60 s, and runs under 30 s are flagged.
