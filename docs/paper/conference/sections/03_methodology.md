# III. METHODOLOGY

## A. Experimental Design

Three experiments share one testbed, one benchmark framework and one dataset generator (Table I, Fig. 1). E1 measures primary-key point reads and updates. E2 measures equality queries with secondary indexes. E3 measures bulk insertion. Each run used one database system at a time, and both systems received identical data and identical operation schedules.

TABLE I: Design summary of the three experiments

| | E1: point reads and updates | E2: secondary indexes | E3: bulk insertion |
|---|---|---|---|
| Operations | Primary-key reads and size-preserving updates | Equality queries Q1 (`category`) and Q2 (`category` + `region`); timed index build; 5,000 updates with the index present | Batched insertion: PostgreSQL multi-row `INSERT`, PostgreSQL `COPY`, MongoDB `insert_many` (unordered) |
| Factors and levels | Size 1, 4, 16 KiB × depth 1, 3, 5 × workload C, B, A (read:update 100:0, 95:5, 50:50) | Six datasets: {1, 16 KiB} × {d1, d5} with 20,000 documents; 1 KiB × {d1, d5} with 200,000 documents. Seven index configurations (Table IV) | Batch 100 or 1,000 documents × nine size–depth combinations × index none or PG-1/MG-1; 36 cells |
| Documents | 20,000 per dataset | 20,000 or 200,000 | 40,000 to 760,000 per cell (calibrated per cell) |
| Repetitions | 3 per system | 5 (20,000) or 3 (200,000) | 3 per method |
| Runs | 162, all accepted | 182, all accepted | 324 planned; 346 attempts; 320 accepted |
| Run order | Shuffled cell plan (seed 42); repetitions of a cell consecutive; engine order alternated | Repetition-major; cells shuffled per repetition (seed 42 + repetition); engine order alternated | Repetition-major with its own seeded shuffle |
| Date; code commit | 6 Dec. 2026; `bc34826` | 11 Dec. 2026, 15:37–19:28; `bd4124a` | 11–12 Dec. 2026; `bd4124a`, continuation `b523731` |

![Fig. 1. Testbed and per-run procedure of E1, E2 and E3. Shaded steps contain the timed measurement. Only the engine under test was running during a run.](../../figures/fig_method_procedure.png)

## B. Testbed and Configuration

Table II lists the testbed. Both systems ran in Docker inside WSL2 on one laptop, without container resource limits. Before each run, the other engine's container was stopped, and the engine under test was checked for readiness and verified to be the only running database container. The client connected through `127.0.0.1`.

TABLE II: Testbed and configuration

| Item | Setting |
|---|---|
| Hardware | Lenovo laptop, AMD Ryzen 5 5600H (12 logical CPUs), 16 GiB RAM |
| Operating system | Windows 11; Ubuntu 24.04.5 LTS in WSL2 (about 6.70 GiB memory and 2 GiB swap visible) |
| Containers | Docker Engine 29.10.1 inside WSL2; Docker Desktop closed; no CPU or memory limits |
| Database versions | PostgreSQL 19.0 (`postgres:19.0-bookworm`); MongoDB 8.0.18 (`mongo:8.0.18`) |
| Client | Python 3.12.3, one worker in a closed loop; psycopg 3.3.9; PyMongo 4.20.2 |
| PostgreSQL durability | `fsync`, `synchronous_commit` and `full_page_writes` on (verified); autocommit, `read committed`; each update committed individually |
| MongoDB durability | Write concern `{w: 1, j: true}` for loading, updates and insertion; single-document requests without transactions or sessions |
| PostgreSQL cache and planner | `shared_buffers` 128 MB (default) [23]; `effective_cache_size` 4 GB (default; a planner estimate that allocates no memory) [24]; `max_parallel_workers_per_gather` 0 |
| MongoDB cache | WiredTiger cache about 2.85 GiB, consistent with the documented default of 50% of (RAM − 1 GB) [5] applied to the memory visible in WSL2 |
| Other defaults | Autovacuum on; psycopg prepares statements on the server after five executions (PyMongo has no equivalent); MongoDB `simple` collation |
| Index builds (E2, E3) | PostgreSQL `maintenance_work_mem` 64 MB, up to two parallel workers; MongoDB 200 MB index-build memory |
| Added in E2 and E3 | PostgreSQL `track_wal_io_timing` on (reset afterwards); `/proc/diskstats` of the WSL2 disks at 1 s; write-ahead log and journal counters per measured phase; PostgreSQL buffer counters (E2) |

A timed read returned only the document body: PostgreSQL ran `SELECT doc FROM <table> WHERE id = $1`, and MongoDB ran `find_one` with the projection `{_id: 0}`. In E1, PostgreSQL stored each document in a JSONB column with a `BIGINT` primary key and no other index, and MongoDB used `Int64` identifiers and its default `_id_` index. Both durability configurations require acknowledgment after the write-ahead log or journal flush.

## C. Datasets

A deterministic streaming generator (seed 42) produced all datasets, and both systems received identical logical content. Document size is the length of the compact UTF-8 JSON body, excluding the identifier; every document matched its target of 1,024, 4,096 or 16,384 bytes exactly. The BSON encoding is slightly larger. Nesting depth is the number of object levels; arrays of scalars add no level.

Every level holds `name`, `seq`, `active`, a three-word `tags` array and a `text` string, and every level except the deepest holds the link to the next level (Fig. 2). The deepest level also holds `category`, `region`, `score`, `status` and `counter`. Depth therefore sets the number of objects, keys and values, and the path length to the query and update fields (Table III). The bytes left after this structure are split equally among the `text` fields, so document size changes only the length of the `text` strings.

![Fig. 2. Document structure at depth 1 and depth 5. Query fields (`category`, `region`) and updated fields (`status`, `counter`) lie at the deepest level.](../../figures/fig_document_structure.png)

TABLE III: Dataset structure

| Depth | Objects | Keys | Scalar values (incl. array elements) | Path of `category` |
|---|---|---|---|---|
| 1 | 1 | 10 | 12 | `category` |
| 3 | 3 | 22 | 26 | `l2.l3.category` |
| 5 | 5 | 34 | 40 | `l2.l3.l4.l5.category` |

| Size | `text` bytes per level, depth 1 | depth 3 | depth 5 |
|---|---|---|---|
| 1 KiB | 847 (832–863) | 217 (207–227) | 91 (83–98) |
| 4 KiB | 3,919 (3,904–3,935) | 1,241 (1,231–1,251) | 705 (697–713) |
| 16 KiB | 16,207 (16,192–16,223) | 5,337 (5,327–5,347) | 3,163 (3,155–3,170) |

Notes: `text` lengths are the median (min–max) over all levels of the 20,000 documents of each E1 dataset. `category` has 1,000 and `region` 20 distinct values, evenly distributed; Q1 therefore selects 0.1% and Q2 0.005% of the documents.

The update workload used three operations: changing `status`, setting `counter` and incrementing `counter`. All three preserve the compact JSON and BSON sizes exactly. PostgreSQL used `jsonb_set`; MongoDB used update operators and an update pipeline. Physical storage can still change: in PostgreSQL, the run diagnostics recorded dead tuples and growth of the out-of-line TOAST storage [4] during update workloads.

## D. E1: Primary-Key Workloads

Each workload uses blocks of 20 operations: 20 reads in Workload C, 19 reads and one update in B, and 10 reads and 10 updates in A. Schedules were generated deterministically with a BLAKE2b-based procedure. Document identifiers were drawn uniformly, update positions within a block by a seeded permutation, and update types in a fixed cycle. Warm-up and measured schedules used separate salts, so the warm-up was not a prefix of the measured sequence. Both systems and all repetitions ran identical schedules.

The operation count N was calibrated once, on 4 KiB, depth-3 data, with one provisional run per engine and workload. MongoDB was slower in all three workloads. N was set so that the slower engine would need at least 60 s, with a 10% margin (N = ⌈60 × slower rate × 1.10⌉, rounded up to a multiple of 20). The warm-up length was W = max(1,000, ⌈N/10⌉), also rounded to a multiple of 20 (Table A1). The values were approved before any measured run and applied unchanged. Measured phases lasted 43.6 to 154.1 s. The calibration runs are not part of the results.

Each run reloaded and validated the dataset, stabilized the engine (PostgreSQL `VACUUM (ANALYZE)` and `CHECKPOINT`; MongoDB `fsync`), ran a warm-up with the measured workload's ratio and then the measured schedule on the same connection (Fig. 1). Loading used batches of 1,000 documents and was not timed. The warm-up updates remained in the database at the start of the measured phase. Engine order within a cell was PostgreSQL first in repetitions 1 and 3 and MongoDB first in repetition 2. This reload protocol was preferred over restoring the modified fields with untimed writes, because reloading leaves no residual update churn; the choice rests on this mechanism and on preliminary PostgreSQL 16 evidence.

## E. E2: Secondary Indexes

E2 used the E1 configuration (Table II). Its six datasets place the two sizes on either side of the change in PostgreSQL's physical storage that E1 recorded between 1 and 4 KiB (Section IV-C). The 200,000-document datasets test a larger collection with the same selectivities. At about 200 MiB of document data, their PostgreSQL table exceeds the 128 MB `shared_buffers`, as in E1 at 16 KiB. Table IV lists the seven index configurations. Each run built one configuration on a freshly loaded dataset.

TABLE IV: E2 index configurations

| Configuration | Index | Query form | Counterpart |
|---|---|---|---|
| PG-0 | Primary key only (baseline) | Path extraction | MG-0 |
| PG-1 | B-tree on `category`, extracted as text with `#>>` and collation `"C"` | Path extraction | MG-1 |
| PG-2 | Compound B-tree on `category`, `region` (same expressions) | Path extraction | MG-2 |
| PG-GIN | GIN `jsonb_path_ops` on the whole document [2], [9] | Containment (`doc @> ...`) | none |
| MG-0 | `_id_` only (baseline) | `find` | PG-0 |
| MG-1 | Single-field index on `category` | `find` | PG-1 |
| MG-2 | Compound index on `category`, `region` | `find` | PG-2 |

Q1 selects one `category` value and returns 20 documents at 20,000 and 200 at 200,000. Q2 selects a `category`–`region` pair and returns 1 and 10 documents. Each query kind used 100 generator parameters. Every query returned the identifier and the full document in identifier order (PostgreSQL `ORDER BY id`; MongoDB `sort({_id: 1})`). The identifiers returned in the first measured round were checked against the generator's expected results.

Before measurement, the plan of all 200 query parameters was recorded: in PostgreSQL with `EXPLAIN (FORMAT JSON)` and the generic plan a prepared statement may switch to, and in MongoDB with `explain` at `executionStats`. An indexed run was valid only if every plan used its own index, and a baseline run only if every plan was a full scan. Index use was never forced. In the baselines, PostgreSQL ran a sequential scan and a sort, whereas MongoDB walked the `_id_` index, which returns documents in identifier order without a sort.

After a timed build (PostgreSQL `CREATE INDEX` followed by an untimed `ANALYZE`; MongoDB `createIndex`) and the plan assertion, indexed runs executed one warm-up round and 20 measured rounds of the 100 Q1 and 100 Q2 parameters (2,000 queries per kind). Baselines executed 10 warm-up queries and 2 rounds per kind (200 queries), so only their P50 and P95 are reported. An update phase then applied 500 warm-up and 5,000 measured updates of the E1 mix with the index present. PG-1, PG-2, MG-1 and MG-2 do not index `status` or `counter`, but PG-GIN indexes every value, including both. Update overhead is the median update P50 with an index divided by that of the same system's baseline on the same dataset. The number of PostgreSQL heap-only tuple (HOT) updates was recorded.

## F. E3: Bulk Insertion

E3 used the E2 configuration. Each PostgreSQL batch was committed individually, and each MongoDB batch was acknowledged with `{w: 1, j: true}`. In the index state, the PG-1 or MG-1 index was created on the empty table or collection before insertion. Documents were generated outside the timer. The timer enclosed each batch's serialization and write call, and the insertion time is the sum of the batch times. The rate is reported in documents per second. After insertion, the identifiers and full content were validated, storage sizes were recorded, and the target was dropped.

Document counts came from a one-repetition calibration at 20,000 documents, excluded from the results, in which the timed insertion lasted 0.32 to 8.06 s. Each cell's count was chosen so that its fastest method would need at least 10 s, with a 20% margin, rounded up to a multiple of 10,000. All methods and both systems in a cell used the same count. Counts differ between cells, including between the two index states of the same size, depth and batch size in 15 of the 18 such groups. The 10 s target served measurement stability and was not a validity criterion.

The first 151 runs ended when rejections exceeded 5% of the planned runs, the predefined stop condition. A continuation ran the remaining runs with two additions. Before each run, it waited, for at most 60 s, until available memory changed by less than 50 MiB and no swap-out occurred over two consecutive 5 s samples. After the main pass, every plan position without an accepted run was retried once. One continuation run was interrupted by a process termination before it recorded any data and was run again as a normal run, not as a retry. Rejected runs were kept in the raw data (Table A5).

## G. Measurement, Validation and Analysis

Latency is client-observed: a high-resolution counter enclosed each request, including transmission, server execution, commit acknowledgment for writes and driver decoding (JSON text in psycopg, BSON in PyMongo). Generation, schedule evaluation, request construction, loading, connection setup, stabilization, warm-up, validation and logging were excluded. Throughput is the number of measured operations divided by the measured-loop wall-clock time; with one closed-loop worker, it is closely tied to mean latency. Percentiles use NumPy's linear method and were reported only for groups of at least 200 (P95) or 1,000 (P99) operations, which every E1 group met. A monitor sampled memory, swap, host and client CPU, disk activity and container resources every second. Database diagnostics were collected outside the measured window. Background activity, such as autovacuum and checkpoints, was left enabled and recorded.

Predefined checks covered dataset integrity, identifiers and content, operation errors, update match counts, sampled read correctness, final state, session settings, memory and swap, monitoring and container exclusivity. Any swap activity during the measured interval rejected a run. A run would have been flagged for review if client CPU exceeded 90% in more than 10% of samples or, in E1, if the measured phase was shorter than 30 s; no E1 run was flagged. Records from an earlier test incident were quarantined and excluded.

Results are summarized by the median and the minimum–maximum range across repetitions. Latency values are medians of the per-run percentiles; percentiles were not pooled. The E1 PostgreSQL/MongoDB ratio is the ratio of the median throughputs. For E2 and E3, a reported ratio is the median of the paired per-repetition ratios, with their minimum and maximum. A comparison is inconclusive when the faster system differs between repetitions. The original specification requested means, standard deviations, 95% t-intervals and a coefficient-of-variation screen; the median and range are used instead, and no inferential or significance claims are made. E1 cells with a throughput range, (max − min)/median, above 10% were investigated with the existing records, without further repetitions.

A post-run review of E2 found that every run with plan orders 29 to 79 (51 runs, started between 16:18 and 17:34), and no other run, had an update P50 more than 1.35 times its system's typical value (Section IV-F). These window runs were flagged, not excluded. The primary analysis uses all accepted runs, and a sensitivity analysis repeats it without the window runs (Table A4). A result is stated without qualification only if it holds in both.
