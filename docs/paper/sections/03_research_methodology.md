# III. RESEARCH METHODOLOGY

## A. Experimental Overview and Scope

This study adopts a controlled experimental approach to compare the performance of PostgreSQL JSONB and MongoDB in three experiments on the same testbed. The first experiment, designated E1, evaluates point-read and point-update operations using the primary-key lookup mechanism of each database system under different document sizes, nesting depths and read-to-update workload compositions. The second, E2, evaluates secondary-index configurations for equality queries on two document fields and their effect on update latency. The third, E3, evaluates bulk insertion. Sections III-B to III-I describe E1 and the testbed shared by all three experiments; Sections III-J and III-K describe the designs of E2 and E3 and where they differ from E1.

The E1 design considers three document sizes (1, 4 and 16 KiB), three nesting depths (1, 3 and 5) and three workload configurations (C, B and A). These factors produce 27 experimental cells. Each cell was executed three times on each database system, resulting in 162 measured runs: 81 PostgreSQL runs and 81 MongoDB runs.

The scope of E1 is deliberately limited to primary-key-based operations. PostgreSQL used its primary-key index, while MongoDB used its default `_id_` index. In E1, document loading was an untimed preparation step; secondary indexes and insertion are evaluated in E2 and E3.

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

A deterministic streaming data generator was used to produce the experimental datasets. The generator used seed 42 and produced 20,000 documents for each E1 dataset configuration; E2 and E3 used the same generator and seed with the document counts given in Sections III-J and III-K. Identical logical document content was loaded into both database systems.

Document size was defined using the compact UTF-8 JSON representation of the document body, excluding the document identifier. The three target sizes were 1,024, 4,096 and 16,384 bytes, corresponding to 1, 4 and 16 KiB, respectively. The generated documents matched these target sizes exactly. The BSON encoding size was computed separately and is slightly larger.

Nesting depth represented the number of object levels in a document. Depth 1 represented a flat document, while depths 3 and 5 introduced progressively deeper nested objects. Arrays of scalar values did not contribute additional nesting levels. All generated documents passed the depth validation checks.

Each nesting level holds the same fields: `name`, `seq`, `active`, a `tags` array of three words, a `text` string and, above the deepest level, the link to the next level. The deepest level also holds `category`, `region`, `score`, `status` and `counter`. Depth therefore determines the number of objects, keys and scalar values. A depth-1 document has one object with 10 keys and 12 scalar values (counting array elements), a depth-3 document has 3 objects, 22 keys and 26 values, and a depth-5 document has 5 objects, 34 keys and 40 values. The target size is reached by padding: the bytes remaining after this structure are divided equally among the `text` fields of the levels, each filled with a slice of a fixed word corpus. Document size therefore changes only the length of the `text` strings. For example, a 1 KiB depth-1 document has one 846-byte `text` string, a 16 KiB depth-1 document one 16,206-byte string, and a 16 KiB depth-5 document five strings of about 3.2 KB each. The `category` field takes 1,000 and the `region` field 20 distinct values, distributed evenly across the documents.

This structure places the mutable `status` and `counter` attributes at the deepest level. Consequently, the paths to the updated fields became longer as nesting depth increased. The depth factor therefore combines structural nesting with the path length to the updated attributes; E1 cannot separate these two effects.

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

E1 was conducted sequentially on 6 December 2026, in the order of the approved run plan. All 162 measured runs used the same version of the benchmark code (commit `bc34826`).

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

The methodology has several limitations that define the scope of the findings. First, E1 used only primary-key-based point reads and updates; secondary indexes and insertion are evaluated separately in E2 and E3, whose limitations are discussed in Section VI. Second, each database system was evaluated using a single client worker and connection, so the experiment does not characterize concurrent workloads.

The E1 datasets contained 20,000 documents and fit in memory at the host level. Measurements followed a warm-up phase, but actual cache residency was not fully verified for either system; at 16 KiB, however, the PostgreSQL table (approximately 199 MiB) exceeded the 128 MB `shared_buffers`. The database cache configurations were not equalized, and the operating-system page cache was not cleared between runs. In Workloads A and B, the warm-up updates persisted into the measured phase, so measurement began with the warm-up modifications already applied rather than with the original dataset state. The experiments were conducted within WSL2 and Docker, with client traffic passing through Docker networking on `127.0.0.1`, rather than on a bare-metal environment. In addition, the client-observed latency includes driver-specific decoding overhead, psycopg uses server-side prepared statements while PyMongo does not, and the database systems use different durability mechanisms.

The operation counts were calibrated on a single configuration, and the reload-based protocol was not empirically compared with the alternative on the database versions used. The depth factor combines structural nesting with the path length to the updated attributes, so these two effects cannot be separated.

Finally, only three repetitions were performed per cell. Although the high-variability cells were investigated, their underlying cause remains undetermined. Host-level disk latency and commit-flush timing were not instrumented, and the power and thermal state of the laptop was not recorded, so the observed latency episodes cannot be attributed to a specific mechanism. These limitations are considered when interpreting the experimental results.

## J. Indexing Experiment (E2) Design

E2 used the testbed, database configuration and durability settings of E1 (Sections III-B and III-C), with one instrumentation change. PostgreSQL's `track_wal_io_timing` setting was enabled for E2 and E3 and reset afterwards. Update overhead in E2 is therefore computed only against E2's own baselines and never against E1 values. In addition to E1's monitoring, E2 and E3 sampled the statistics of the WSL2 virtual disks from `/proc/diskstats` at 1 s intervals and recorded write-ahead log and journal counters for each measured phase.

**Datasets.** Six datasets were used: 1 and 16 KiB documents at depths 1 and 5 with 20,000 documents, and 1 KiB documents at depths 1 and 5 with 200,000 documents. The two sizes lie on either side of the change in PostgreSQL's physical storage that E1 recorded between 1 and 4 KiB (Section IV-E). The 200,000-document datasets were added to observe index effects on a larger collection. They use the same generator, seed and field cardinalities, so the query selectivities are unchanged. At this scale, about 200 MiB of document data, the PostgreSQL table exceeds the 128 MB `shared_buffers`, as in E1 at 16 KiB. The indexed fields lie at the deepest level of the document, so at depth 5 they are nested four levels below the root.

**Index configurations.** Seven configurations were evaluated:
- PG-0: PostgreSQL primary key only (baseline).
- PG-1: a B-tree expression index on the `category` value, extracted as text with the `#>>` operator and the `"C"` collation.
- PG-2: a compound B-tree expression index on `category` and `region`, defined in the same way.
- PG-GIN: a GIN index with the `jsonb_path_ops` operator class on the whole document [9], [2].
- MG-0: MongoDB `_id_` index only (baseline).
- MG-1: a single-field index on `category`.
- MG-2: a compound index on `category` and `region`.

PG-1/MG-1 and PG-2/MG-2 serve the same predicates in the two systems. PG-GIN has no MongoDB counterpart and is reported as a PostgreSQL alternative. Each run built one configuration on a freshly loaded dataset. Builds used the default build settings recorded in each run: for PostgreSQL, `maintenance_work_mem` of 64 MB with up to two parallel maintenance workers; for MongoDB, a 200 MB index-build memory limit.

**Queries.** Q1 selects documents with a given `category` value, and Q2 documents with a given `category` and `region` pair. With 1,000 categories and 20 regions distributed evenly, Q1 returns 0.1% of the documents (20 at 20,000 and 200 at 200,000) and Q2 0.005% (1 and 10). Each query kind used 100 parameters produced by the generator. Every query returned the identifier and the full document, ordered by identifier: PostgreSQL used `ORDER BY id`, and MongoDB used `find` with `sort({_id: 1})`. PG-0, PG-1 and PG-2 used path-extraction predicates matching the index expressions, while PG-GIN used the containment form (`doc @> ...`) of the same predicates. The returned identifiers of the first measured round were checked against the generator's expected results.

**Plan assertion.** Before the measured phase, the plan of every query parameter (200 per run) was recorded. PostgreSQL plans were recorded with `EXPLAIN (FORMAT JSON)`, together with the generic plan that a prepared statement may switch to. MongoDB plans were recorded with `explain` at the `executionStats` level. An indexed run was valid only if every plan used that configuration's own index. A baseline run was valid only if no secondary index existed and every plan was a full scan. Index use was never forced. In the baselines, PostgreSQL ran each query as a sequential scan followed by a sort. MongoDB ran it as a walk of the `_id_` index, which examines every document and returns them in identifier order without a separate sort stage. This difference in plan shape is part of the baseline comparison.

**Run procedure.** Each run followed this sequence:
1. Environment verification as in E1, then dataset reload and validation.
2. Removal of any secondary index, then stabilization as in E1.
3. Timed index build. In PostgreSQL this was `CREATE INDEX`, followed by an untimed `ANALYZE`; in MongoDB it was `createIndex`. Storage sizes were recorded after loading and after the build.
4. Plan assertion.
5. Query warm-up: one round of all 100 parameters per kind for indexed runs, and 10 per kind for baselines.
6. Measured query phase.
7. Update phase.

In the measured query phase, each round executed the 100 Q1 parameters followed by the 100 Q2 parameters. Indexed runs executed 20 rounds, giving 2,000 queries per kind. Baselines executed 2 rounds, giving 200 queries per kind, because each baseline query is a full scan; for baselines only P50 and P95 are reported. The update phase used E1's three size-preserving update operations on `status` and `counter`, each committed individually: 500 warm-up updates followed by 5,000 measured updates, with the configuration's index present. Neither updated field is indexed by PG-1, PG-2, MG-1 or MG-2; PG-GIN indexes every value of the document, including both updated fields. Update overhead is the median update P50 with an index divided by that of the same system's baseline on the same dataset. For PostgreSQL, the number of heap-only tuple (HOT) updates was recorded for the update phase.

**Repetitions and run order.** The 20,000-document datasets were run five times and the 200,000-document datasets three times, giving 182 runs. Unlike E1, the run plan was repetition-major. All cells of the first repetition ran first, in an order shuffled with seed 42 plus the repetition number, followed by the second repetition, and so on. Engine order alternated between repetitions. The repetitions of a cell were therefore not consecutive in time. E2 ran on 11 December 2026 from 15:37 to 19:28, using benchmark code commit `bd4124a`.

**Analysis.** Latency values are medians of the per-run P50 or P99 across repetitions, as in E1. A PostgreSQL/MongoDB comparison of corresponding configurations (PG-0/MG-0, PG-1/MG-1 and PG-2/MG-2) is classified as inconclusive when the faster system differs between repetitions. After the run, a review of update latency identified a contiguous time window. Every run with plan orders 29 to 79 (51 runs, started between 16:18 and 17:34), and no run outside that range, had an update P50 more than 1.35 times the system's typical value (Section IV-H6). These runs were flagged, not excluded. The primary analysis uses all accepted runs, and a sensitivity analysis repeats the same statistics without the window runs. A result is reported without qualification only if it holds in both analyses; otherwise the difference is stated.

## K. Bulk-Insertion Experiment (E3) Design

E3 used the testbed and settings of E2.

**Methods and factors.** Three insertion methods were evaluated:
- PostgreSQL multi-row `INSERT`, with one statement per batch.
- PostgreSQL `COPY`, with one operation per batch.
- MongoDB `insert_many` with unordered execution.

Each PostgreSQL batch was committed individually, and each MongoDB batch was acknowledged with the `{w: 1, j: true}` write concern of E1. The factors were:
- batch sizes of 100 and 1,000 documents;
- the nine E1 combinations of size and depth;
- two index states: primary key only, or the PG-1 or MG-1 index of E2, created on the empty table or collection before insertion.

These factors form 36 cells. Each method was run three times per cell, giving 324 planned runs. Run order followed the repetition-major scheme of E2, with its own seeded shuffle.

**Document counts.** The number of documents per cell was set from a one-repetition calibration at 20,000 documents, which was not included in the results. In calibration, the timed insertion lasted 0.32 to 8.06 s. For each cell, the count was chosen so that the fastest of its three methods would need at least 10 s, with a 20% margin, rounded up to a multiple of 10,000. The resulting counts range from 40,000 to 760,000 documents. All methods and both systems in a cell used the same count. Because each cell was calibrated separately, counts differ between cells, including between the two index states of the same size, depth and batch size in 15 of the 18 such groups. The 10 s target served measurement stability and was not a validity criterion; runs that ended below it were retained (Section IV-I1).

**Timing.** Documents were generated outside the timer. The timer enclosed each batch's serialization and write call, and the insertion time is the sum of the batch times. The insertion rate is reported in documents per second, and the data rate in MB/s of compact JSON document bytes. After insertion, the identifiers and the full content of the inserted documents were validated, and storage sizes were recorded. The table or collection was then dropped.

**Validity and retries.** E3 applied E1's validity checks, including the swap rule: any swap activity during the measured interval rejects the run. The first 151 runs of the plan were executed in one pass, which ended when rejections exceeded 5% of the planned runs, the predefined stop condition. The remaining runs were executed in a continuation with two additions:
- Before each run, the runner waited until available memory was stable (change below 50 MiB) and no swap-out occurred over two consecutive 5 s samples, for at most 60 s.
- After the main pass, every plan position without an accepted run was retried once, with no further retries.

Rejected runs were kept in the raw data and are compared with the accepted runs in a supplementary table. E3 ran from 11 to 12 December 2026. The first pass used benchmark code commit `bd4124a`, and the continuation used commit `b523731`, which added the settle wait and the retry procedure.
