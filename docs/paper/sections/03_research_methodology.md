# III. RESEARCH METHODOLOGY

## A. Experimental Overview and Scope

This study adopts a controlled experimental approach to compare the performance of PostgreSQL JSONB and MongoDB under different document sizes, nesting depths and read-to-update workload compositions. The experiment reported in this paper, designated E1, evaluates point-read and point-update operations using the primary-key lookup mechanism provided by each database system.

The experimental design considers three document sizes (1, 4 and 16 KiB), three nesting depths (1, 3 and 5) and three workload configurations (C, B and A). These factors produce 27 experimental cells. Each cell was executed three times on each database system, resulting in 162 measured runs: 81 PostgreSQL runs and 81 MongoDB runs.

The scope of E1 is deliberately limited to primary-key-based operations. PostgreSQL used its primary-key index, while MongoDB used its default `_id_` index. No alternative secondary-index configurations were evaluated. Furthermore, document loading was performed as an untimed preparation step; insertion performance was therefore not measured. The planned indexing and bulk-insertion experiments (E2 and E3, respectively) were not executed and are outside the empirical results reported in this paper.

## B. Experimental Environment

The experiments were conducted on a Lenovo laptop equipped with an AMD Ryzen 5 5600H processor, providing 12 logical CPUs. The host system ran Microsoft Windows 11, with Ubuntu 24.04.5 LTS operating inside WSL2. Docker Engine 29.10.1 was operated directly within the WSL2 environment, and Docker Desktop was verified to be closed before each measured run.

The host had 16 GiB of installed physical memory, while the WSL2 environment exposed approximately 6.70 GiB of memory and 2 GiB of swap. These values represent different memory boundaries and should not be interpreted interchangeably. No explicit CPU or memory limits were configured for the database containers; their available resources were consequently bounded by the WSL2 virtual machine.

The database systems and client software used the following versions:

- PostgreSQL 19.0, using the `postgres:19.0-bookworm` image.
- MongoDB 8.0.18, using the `mongo:8.0.18` image.
- Python 3.12.3 as the benchmark execution environment.
- psycopg 3.3.9 as the PostgreSQL driver.
- PyMongo 4.20.2 as the MongoDB driver.

The benchmark client communicated with the database containers through local port mappings on `127.0.0.1`. Before each measured run, the other engine's container was stopped, and the selected engine was checked for readiness and verified to be the only running database container.

## C. Database Configuration

Both systems executed single-document operations through their respective primary-key lookup mechanisms. PostgreSQL stored each document in a JSONB column of a table with a `BIGINT` primary key, and no additional indexes were created. MongoDB stored documents in a collection with BSON `Int64` identifiers and retained only its default `_id_` index.

For PostgreSQL, `fsync`, `synchronous_commit` and `full_page_writes` were enabled and verified before execution. The `max_parallel_workers_per_gather` setting was set to zero for the benchmark session. Transactions used autocommit with the `read committed` isolation level, so each update was committed as an individual statement. The server configuration was not modified: `shared_buffers` remained at its default of 128 MB [20], `effective_cache_size` remained at its default of 4 GB [21], which is a planner estimate only and allocates no memory, and autovacuum remained enabled with its default settings. The psycopg driver's automatic statement preparation was left at its defaults, so statements were prepared on the server after five executions; PyMongo has no equivalent mechanism.

For MongoDB, the write concern was configured as `{w: 1, j: true}` for loading and update operations. Operations were performed as individual single-document requests without multi-document transactions or sessions, and the collection and its index used the default binary (`simple`) collation. The WiredTiger cache retained its default maximum configured size of approximately 2.85 GiB, which is consistent with the documented default of 50% of (RAM − 1 GB) [5] applied to the memory visible inside WSL2.

A timed read returned only the document body in both systems: PostgreSQL executed `SELECT doc FROM <table> WHERE id = $1`, without selecting the identifier, and MongoDB executed `find_one` with the projection `{_id: 0}`. Both systems therefore returned the same logical payload, without the lookup key.

The durability configurations were selected to require acknowledgement after the corresponding write-ahead log or journal flush. However, the underlying mechanisms and group-commit behavior are not identical between the two database systems. This distinction is considered when interpreting the results.

## D. Dataset Generation and Document Structure

A deterministic streaming data generator was used to produce the experimental datasets. The generator used seed 42 and produced 20,000 documents for each dataset configuration. Identical logical document content was loaded into both database systems.

Document size was defined using the compact UTF-8 JSON representation of the document body, excluding the document identifier. The three target sizes were 1,024, 4,096 and 16,384 bytes, corresponding to 1, 4 and 16 KiB, respectively. The generated documents matched these target sizes exactly. The BSON encoding size was computed separately and is slightly larger.

Nesting depth represented the number of object levels in a document. Depth 1 represented a flat document, while depths 3 and 5 introduced progressively deeper nested objects. Arrays of scalar values did not contribute additional nesting levels. All generated documents passed the depth validation checks.

The document structure distributed fields across the nested levels, with the deepest level containing the mutable `status` and `counter` attributes. Consequently, the paths to the updated fields became longer as nesting depth increased. The depth factor therefore combines structural nesting with the path length to the updated attributes; E1 cannot separate these two effects.

The update workload used three operations: changing a status value, setting a counter value and incrementing the counter. These operations were designed to preserve the logical document size exactly, so that the compact JSON and BSON sizes do not change. Physical storage can still change through update churn: in PostgreSQL, the run diagnostics recorded dead tuples and growth of the out-of-line TOAST storage [4] during update workloads. PostgreSQL performed updates using `jsonb_set`, whereas MongoDB used update operators and an update pipeline for the corresponding operations.

## E. Workload Design and Calibration

Three deterministic workloads were defined, each using blocks of 20 operations:

- **Workload C (read-only):** 20 reads and zero updates per block, representing a 100% read workload.
- **Workload B (read-mostly):** 19 reads and one update per block, representing a 95:5 read-to-update ratio.
- **Workload A (update-heavy):** 10 reads and 10 updates per block, representing a 50:50 read-to-update ratio.

The operation schedules were generated deterministically using seed-derived values and a BLAKE2b-based scheduling procedure. Document identifiers were selected uniformly from the range of available document IDs. Update positions within each block were determined by a seeded permutation, while update types followed a fixed cycle. Separate phase salts were used for warm-up and measured schedules, preventing the warm-up sequence from being repeated as a prefix of the measured sequence. Both database systems and all repetitions executed identical schedules.

Before the main experiment, a calibration procedure was performed using a reference configuration of 4 KiB documents, nesting depth 3 and 20,000 documents. One provisional run was executed for each engine and workload, resulting in six calibration runs. MongoDB exhibited the lower throughput in all three workloads during calibration.

The measured operation count N was set so that the slower engine would need at least 60 s at the reference configuration, with a 10% margin: N = ⌈60 × slower-engine rate × 1.10⌉, rounded up to a multiple of 20. The warm-up length was W = max(1,000, ⌈N/10⌉), rounded up to a multiple of 20. The resulting values, given in Table I, were approved before any measured run.

TABLE I: Approved measured and warm-up operation counts

| Workload | Measured operations (N) | Warm-up operations (W) |
|---|---:|---:|
| C | 142,700 | 14,280 |
| B | 122,760 | 12,280 |
| A | 60,340 | 6,040 |

The calibration runs were provisional and were not included in the experimental results. The approved operation counts were applied unchanged to all measured runs. Because calibration used a single configuration, measured-phase durations differed between cells and ranged from 43.6 s to 154.1 s; runs shorter than 30 s would have been flagged for review, and none occurred.

## F. Experimental Procedure

The 27 experimental cells were arranged using a deterministic shuffled run plan generated with seed 42. Within each cell, the database execution order alternated across repetitions: PostgreSQL followed by MongoDB in the first repetition, MongoDB followed by PostgreSQL in the second, and PostgreSQL followed by MongoDB in the third. This arrangement was intended to balance engine order across repetitions and does not constitute a strict ABBA design.

Each measured run followed the same approved protocol:

1. **Environment verification:** The execution environment, Docker identity, Docker Desktop status, container exclusivity and available memory were checked.
2. **Dataset reload:** The target dataset was reset and reloaded using the deterministic generator. Loading was performed in batches of 1,000 documents and was excluded from performance measurements.
3. **Dataset validation:** Document count, identifier range, metadata and logical content checksum were verified against the generated dataset.
4. **Stabilization:** PostgreSQL executed `VACUUM (ANALYZE)` followed by `CHECKPOINT`. MongoDB executed an `fsync` operation, and WiredTiger checkpoint counters were recorded.
5. **Warm-up:** The engine executed a separate workload-matched warm-up schedule using the same read-to-update ratio as the measured workload. Warm-up operations were excluded from the reported performance statistics.
6. **Measured execution:** The measured schedule was executed using the same session and connection as the warm-up phase. No reload, stabilization operation or reconnection occurred between these phases.
7. **Post-run verification:** The experiment checked operation errors, update match counts, sampled read correctness, final document state and transaction state.

The warm-up updates were retained in the database state at the beginning of the measured phase. Thus, the measured phase began from the generated dataset after the warm-up updates had been applied. This procedure was used consistently across both database systems and all workload configurations.

This reload-based protocol was chosen over an alternative that would restore the modified fields with untimed writes and no reload. Reloading starts every repetition from a freshly reconstructed dataset, whereas restoration would leave residual update churn. The choice rests on these mechanisms and on preliminary PostgreSQL 16 evidence; the two protocols were not compared on PostgreSQL 19 or MongoDB 8.0.

The measured experiment was conducted sequentially on 6 December 2026, in the order of the approved run plan. All 162 measured runs used the same version of the benchmark code (commit `bc34826`).

## G. Performance Metrics and Measurement Boundaries

The benchmark collected operation-level latency measurements and measured-phase throughput. Latency was recorded separately for reads, updates and individual update types. The reported latency statistics included the mean, standard deviation, minimum, median (P50), P95, P99 and maximum. Percentiles were calculated using NumPy's linear percentile method and were reported only for groups of at least 200 (P95) or 1,000 (P99) operations, a condition met by every group in E1.

Client-observed latency was measured using a high-resolution performance counter immediately before and after each database request. The measured interval included request transmission, server-side execution, update commit acknowledgement where applicable, response transmission and driver-side result decoding (JSON text in psycopg, BSON in PyMongo). For this reason, the latency measurements represent end-to-end client-observed request latency rather than isolated server execution time.

Dataset generation, schedule evaluation, request construction, loading, connection setup, stabilization, warm-up, validation and logging were excluded from the measured operation latency. Throughput was calculated as the number of completed measured operations divided by the measured-loop wall-clock duration. Since the benchmark used one worker in a closed-loop execution model, throughput and mean latency are related and should not be interpreted as independent performance measures.

A separate monitoring process sampled system and container resources at one-second intervals. The collected measurements included available memory, swap activity, host CPU utilization, client CPU utilization, disk read/write activity and database-container CPU and memory usage. Additional database diagnostics were collected at predefined points outside the measured window. Database-internal activity was not sampled continuously during the measured phase.

Background database activity was left enabled and was recorded rather than suppressed. PostgreSQL autovacuum overlapped the measured phase in 8 of the 81 PostgreSQL runs, all at 1 KiB in Workload A. MongoDB recorded one or two WiredTiger checkpoints during each measured phase.

## H. Repetition Analysis and Run Validation

Each experimental cell was executed three times per database system. Across repetitions, the median and the minimum–maximum range were used as descriptive statistics. The ratio of the two engines' median throughputs was used as the PostgreSQL-to-MongoDB performance ratio.

This descriptive approach reflects the limited number of repetitions per cell. The original experimental specification requested the mean, standard deviation, 95% t-intervals and coefficient of variation across repetitions, with a coefficient of variation above 10% triggering further investigation. The results in Section IV instead use the median and range. This deviation is explicitly acknowledged; no inferential statistical or statistical-significance claims are made.

Seven experimental cells exhibited a throughput range, (max − min)/median, greater than 10% in at least one database system; this screen was applied to the range, not to the coefficient of variation. These cells were investigated using existing run records, resource samples, database diagnostics and per-operation latency traces. The analysis identified episodes of elevated update latency in both database systems, as well as a whole-run read-latency difference in one MongoDB read-only cell. Such episodes were not confined to the seven cells: they occurred in 25 of the 108 runs that included updates and were clustered in time across both engines. However, the available evidence did not establish their cause. No additional repetitions were performed, and the original accepted runs were retained without modification.

Run validity was assessed using predefined checks. These included dataset integrity, identifier and content validation, operation error counts, update match counts, sampled read correctness, final-state verification, session settings, memory and swap activity, monitoring availability and container exclusivity. Runs violating these criteria would have been rejected. Runs with high client CPU utilization (above 90% in more than 10% of samples) or a measured phase shorter than 30 s would have been flagged for review.

All 162 measured runs passed the acceptance checks: 81 PostgreSQL runs and 81 MongoDB runs. No measured run was flagged, rejected or aborted. The calibration runs were excluded from the experimental dataset, and records from an earlier test incident were quarantined and also excluded.

## I. Methodological Limitations

The methodology has several limitations that define the scope of the findings. First, the experiment used only primary-key-based point reads and updates; it did not compare alternative indexing strategies. Second, insertion performance was not measured. Third, each database system was evaluated using a single client worker and connection, so the experiment does not characterize concurrent workloads.

The datasets contained 20,000 documents and fit in memory at the host level. Measurements followed a warm-up phase, but actual cache residency was not fully verified for either system; at 16 KiB, however, the PostgreSQL table (approximately 199 MiB) exceeded the 128 MB `shared_buffers`. The database cache configurations were not equalized, and the operating-system page cache was not cleared between runs. In Workloads A and B, the warm-up updates persisted into the measured phase, so measurement began with the warm-up modifications already applied rather than with the original dataset state. The experiments were conducted within WSL2 and Docker, with client traffic passing through Docker networking on `127.0.0.1`, rather than on a bare-metal environment. In addition, the client-observed latency includes driver-specific decoding overhead, psycopg uses server-side prepared statements while PyMongo does not, and the database systems use different durability mechanisms.

The operation counts were calibrated on a single configuration, and the reload-based protocol was not empirically compared with the alternative on the database versions used. The depth factor combines structural nesting with the path length to the updated attributes, so these two effects cannot be separated.

Finally, only three repetitions were performed per cell. Although the high-variability cells were investigated, their underlying cause remains undetermined. Host-level disk latency and commit-flush timing were not instrumented, and the power and thermal state of the laptop was not recorded, so the observed latency episodes cannot be attributed to a specific mechanism. These limitations are considered when interpreting the experimental results.
