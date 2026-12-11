# E2 / E3 decisions log

Started 2026-12-11. Goal: run E2 (indexing, RQ2) and E3 (insertion, rest of RQ1) within a two-day budget, then one revision pass. Every entry is a default chosen so work can continue; anything that turns out wrong is corrected here with a new dated entry, not by editing old ones.

## Scope and consistency with E1

- **D-01. E1 is frozen.** No E1 run is repeated or modified. E2 and E3 use the E1 testbed and settings: same laptop, WSL2, Docker Engine, images (`postgres:19.0-bookworm`, `mongo:8.0.18`), default `shared_buffers` (128 MB) and WiredTiger cache, `fsync`/`synchronous_commit`/`full_page_writes` on, MongoDB `{w: 1, j: true}`, one client, 20,000 documents per dataset, generator seed 42.
- **D-02. The new grids replace spec v1.3 §6–§7.** The E2/E3 designs in `docs/M3_spec_v1.3.md` (six PG and four Mongo strategies, Q3 score queries) are superseded by the smaller grids below. Q3 (score range) and `jsonb_ops` GIN are dropped (see PARKING_LOT.md).
- **D-03. New targets only.** E2/E3 create and drop only targets named `e2_*` and `e3_*`. `m2test_d3_plan`, all `e1test_*` targets and all M1/M2 data are never touched.

## Protocol additions (E2 and E3 only)

- **D-04. Query plans.** Recorded once per run before the measured phase: PostgreSQL `EXPLAIN (FORMAT JSON)` for every parameter, MongoDB `explain("executionStats")` for a fixed sample of parameters. The run asserts the intended index is used (IXSCAN / Index Scan / Bitmap Index Scan on the strategy's index). For no-index baselines it asserts that no secondary index exists. A failed assertion marks the run invalid. Index use is never forced.
- **D-05. Per-run counters (deltas over the measured phase).** PostgreSQL: WAL records/bytes/FPI from `pg_stat_wal`; WAL write/sync time from wherever PG 19 exposes it (`pg_stat_io` WAL rows if `pg_stat_wal` no longer carries timing), with `track_wal_io_timing = on` set for the benchmark session/server (instrumentation only, recorded as a deviation from E1); `n_tup_upd`, `n_tup_hot_upd`; checkpoint counts. MongoDB: `serverStatus().opLatencies` (reads, writes, commands), `wiredTiger.log` bytes written and syncs, checkpoint counts.
- **D-06. Disk sampling.** `iostat` (sysstat) is not installed and installing it needs sudo. The monitor will sample `/proc/diskstats` at 1 s instead and derive the `iostat -x` fields (r/s, w/s, rkB/s, wkB/s, await, %util) for the WSL2 virtual disk.
- **D-07. Storage after every load.** Table, TOAST, heap and each index size (PostgreSQL); collection `size`, `storageSize`, `totalIndexSize` and each index size (MongoDB). Recorded after load, after index build and at the end of the run.
- **D-08. Repetitions.** Five per cell if the timed smoke run confirms the estimate below fits in one night; otherwise three. Engine order is counterbalanced per repetition (PG–Mongo, Mongo–PG, alternating). Cell order is a seeded shuffle (seed 42).

## E2 grid

- **D-09. Datasets.** 1 KiB and 16 KiB (below and above the TOAST threshold), at depth 1 and depth 5. The indexed fields sit at the deepest level, so depth 1 vs 5 is the "field at depth 1 vs depth 5" factor. 4 datasets.
- **D-10. Index pairs serving the same query.**
  - (a) PG B-tree expression index on `category` ↔ Mongo single-field index on `category`.
  - (b) PG compound B-tree expression index on (`category`, `region`) ↔ Mongo compound index (`category`, `region`).
  - (c) PG GIN `jsonb_path_ops` serving the containment form of the same queries ↔ no direct MongoDB counterpart. It is reported as PostgreSQL-only and compared against pair (a)'s Mongo index, which serves the same equality predicate.
  - Baselines: PG primary key only, Mongo `_id_` only (the "update overhead" reference and the "no index" query reference).
- **D-11. Two selectivity levels.** Q1 `category = X` (target 0.1 %, ~20 of 20,000 documents) and Q2 `category = X AND region = Y` (target 0.005 %, ~1 document), 100 parameters each from the existing generator. Returned rows: id and full document, as in M2.
- **D-12. Query phase.** Indexed runs: 1 warm-up round, then 20 rounds per query kind (2,000 queries per kind, so P99 is reportable). Baselines: 2 rounds per kind (200 queries, P50/P95 only), because each query is a full scan.
- **D-13. Update overhead.** After the query phase, 5,000 updates using the E1 update operations (status/counter at the deepest level, size-preserving, individually committed), with the run's index present. Overhead = update latency with index ÷ baseline update latency, per engine.
- **D-14. Each E2 run reloads its dataset** (5–15 s in E1) so updates and bloat never carry over between strategies.

## E3 grid

- **D-15. Methods.** PostgreSQL batched multi-row `INSERT` and `COPY`; MongoDB `insert_many(ordered=False)`. Each batch is committed (PG) or acknowledged with `{w: 1, j: true}` (Mongo), as in E1 loading. Documents are generated before the timer; serialization is inside the timer.
- **D-16. Factors.** Batch size 100 and 1,000; all nine E1 size × depth configurations; no secondary index vs the E2 pair (a) index (created on the empty target before inserting). 108 cells.
- **D-17. Metrics.** docs/s, MB/s (compact JSON bytes of the inserted documents), insert time, final storage sizes.

## Timing estimate (from E1 run records)

- E1 per-run overhead outside the measured phase: about 25–43 s; reload+validation 5–15 s.
- E2: about 36 min per repetition over 28 cells → 5 reps ≈ 3.0 h, 3 reps ≈ 1.8 h.
- E3: about 30 s per run, 108 runs per repetition → 5 reps ≈ 4.5 h, 3 reps ≈ 2.7 h.
- Total with 5 reps ≈ 7.5 h unattended, plus about 30 min of smoke runs.

## Approval and adjustments (2026-12-11)

- **D-18. Authorization.** The user authorized the end-to-end E2/E3 run within this scope: implement and add fail-closed unit tests; start/stop the two DBResearch containers; create/drop only `e2_*`/`e3_*` targets and write their `benchmark_metadata` rows; smoke test, then full runs; commit per stage on branch `e2-e3`; no push. `m2test_d3_plan`, `e1test_*` and all M1/M2 data are never touched. Target prefixes are exactly `e2_` and `e3_`.
- **D-19. Data and Code Availability.** The paper will say "Code and data will be made publicly available upon publication [repository URL to be added]." The public repository and Zenodo DOI are a pre-submission task (PARKING_LOT.md).
- **D-20. `track_wal_io_timing = on` for E2/E3** (server level, `ALTER SYSTEM` + reload), recorded as a deviation from E1's untouched configuration. It is reset after E2/E3 finish. E2 update overhead is computed only against E2's own no-index baseline under the same settings, never against E1 numbers.
- **D-21. E3 minimum window (adjustment A).** The timed insert phase lasts at least 10 s. Where the smoke run shows a cell under 10 s at 20,000 documents, the document count of that cell is raised (same count for all methods and both engines in that cell; ids 0..n−1, the E1 scheme) and logged here per cell. If that pushes the total past one night, E3 uses 3 repetitions and E2 keeps 5.
- **D-22. E2 update-overhead caveat (adjustment B).** The E1 update operations change `status`/`counter`, which are not indexed. In PostgreSQL every index on an expression of `doc` makes the update non-HOT, so each update still inserts index entries; in MongoDB the index keys are not touched. `n_tup_hot_upd` (deltas over the update phase) is recorded to show this, and the paper states it as a condition of the measurement. Updates of indexed fields are parked.
- **D-23. Smoke test (adjustment C).** It includes the 16 KiB depth-5 PostgreSQL baseline (full scan with detoast), one GIN cell and the slowest E3 cell, and the total runtime is re-estimated from them. If one 16 KiB baseline run takes more than 10 min, baseline queries drop to 1 round (100 per kind, P50 only), logged here. The baseline is never dropped.
- **D-24. Stop conditions (adjustment D).** The unattended run stops and writes a short report if: more than 5 % of a stage's runs are invalid (index-use assertion, validation or errors); any indexed run fails the index-use assertion; or the total runtime exceeds the smoke-test estimate by more than 50 %. Otherwise it runs to completion and ends with a summary.
- **D-25. Run order.** Repetition-major: all cells of repetition 1, then repetition 2, and so on, with the cell order shuffled per repetition (seed 42 + repetition). Engine order alternates by repetition (odd: PostgreSQL first; even: MongoDB first). Unlike E1 (repetitions of a cell back to back), this spreads time-clustered disturbances over cells instead of concentrating them in one cell.
