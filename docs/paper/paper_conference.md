# PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy

[Author details to be added]


# Abstract

PostgreSQL JSONB and MongoDB store semi-structured documents, but the reviewed direct comparisons do not vary document characteristics, indexing and workload as controlled factors. Three experiments ran PostgreSQL 19.0 and MongoDB 8.0.18 on identical generated data with one client. E1 varied document size (1–16 KiB), nesting depth (1–5) and read-to-update ratio for primary-key operations (162 runs). E2 compared single-field, compound and GIN indexes on two equality queries (182 runs), E3 three bulk-insertion methods (320 accepted runs). In read-only and read-mostly workloads, PostgreSQL had higher throughput in every configuration and repetition (median ratios 1.24–1.47, narrowing as documents grew); five of nine update-heavy configurations were inconclusive. With compound indexes, PostgreSQL had the lowest two-field query latency in every dataset; a single-field index raised that latency by a larger factor than in MongoDB. Full scans favored PostgreSQL at 1 KiB, MongoDB at 16 KiB. The GIN index was 9 to 85 times larger than the compound B-tree index. No tested index visibly changed median update latency, including GIN, which alone covered the updated fields. Bulk insertion favored MongoDB at 1 KiB with 1,000-document batches; many larger-size comparisons were inconclusive. Differences depend on workload, percentile, index coverage and document size; neither system is generally superior.

**Index Terms**—Benchmarking, document databases, indexing, JSONB, MongoDB, NoSQL, performance evaluation, PostgreSQL, semi-structured data.


# I. INTRODUCTION

Applications that manage semi-structured data face schemas that change over time, for example through new requirements, error corrections or regulations [1]. Two kinds of systems serve them. PostgreSQL, a relational system, stores JSON documents in its JSONB type, a decomposed binary format that supports querying and indexing of document contents [2]. MongoDB, a document database, stores records as BSON documents with flexible, nested structure and native operations on individual fields [3]. The two systems differ in data representation, storage engine, query processing and indexing [2]–[8], and these differences may affect performance as documents and workloads change.

A system that performs well on small, flat documents may behave differently when documents grow or become deeply nested. Read-intensive workloads may behave differently from workloads with frequent updates, and indexing choices affect query time and storage, particularly for fields inside nested documents. A choice between the two systems therefore needs controlled evidence, not only their database category or architectural descriptions. Section II shows that the reviewed direct comparisons do not vary document size, nesting depth, indexing and workload as controlled factors on identical data.

This paper evaluates PostgreSQL JSONB and MongoDB under such controlled conditions, to identify performance trade-offs that can inform database selection. Three research questions guide it:
- **RQ1:** How do document size and nesting depth affect insertion, read, and update performance in PostgreSQL JSONB and MongoDB?
- **RQ2:** How do different indexing strategies influence query performance and storage overhead in PostgreSQL JSONB and MongoDB?
- **RQ3:** How do different read-to-update workload ratios affect the performance of PostgreSQL JSONB and MongoDB?

Three experiments on one testbed address them. E1 measures primary-key point reads and updates for 1, 4 and 16 KiB documents at nesting depths 1, 3 and 5, under read-only, read-mostly and update-heavy workloads; it addresses the read and update parts of RQ1, and RQ3. E2 compares secondary-index configurations for equality queries on one and two fields, with index size, build time and update latency; it addresses RQ2. E3 compares bulk-insertion methods across sizes, depths, batch sizes and index states; it addresses the insertion part of RQ1.

The contributions are:
1. A benchmark framework that runs both systems on identical, deterministically generated datasets with logically equivalent operations, identical schedules and explicit durability settings. It validates the stored data in every run and checks the plan of every indexed query.
2. A factor-based evaluation of document size and nesting depth for reads and updates (E1), insertion (E3) and index size (E2).
3. A comparison of single-field, compound and GIN indexes at two selectivities and two collection sizes, with index size, build time and update latency (E2).
4. An evaluation of read-only, read-mostly and update-heavy workloads (E1).
5. An analysis that reports run-to-run variability, inconclusive comparisons and a time-clustered latency elevation, with a sensitivity analysis, rather than single summary figures.

The findings describe trade-offs within the tested conditions; they do not establish that either system is generally superior. Section II reviews related work, Section III describes the methodology, and Section IV reports the results. Section V interprets them, Section VI states the threats to validity, and Section VII concludes.


# II. BACKGROUND AND RELATED WORK

## A. JSONB in PostgreSQL

PostgreSQL provides two JSON types [2]. The `json` type stores the input text, which is reparsed on each use; `jsonb` stores a decomposed binary format that is slightly slower to input but significantly faster to process [2]. When a row is wider than `TOAST_TUPLE_THRESHOLD` (normally 2 kB), TOAST compresses large field values and/or moves them out of line [4]. Larger `jsonb` documents may therefore be stored compressed or outside the main row.

Two index types matter here. A GIN index stores and searches element values (keys) extracted from composite items [9]. Its `jsonb_path_ops` operator class creates one entry per value, as a hash of the value and the keys leading to it. It supports containment (`@>`) and `jsonpath` matching and is usually much smaller than the default `jsonb_ops` class [2]. A B-tree index can instead be defined on an expression that extracts one attribute, such as `(doc ->> 'category')` [10]. Such expression indexes must be recomputed on every insertion and every update that is not a heap-only tuple (HOT) update [10]. Which index a query can use depends on its operators and expressions [2], [10].

## B. BSON in MongoDB

MongoDB stores BSON documents whose field values may be embedded documents or arrays, addressed with dot notation. Every collection has a unique `_id` index [3]. The default WiredTiger engine applies document-level concurrency control and, by default, Snappy block compression to collections and prefix compression to indexes [5]. The same logical documents can therefore occupy different amounts of storage in the two systems. MongoDB offers single-field indexes, including on embedded fields [6], and compound indexes, whose field order determines which queries they support [11]; an index on an array field becomes multikey [12]. Each index adds write overhead: an insert adds keys to every index, and an update maintains the indexes whose keys it affects [13].

## C. Indexing Strategies

The two systems' index mechanisms are not equivalent. A GIN index covers the content of whole documents, whereas MongoDB indexes are defined on named fields; MongoDB wildcard indexes, which cover arbitrary fields, are outside our scope [6]. E2 treats a PostgreSQL B-tree expression index on an extracted attribute [10] as the counterpart of a MongoDB index on the same field. This pairing is a methodological choice, not an equivalence established by the documentation, and the two index types are maintained differently [10], [13]. E2 therefore pairs configurations that serve the same query, and adds a GIN index that has no MongoDB counterpart (Section III-E).

Two recent studies address JSON in PostgreSQL alone. Abbasi et al. [14] examined `json` and `jsonb` for querying and data management. Zolotukhina [15] evaluated B-tree, GIN and BRIN indexes in PostgreSQL 15.2 on 50,000 to 5,000,000 rows with a `jsonb` attribute queried by containment. B-tree indexes were versatile, GIN supported containment but was costly to maintain under UPDATE and INSERT, and GIN produced the largest index at the largest volume; repetitions and variability were not reported. These studies indicate that an index should be judged by query latency together with its size and write cost [13], [15].

## D. Benchmarking Practice

YCSB [16] defines core workloads for cloud serving systems, including update-heavy A (50% reads, 50% updates), read-heavy B (95% reads, 5% updates) and read-only C, all with Zipfian record selection. Raasveldt et al. [17] show that benchmark results can be biased, by accident or on purpose, and list pitfalls such as non-reproducible experiments, systems doing different work and ignored preprocessing time. Configuration matters as well. With YCSB on Cassandra, MongoDB and Redis in a multi-region cloud, Ferreira et al. [18] found that strong consistency settings cut Cassandra's throughput by up to 95% and made Redis execution times more than 20 times longer in specific workloads. The metric matters too. Fotache et al. [19] compared PostgreSQL/Citus and MongoDB clusters of 3 to 9 nodes on TPC-H data (0.01 and 0.1 GB, denormalized to JSON for MongoDB) by whether 296 queries completed within a 10-minute timeout, not by execution time. Belloni et al. [20] specified DeepBench, a benchmark for nested JSON data with configurable document size, concurrency and nesting, and evaluated document stores with a prototype.

E1 uses the read-to-update proportions of YCSB workloads A, B and C [16] for primary-key operations, but selects documents uniformly and varies document size and nesting depth as controlled factors. Because the systems maintain indexes differently on update [10], [13], their relative performance may change with the update share; throughput and latency are therefore reported together.

## E. Direct Comparisons

Urnikienė et al. [21] compared the read performance of PostgreSQL 17.5 and MongoDB 7.0.14 for e-commerce filtering and analytical queries. They used identical synthetic data of up to 300,000 products on one resource-constrained host, with default configurations and mostly non-indexed data. PostgreSQL, with a normalized relational schema, had 65–80% shorter execution times for multi-criteria queries and was 1.6 to 15.1 times faster for complex analytical queries, whereas MongoDB used about 33% less disk space. A minimal indexed validation showed the same trends. The authors name broader indexing strategies and write-intensive workloads as future work. Document size, nesting depth and the read-to-update ratio were not varied.

Pandiangan and Tjahjono [22] compared PostgreSQL 17 (JSONB) and MongoDB 8.0 on 150,346 nested Yelp documents. Each system ran in a Docker container limited to 2 CPU cores and 2 GB of RAM behind a FastAPI service, at 5 to 512 concurrent virtual users with three repetitions. Both performed equally under light load; beyond saturation, PostgreSQL had lower 99th-percentile latency (1,683 versus 3,022 ms at 512 users) and higher throughput. PostgreSQL used sequential scans instead of its expression indexes in the main runs, so the plans were not equivalent. The documents were medium-sized and shallow, with no flat control, so the effect of nesting could not be separated, and the authors state that their results describe complete application stacks rather than the formats alone.

## F. Research Gap

The recent studies reviewed above, published in 2025 and 2026 [14], [15], [18], [19], [21], [22], show that measured performance depends on data, workload and configuration, and the direct comparisons among them show that the relative performance of the two systems varies with these conditions [19], [21], [22]. Their objectives differ: analytical reads on mostly non-indexed data [21], application-level concurrency on one nested dataset [22], JSON within PostgreSQL only [14], [15], consistency in distributed NoSQL systems [18] and query completion in clusters [19]. DeepBench treats size and nesting as scale levels [20], but none of the reviewed direct comparisons varies document size and nesting depth as controlled factors on identical data, or combines them with varied read-to-update ratios, paired index configurations and insertion methods. Only [22] indexed the same fields in both systems, with one configuration per system plus a PostgreSQL sensitivity test; none compares alternative `jsonb` indexing strategies with MongoDB single-field and compound indexes on a common query set. Two studies name related open questions: write-intensive workloads and broader indexing [21], and the effect of nesting [22]. The review covers recent studies and is not exhaustive, so the gap is stated relative to it.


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

![Fig. 1. Testbed and per-run procedure of E1, E2 and E3. Shaded steps contain the timed measurement. Only the engine under test was running during a run.](figures/fig_method_procedure.png)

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
| Other defaults | Autovacuum on; psycopg prepares statements on the server after five executions (MongoDB has no server-side prepared statements); MongoDB default `simple` (binary) collation |
| Index builds (E2, E3) | PostgreSQL `maintenance_work_mem` 64 MB, up to two parallel workers; MongoDB 200 MB index-build memory |
| Added in E2 and E3 | PostgreSQL `track_wal_io_timing` on (reset afterwards); `/proc/diskstats` of the WSL2 disks at 1 s; write-ahead log and journal counters per measured phase; PostgreSQL buffer counters (E2) |

A timed read returned only the document body: PostgreSQL ran `SELECT doc FROM <table> WHERE id = $1`, and MongoDB ran `find_one` with the projection `{_id: 0}`. In E1, PostgreSQL stored each document in a JSONB column with a `BIGINT` primary key and no other index, and MongoDB used `Int64` identifiers and its default `_id_` index. Both durability configurations require acknowledgment after the write-ahead log or journal flush.

## C. Datasets

A deterministic streaming generator (seed 42) produced all datasets, and both systems received identical logical content. Document size is the length of the compact UTF-8 JSON body, excluding the identifier; every document matched its target of 1,024, 4,096 or 16,384 bytes exactly. The BSON encoding is slightly larger. Nesting depth is the number of object levels; arrays of scalars add no level.

Every level holds `name`, `seq`, `active`, a three-word `tags` array and a `text` string, and every level except the deepest holds the link to the next level (Fig. 2). The deepest level also holds `category`, `region`, `score`, `status` and `counter`. Depth therefore sets the number of objects, keys and values, and the path length to the query and update fields (Table III). The bytes left after this structure are split equally among the `text` fields, so document size changes only the length of the `text` strings.

![Fig. 2. Document structure at depth 1 and depth 5. Query fields (`category`, `region`) and updated fields (`status`, `counter`) lie at the deepest level.](figures/fig_document_structure.png)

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

The operation count N was calibrated once, on 4 KiB, depth-3 data, with one provisional run per engine and workload. MongoDB was slower in all three workloads. N was set so that the slower engine would need at least 60 s, with a 10% margin (N = ⌈60 × slower rate × 1.10⌉, rounded up to a multiple of 20). The warm-up length was W = max(1,000, ⌈N/10⌉), also rounded to a multiple of 20 (Table A1). The values were fixed before any measured run and applied unchanged. Measured phases lasted 43.6 to 154.1 s. The calibration runs are not part of the results.

Each run reloaded and validated the dataset, stabilized the engine (PostgreSQL `VACUUM (ANALYZE)` and `CHECKPOINT`; MongoDB `fsync`), ran a warm-up with the measured workload's ratio and then the measured schedule on the same connection (Fig. 1). Loading used batches of 1,000 documents and was not timed. The warm-up updates remained in the database at the start of the measured phase. Engine order within a cell was PostgreSQL first in repetitions 1 and 3 and MongoDB first in repetition 2. This reload protocol was preferred over restoring the modified fields with untimed writes, because reloading leaves no residual update churn; the choice rests on this mechanism.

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

Predefined checks covered dataset integrity, identifiers and content, operation errors, update match counts, sampled read correctness, final state, session settings, memory and swap, monitoring and container exclusivity. Any swap activity during the measured interval rejected a run. A run would have been flagged for review if client CPU exceeded 90% in more than 10% of samples or, in E1, if the measured phase was shorter than 30 s; no E1 run was flagged.

Results are summarized by the median and the minimum–maximum range across repetitions. Latency values are medians of the per-run percentiles; percentiles were not pooled. The E1 PostgreSQL/MongoDB ratio is the ratio of the median throughputs. For E2 and E3, a reported ratio is the median of the paired per-repetition ratios, with their minimum and maximum. A comparison is inconclusive when the faster system differs between repetitions. With three to five repetitions and skewed latency distributions, means, standard deviations and t-intervals would not be reliable, so medians and ranges are reported and no inferential or significance claims are made. E1 cells with a throughput range, (max − min)/median, above 10% were investigated with the existing records, without further repetitions.

A post-run review of E2 found that every run with plan orders 29 to 79 (the run's position in the randomized execution plan), and no other run, had an update P50 more than 1.35 times its system's typical value (Section IV-F); these 51 runs started between 16:18 and 17:34. These window runs were flagged, not excluded. The primary analysis uses all accepted runs, and a sensitivity analysis repeats it without the window runs (Table A4). A result is stated without qualification only if it holds in both.


# IV. RESULTS

Values are medians over repetitions with min–max ranges; ratios above 1.0 favor PostgreSQL.

## A. E1: Read-Only and Read-Mostly Workloads

PostgreSQL had higher median throughput than MongoDB in all nine cells of Workload C and all nine of Workload B (Fig. 3). It was also faster in every one of the 27 paired repetitions of each workload (Fig. 4). The ratio of median throughputs was 1.242 to 1.471 in C and 1.267 to 1.433 in B. The per-repetition ratios were 1.089 to 1.477 in C and 1.249 to 1.443 in B. The lowest value, at 16 KiB and depth 1 in C, came from MongoDB's third repetition, which was faster than its other two.

![Fig. 3. Throughput versus document size for Workloads C, B and A. Lines connect cells of equal nesting depth (solid: depth 1, dashed: depth 3, dotted: depth 5; filled markers: depth 1). Points: median of three repetitions; bars: range of the three repetitions. The size axis is logarithmic (base 2). Note the different y-axis ranges per workload.](../../results/e1/figures/fig1_throughput_by_size.png)

The advantage narrowed as documents grew. In C, the ratio was 1.453 to 1.471 at 1 KiB, 1.327 to 1.350 at 4 KiB and 1.242 to 1.273 at 16 KiB; in B, it was 1.423 to 1.433, 1.319 to 1.340 and 1.267 to 1.281.

PostgreSQL had lower P50, P95 and P99 read latency in every cell of both workloads (Fig. 5). In Workload B, it also had lower update latency at all three percentiles in all nine cells (Fig. 6); at P95, MongoDB's update latency was 1.70 to 2.07 times PostgreSQL's. No Workload B cell had a throughput range above 10%; the largest was 3.89% (MongoDB, 16 KiB, depth 3).

![Fig. 4. PostgreSQL/MongoDB throughput ratio for all 27 cells. Black bar: ratio of the median throughputs; open grey markers: ratio within each repetition (circle, triangle, diamond = repetitions 1, 2, 3). Dashed line: parity (1.0); values above 1.0 mean PostgreSQL was faster. Shaded cells: the faster engine differs between repetitions.](../../results/e1/figures/fig3_throughput_ratio.png)

![Fig. 5. Read latency (P50, P95, P99) per cell for Workloads C (top), B (middle) and A (bottom). Points: median of the three per-run percentiles; bars: their range. Linear y-axis starting at zero.](../../results/e1/figures/fig4_read_latency.png)

## B. E1: Update-Heavy Workload

Workload A varied much more across cells and repetitions. The ratio of median throughputs was 0.807 to 1.705: above 1.0 in the six cells at 1 and 4 KiB, and below 1.0 in the three cells at 16 KiB (0.807, 0.926 and 0.922 at depths 1, 3 and 5). PostgreSQL was faster in all three repetitions in four cells: 1 and 4 KiB at depths 3 and 5. In the other five cells, the faster system changed between repetitions, so they are inconclusive (Table V; shaded in Figs. 4 and 7). Each 16 KiB cell had one repetition in which PostgreSQL was faster. At depth 3, for example, the per-repetition ratios were 0.926, 1.004 and 0.773, and the second repetition favored PostgreSQL slightly (405.1 versus 403.5 ops/s). None of the 16 KiB cells therefore shows MongoDB conclusively faster.

TABLE V: Per-repetition throughput in the inconclusive Workload A cells

| Cell | PostgreSQL, rep 1 / 2 / 3 (ops/s) | MongoDB, rep 1 / 2 / 3 (ops/s) | PG/Mongo ratio, rep 1 / 2 / 3 |
|---|---|---|---|
| 1 KiB, depth 1 | 1,316.6 / 1,288.1 / 610.5 | 1,035.2 / 1,032.0 / 856.7 | 1.272 / 1.248 / 0.713 |
| 4 KiB, depth 1 | 1,212.1 / 1,189.8 / 618.8 | 698.0 / 918.0 / 632.9 | 1.736 / 1.296 / 0.978 |
| 16 KiB, depth 1 | 609.5 / 872.3 / 613.2 | 675.9 / 857.8 / 759.4 | 0.902 / 1.017 / 0.807 |
| 16 KiB, depth 3 | 392.8 / 405.1 / 391.6 | 424.3 / 403.5 / 506.6 | 0.926 / 1.004 / 0.773 |
| 16 KiB, depth 5 | 723.5 / 797.9 / 708.1 | 824.8 / 734.9 / 784.3 | 0.877 / 1.086 / 0.903 |

Read latency was again lower for PostgreSQL at P50, P95 and P99 in all nine cells. Update latency depended on the percentile (Fig. 6). PostgreSQL's update P50 was lower in eight cells; the exception was 16 KiB at depth 3 (3.251 versus 2.937 ms). Its P95 was lower in eight cells; the exception was 16 KiB at depth 5 (4.265 versus 3.913 ms). Its P99 was higher in four cells: 1 KiB at depth 5 and all three 16 KiB cells. The largest gap was at 16 KiB and depth 3 (31.721 versus 12.529 ms). At 16 KiB, PostgreSQL's mean update latency (median of the per-run means) was higher at all three depths: 2.79 versus 2.09 ms at depth 1, 4.61 versus 4.13 ms at depth 3 and 2.32 versus 2.01 ms at depth 5. This held even at depths 1 and 5, where its update P50 was lower.

![Fig. 6. Update latency (P50, P95, P99) per cell for Workloads B (top) and A (bottom); Workload C has no updates. Points: median of the three per-run percentiles; bars: their range. Logarithmic y-axis because the A P99 values span 1.7–31.7 ms.](../../results/e1/figures/fig5_update_latency.png)

For both systems at every size and depth, median throughput was lowest in A and highest in C. Per-run latency records show that updates accounted for 75% to 91% of the summed request latency in A (77% to 91% for PostgreSQL, 75% to 88% for MongoDB), against 15% to 18% in B.

![Fig. 7. Individual repetitions in Workload A, by document size and depth. PostgreSQL left, MongoDB right of each depth position; marker shape = repetition (circle, triangle, diamond = 1, 2, 3); horizontal bar = median. Open PostgreSQL markers: PostgreSQL autovacuum overlapped that run's measured phase. Shaded: the faster engine differs between repetitions.](../../results/e1/figures/fig6_workload_a_variability.png)

## C. E1: Document Size and Nesting Depth

**Size.** From 1 to 16 KiB, PostgreSQL's throughput fell by 16.5% to 18.4% in C and 16.6% to 18.9% in B, and MongoDB's by 3.3% to 6.7% and 6.1% to 9.9%. Read P50 rose by 19.1% to 21.8% for PostgreSQL and 3.1% to 7.5% for MongoDB. PostgreSQL's throughput fell by 9.2% to 11.4% from 1 to 4 KiB and by 6.3% to 10.6% from 4 to 16 KiB. The first step adds 3 KiB and the second 12 KiB, so the larger loss per added KiB occurred in the first step. PostgreSQL's physical storage changed at the same step. After loading, the 1 KiB documents were held in the main table (heap 22.8–26.1 MiB, no TOAST data), whereas at 4 and 16 KiB almost all document data was in the out-of-line TOAST relation (heap 1.2 MiB; TOAST 59.5 MiB and 197.4–197.5 MiB). In Workload A, throughput changed non-monotonically with size in some depths, and all three 16 KiB cells were inconclusive, so A supports no unqualified size statement.

**Depth.** In C and B, median throughput changed little from depth 1 to depth 5: by −2.3% to −0.1% for PostgreSQL and −1.3% to +0.9% for MongoDB in C, and by −1.9% to −0.2% and −2.2% to −1.4% in B. These changes are of the same order as the repetition spread, so they show no distinct depth effect. At 16 KiB, however, depth 3 had the lowest median throughput of the three depths for both systems in all three workloads, up to 4.8% below depth 1 in C and B. The pattern is non-monotonic, is not read as a depth effect, and its cause was not determined. In A, the change from depth 1 to depth 5 varied in direction across sizes: −16.2% to +18.0% for PostgreSQL and −7.9% to +32.2% for MongoDB. The 16 KiB, depth-3 cell of A coincided with elevated update-latency episodes and large repetition differences.

## D. E1: Variability

Seven cells had a throughput range above 10% in at least one system: six in Workload A and one in C (16 KiB, depth 1). They include the five inconclusive cells. A large range did not imply an inconclusive comparison: at 1 KiB, depth 5, Workload A, PostgreSQL was faster in every repetition although both systems exceeded 10%. The records show episodes of elevated update latency in 25 of the 108 runs with updates. They occurred in both systems, clustered in time, and raised update latency for part or all of the measured phase while read latency changed much less. One MongoDB read-only repetition (16 KiB, depth 1) showed a separate whole-run read-latency shift. The cause of the episodes was not established, and no further repetitions were run.

Background activity was recorded. PostgreSQL autovacuum overlapped eight measured runs, all in 1 KiB Workload A cells (Fig. 7). Requested PostgreSQL checkpoints occurred during the measured phase only in the nine 16 KiB Workload A runs. MongoDB recorded one WiredTiger checkpoint during the measured phase in 76 runs and two in 5. None of these events separated faster from slower repetitions consistently, and they are not treated as explanations.

## E. E2: Secondary Indexes

In every indexed run, every query plan used the intended index. Table VI and Fig. 8 give the query P50 values; Fig. 9 shows index size and build time (values in Table A2). Table VI includes the 51 window runs (Section IV-F).

TABLE VI: E2 query latency, median P50 (ms)

| Dataset (window runs) | Query | PG-0 | PG-1 | PG-2 | PG-GIN | MG-0 | MG-1 | MG-2 |
|---|---|---|---|---|---|---|---|---|
| 20k, 1 KiB, d1 (11/35) | Q1 | 4.579 | 0.451 | 0.455 | 0.463 | 18.604 | 0.575 | 0.584 |
| | Q2 | 4.280 | 0.322 | **0.297** | 0.310 | 18.771 | 0.530 | 0.498 |
| 20k, 1 KiB, d5 (9/35) | Q1 | 9.643 | 0.547 | 0.550 | 0.554 | 21.581 | 0.626 | 0.643 |
| | Q2 | 9.213 | 0.326 | **0.304** | 0.308 | 21.120 | 0.536 | 0.509 |
| 20k, 16 KiB, d1 (10/35) | Q1 | 234.616 | 1.582 | 1.432 | 1.648 | 22.428 | 0.801 | 0.787 |
| | Q2 | 235.711 | 0.654† | **0.341** | 0.367 | 22.221 | 0.576† | 0.522 |
| 20k, 16 KiB, d5 (8/35) | Q1 | 239.891 | 1.539 | 1.576 | 1.878 | 34.356 | 0.902 | 0.935 |
| | Q2 | 238.684 | 0.602† | **0.349** | 0.384 | 33.877 | 0.595† | 0.536 |
| 200k, 1 KiB, d1 (4/21) | Q1 | 58.967 | 2.643† | 1.987† | 2.040 | 184.691 | 2.005† | 2.052† |
| | Q2 | 58.063 | 1.291† | **0.390** | 0.463 | 186.238 | 1.027† | 0.586 |
| 200k, 1 KiB, d5 (9/21) | Q1 | 93.959 | 4.164 | 3.332 | 4.331 | 215.913 | 2.716 | 2.920 |
| | Q2 | 87.162 | 1.622 | **0.432** | 0.747 | 213.668 | 1.054 | 0.590 |

Notes: Bold: lowest Q2 value in the dataset. †: the faster engine differs between repetitions for that PostgreSQL/MongoDB pair (inconclusive). PG-GIN has no MongoDB counterpart. Window runs: runs of the dataset in plan orders 29–79 / all its runs.

![Fig. 8. E2 query latency (median P50, log scale) per dataset and index configuration for Q1 (top) and Q2 (bottom). Bars: median over repetitions (all runs, including the window); whiskers: min–max over repetitions. Hatched: full-scan baselines; dotted: PG-GIN. †: inconclusive PostgreSQL/MongoDB pair (the faster engine differs between repetitions).](figures/fig_e2_query_latency.png)

**Full scans.** Without a secondary index, PostgreSQL was faster at 1 KiB and MongoDB at 16 KiB, in all repetitions and for both queries (Table VI). This reversal is consistent with PostgreSQL's documented out-of-line storage of large `jsonb` values [4], which E1 recorded at 4 and 16 KiB; E2 did not isolate the cost of retrieving that storage.

**Two-field query (Q2).** PG-2 had the lowest P50 of all seven configurations in every dataset and was faster than MG-2 in every repetition. At 20,000 documents and 1 KiB, PG-2 and PG-GIN were close, and PG-GIN had a lower Q2 P50 than PG-2 in one of five repetitions at depth 1 and two of five at depth 5. The single-field indexes cost more in PostgreSQL than in MongoDB. At 16 KiB, PG-1 was about 1.9 and 1.7 times PG-2, and MG-1 about 1.1 times MG-2. At 200,000 documents, the ratio was 3.3 and 3.8 for PostgreSQL and 1.8 for MongoDB at both depths. MongoDB's plans show that MG-1 examined all documents of the selected category (20 for 1 result at 20,000; 200 for 10 at 200,000), whereas MG-2 examined only the returned documents, consistent with the documented behavior of compound indexes [11]. PostgreSQL's plans used PG-1 in a bitmap heap scan; the rows it examined were not recorded.

**One-field query (Q1).** The faster system changed with document and dataset size. At 20,000 documents and 1 KiB, all three PostgreSQL indexes were faster than both MongoDB indexes in every repetition. At 16 KiB, MongoDB's indexes were faster than PostgreSQL's in every repetition. At 200,000 documents, MongoDB was faster in every repetition at depth 5, whereas both pairs were inconclusive at depth 1. At 200,000 documents and depth 5, the Q1 P99 of all five indexed configurations was 16.99 to 20.09 ms, against 2.22 to 4.77 ms at depth 1, in both systems and all three repetitions. About 1.5 queries per round of 200 exceeded 10 ms, at regular intervals and independent of the parameter. The cause was not investigated.

![Fig. 9. E2 index size (left) and median build time (right), log scales, per dataset and configuration. Whiskers: min–max over repetitions. Sizes were identical in all repetitions except one PG-GIN cell.](figures/fig_e2_index_size_build.png)

**Index size and build time.** For a given number of documents, the size of each B-tree index did not change with document size or depth (Fig. 9), although the sizes differed between the two systems (Table A2). The GIN index grew by a factor of about 3.3 from depth 1 to depth 5 (3.32 at both 20,000-document sizes, 3.24 at 200,000) and changed by less than 3% between 1 and 16 KiB. It was 9 to 85 times the size of PG-2. The documentation states that `jsonb_path_ops` creates one index item per value, including array elements [2]; depth sets the number of values (12 at depth 1, 40 at depth 5), whereas size changes only the text length (Table III). The growth is consistent with this. PostgreSQL B-tree builds took about 14 to 22 times longer at 16 KiB than at 1 KiB for indexes of equal size, whereas MongoDB's build times differed by at most 1.4 times. This is consistent with the index expression being evaluated on out-of-line documents [4], [10]; the build components were not timed. GIN builds took the longest in every dataset.

**Updates with indexes.** Excluding the window runs, update overhead was 0.95 to 1.06 for every index in all six datasets, in both systems. With all runs, it was 0.96 to 1.06 in five datasets. At 200,000 documents and depth 5 it was 0.65 to 0.72, because two of the three baseline runs of each system fell in the window. PG-GIN, whose entries every update changed, lay in the same range as the B-tree indexes (0.96 to 1.04 in the five datasets with all runs; 0.96 to 1.06 in all six without the window). The share of HOT updates fell when an index was present. Without a secondary index it was 0.49 to 0.55 at 20,000 documents and 1 KiB, 0.94 at 16 KiB and 0.07 to 0.09 at 200,000 documents; with any of the three PostgreSQL indexes it was 0.034 to 0.039, 0.000 and 0.004 to 0.008.

## F. E2: Time-Clustered Elevation and Sensitivity

The 51 runs with plan orders 29 to 79 started between 16:18 and 17:34, within a stage that ran from 15:37 to 19:28. They covered all six datasets and all seven configurations, and each had an elevated update P50. Relative to the other runs of the same dataset and configuration, their update P50 was a median 1.53 times higher (1.39 to 2.21), their indexed-query P50 1.54 times (1.24 to 2.92) and their baseline query P50 1.10 times (1.01 to 2.20). Update latency was elevated throughout each window run rather than in episodes. During the update phase, the dominant disk recorded fewer writes per second in window runs than in other runs (median 895 versus 1,403), with a higher mean write wait (0.55 versus 0.39 ms). The cause was not established.

Without the window runs (Table A4), every statement of Section IV-E holds, apart from the update-overhead difference noted there. Two classifications change. PG-1/MG-1 is no longer inconclusive for Q2 at 16 KiB and depth 1, nor for Q1 and Q2 at 200,000 documents and depth 1; MongoDB is faster in all remaining repetitions. PG-1/MG-1 for Q2 at 16 KiB and depth 5, and PG-2/MG-2 for Q1 at 200,000 documents and depth 1, remain inconclusive in both analyses.

## G. E3: Bulk Insertion

Of 346 attempts, 320 were accepted. The other 26 were rejected by the swap rule, with zero swap-in in all of them; 25 were MongoDB runs. Each of the 22 plan positions without an accepted run was retried once, and 18 retries were accepted. The four positions still missing are MongoDB runs at 16 KiB and depth 3. The cell with batch 1,000 and no index therefore has no MongoDB result, and the cell with batch 100 and the index has two MongoDB repetitions. The rejected runs' rates were close to those of the accepted runs of the same cell and method (median ratio 1.06, range 0.77 to 1.36, 20 runs; Table A5). Insertion rates rose at the larger final counts, and 86 accepted runs, in 16 cells, had a timed insertion of 4.7 to 10.0 s; they are included. Using only repetitions in which all compared runs lasted at least 10 s, no conclusive faster-engine or `COPY`-versus-`INSERT` result in these cells reversed, although 9 and 7 of them, respectively, had no such repetition. Fig. 10 shows the rates (values in Table A3).

![Fig. 10. E3 insertion rate (documents/s, median over accepted repetitions, log scale) by method, document size and depth, for each batch size and index state. Whiskers: min–max over repetitions. The second tick line gives the cell's document count, which differs between cells. †: inconclusive (the faster of the two PostgreSQL methods versus MongoDB differs between repetitions); n/a: no accepted MongoDB run; n=2: two accepted MongoDB repetitions.](figures/fig_e3_insertion_rate.png)

**Methods and batch size.** `COPY` was faster than multi-row `INSERT` in all three repetitions in 32 of 36 cells, and in two of three in the other four. At 1 KiB with batches of 1,000, MongoDB was faster than both PostgreSQL methods in all repetitions in five of six cells; the exception was depth 1 with the index, where `COPY` was faster. With batches of 100, `COPY` was faster than MongoDB in all repetitions in three 1 KiB cells, and the other three were inconclusive. At 1 KiB, every batch-size comparison favored 1,000 over 100 documents for the same method, depth and index state: by 1.23 to 1.48 times for `INSERT`, 1.42 to 2.65 for `COPY` and 2.24 to 2.72 for MongoDB, at different document counts. At 4 and 16 KiB, the faster engine varied, and six of 12 cells at 4 KiB and four of 11 comparable cells at 16 KiB were inconclusive. Of the conclusive cells, MongoDB was faster in five and PostgreSQL in one at 4 KiB, and PostgreSQL in five and MongoDB in two at 16 KiB. The batch-size ratio at these sizes was 0.88 to 2.09, with no consistent direction. Overall, 13 of the 35 cells with results for both systems were inconclusive.

**Index cost.** Only three groups used the same count in both index states, all at 4 KiB: depth 1 with batch 100 (170,000 documents), depth 1 with batch 1,000 (410,000) and depth 5 with batch 100 (200,000). The ratio of the median rate with the index to that without was 0.918, 1.043 and 0.954 for `INSERT`, 0.915, 0.913 and 1.053 for `COPY`, and 0.893, 1.016 and 1.063 for MongoDB. Only for MongoDB at depth 1 with batch 100 did all repetitions with the index fall below all repetitions without it; the other eight ranges overlapped. The index effect is not reported for the other 15 groups, whose counts differ.


# V. DISCUSSION

Explanations based on documented behavior cite their source; explanations the experiments did not test are marked unverified. Table VII bounds all statements.

## A. Workload Composition and the Update Path

PostgreSQL's E1 read latency was lower at all three percentiles in all 27 cells, so the instability of Workload A lies in the update path. Updates took 15% to 18% of request time in B but 75% to 91% in A, so the read advantage dominates C and B, whereas A is governed by update latency, where the systems were closest (PostgreSQL's update P50 was lower in eight of nine A cells, but by a smaller margin than its read P50). This explains how time was distributed, not why the update latencies differ. The update-latency episodes follow the same path: they raised update latency much more than read latency, so they affect A more than B and not C. They are not attributed here to autovacuum, checkpoints, document size or nesting depth. Both systems acknowledged each update after a log or journal flush, and WiredTiger "uses a write-ahead log (i.e. journal) in combination with checkpoints to ensure data durability" [5]. A per-update flush, whose cost the WSL2 virtual disk may affect, is a plausible contributor in both systems but is unverified; because the durability mechanisms differ, update costs need not scale alike.

## B. Document Size

The narrowing of PostgreSQL's read-side advantage (1.42–1.47 to 1.24–1.28 times) follows from its steeper loss with size, which was largest between 1 and 4 KiB, where its documents moved into out-of-line TOAST storage. The two observations coincide; E1 does not show causation. Under the default strategy, "Compression will be attempted first, then out-of-line storage if the row is still too big," and TOASTed values "will only be pulled out (if selected at all) at the time the result set is sent to the client" and, if compressed, "must be decompressed before use" [4]. Every E1 read returned the whole document, so reads at 4 and 16 KiB had to retrieve these values. MongoDB documents that data in the WiredTiger cache "is uncompressed" [5]. These differences are consistent with PostgreSQL's steeper size dependence, but no component was timed and [4] gives no costs, so TOAST's contribution was neither isolated nor quantified. Larger responses also cost more to transmit and decode in the drivers, which was not measured separately. For updates, the TOAST exemption for unchanged out-of-line values [4] did not apply, because every E1 update changed the document, and TOAST storage grew during update workloads; the cost was not measured.

## C. Nesting Depth and the Depth-3 Dip

Depth changed C and B throughput by at most 2.3%, of the order of the repetition spread. A plausible, untested reading is that a primary-key read returns the whole document without navigating to a nested field. The 16 KiB depth-3 dip remains open. It appeared in both systems; in C and B its runs fell outside the periods in which the update-latency episodes clustered, and storage sizes after loading were nearly identical across depths at 16 KiB. In A, its runs fell within such a period, and both systems showed elevated update latency for most of each run. The generated content of this configuration and the host state during those runs remain open questions rather than explanations. Pandiangan and Tjahjono [22] could not separate the effect of nesting either; E1 controls depth only for whole-document primary-key access, so the two studies neither confirm nor contradict each other.

## D. Throughput and Latency Together

With one closed-loop worker, timed request latency made up 99.2% to 99.9% of the measured time in every E1 cell, so throughput was almost exactly the reciprocal of mean latency, which includes the tail. This is why, at 16 KiB and depths 1 and 5 of Workload A, PostgreSQL had the lower update P50 but the lower throughput: its higher mean and P99 reflected a heavier tail. Conversely, throughput hides how operations are delayed; in Workload B, MongoDB's update P95 was 1.70 to 2.07 times PostgreSQL's. In A, P50 and P95 favored PostgreSQL in eight of nine cells, P99 MongoDB in four. Neither throughput nor one percentile ranks the systems; the relevant measure depends on the requirement.

## E. Secondary Indexes (E2)

**Index scope.** The clearest E2 result concerns how much of the predicate the index covers. For Q2, PG-2 had the lowest median P50 in every dataset and was faster than MG-2 in every repetition. With only a single-field index, the systems diverged. MongoDB's plans show that MG-1 examined all documents of the category and filtered them by region, whereas MG-2 examined only the returned documents, consistent with the documented role of compound indexes [11]. At 200,000 documents, 1 KiB and depth 5, the recorded `executionStats` of every checked Q2 execution (300 per configuration) showed 200,000 documents examined by MG-0 (`IXSCAN` on `_id_` and `FETCH`), 200 by MG-1 and 10 by MG-2 (both `IXSCAN`, `FETCH` and `SORT`), for 10 returned documents. The single-field penalty was moderate in MongoDB (about 1.1 times MG-2 at 20,000 documents and 1.8 times at 200,000) and larger in PostgreSQL (1.7 to 1.9 times PG-2 at 16 KiB and 3.3 to 3.8 times at 200,000 documents). PostgreSQL's plans show a bitmap heap scan for PG-1, but its examined rows were not recorded, so the reason for the larger penalty is unverified. PostgreSQL's Q2 advantage therefore depended on the index: it held in every repetition with the compound indexes, whereas with the single-field indexes MongoDB was faster in every repetition at 200,000 documents and depth 5.

**GIN as a general alternative.** The `jsonb_path_ops` index serves containment queries on any field [2], so one index served both queries. At 20,000 documents and 1 KiB, its latency was within a few percent of PG-2. At 200,000 documents and depth 5, however, its Q2 P50 was 0.747 ms against 0.432 ms, and its Q1 P50 was the highest of the indexed configurations. It was 9 to 85 times larger than PG-2 and took the longest to build. Its size grew with depth by about the ratio of indexed values (40 to 12) and hardly with document size, consistent with one index item per value [2]. Within E2, GIN traded generality for size and build time; whether that pays depends on whether queries on unanticipated fields are needed, which E2 did not test.

**Update cost of indexes.** Excluding the window runs, update P50 with any index stayed between 0.95 and 1.06 times the baseline in both systems. This held even where PostgreSQL's index maintenance clearly increased: the HOT share fell to 0.000 to 0.039, so nearly every update recomputed the indexed expressions [10], and every update changed PG-GIN entries. This suggests that, under per-update durable commits, the added maintenance was small relative to the rest of the update; E2 did not measure the components, so this reading is unverified.

**Structure at equal payload.** At 200,000 documents, Q1 returned 200 documents of 1 KiB at both depths. MongoDB was faster in every repetition at depth 5, while the comparison was inconclusive at depth 1. At depth 5, both systems also showed a Q1 P99 of 17 to 20 ms, against 2 to 5 ms at depth 1. Both observations indicate that document structure affected multi-document queries even at equal returned size. E2 did not establish the cause, and the second observation is reported without explanation.

## F. Bulk Insertion (E3)

No system was faster at insertion overall. Where index states could be compared at equal counts, the PG-1 and MG-1 indexes changed rates by factors of 0.89 to 1.06, and only one of nine comparisons separated them. Both systems document that an index adds work to every insertion [10], [13]; for one B-tree index on one short field, that work stayed mostly within run-to-run variation. Growth with more or larger indexes was not tested.

## G. Patterns Across the Experiments

One candidate summary is that PostgreSQL leads when a request moves little data and MongoDB leads as the data returned or scanned per request grows. It holds for part of the read results. PostgreSQL was faster in every paired repetition of E1's Workloads C and B, with lower read latency at all percentiles in all 27 E1 cells, including at 16 KiB, and it was faster for Q2 with the compound indexes in every repetition of all six E2 datasets. Larger documents also favored MongoDB on the read side: PostgreSQL's E1 advantage narrowed, the E2 full-scan comparison reversed between 1 and 16 KiB, and MongoDB was faster for Q1 at 16 KiB in every repetition. The summary fails in three respects.
- **Total data volume.** At 200,000 documents of 1 KiB, PostgreSQL's full scan was faster than MongoDB's (58.967 versus 184.691 ms for Q1), although the data scanned was of the same order as at 20,000 documents of 16 KiB, where MongoDB was faster in every repetition (median paired PostgreSQL/MongoDB ratio of Q1 P50 10.47, range 9.46–10.51, at depth 1, and 7.00, range 6.92–14.33, at depth 5). The size of the individual document mattered rather than the total, consistent with PostgreSQL's out-of-line storage of large values [4]. Divided by the number of documents, MongoDB's baseline Q1 P50 stayed between about 0.9 and 1.7 µs per document in all six datasets, whereas PostgreSQL's was 0.2 to 0.5 µs at 1 KiB and about 12 µs at 16 KiB (Table VI).
- **Index scope.** Little returned data was not sufficient. With the single-field indexes, MongoDB was faster for Q2 at 200,000 documents and depth 5, which returns only 10 documents. At equal returned data, depth changed the Q1 comparison at 200,000 documents.
- **Insertion.** MongoDB's insertion advantage was clearest at 1 KiB with large batches, whereas at 16 KiB PostgreSQL was faster in most conclusive cells.

The results therefore support a narrower statement. On the read side, PostgreSQL led for requests returning few documents through a fully covering index, and MongoDB's relative position improved with the size of the individual document. Neither statement extends to insertion.

## H. Time-Clustered Latency Elevation in E1 and E2

The E2 window has a counterpart in E1. The E2 criterion (update P50 above 1.35 times the system's median over all runs with updates: 1.242 ms for PostgreSQL, 1.474 ms for MongoDB) marks 9 of the 108 E1 runs with updates.
- **The 16 KiB, depth-3, Workload A cell.** All six of its runs are marked, three per system, with update P50 of 2.88 to 3.52 ms. They were contiguous in time, starting between 06:01 and 06:17 on 6 December 2026. As in the E2 window, both systems were affected over a continuous period.
- **Three isolated PostgreSQL runs.** Two are slow repetitions in Table V: repetition 3 at 1 KiB, depth 1 (610.5 ops/s) and repetition 3 at 4 KiB, depth 1 (618.8 ops/s). The third is repetition 3 at 16 KiB, depth 1 (613.2 ops/s); repetition 1 of that cell (609.5 ops/s) was similarly slow but is not marked, because its update P50 (1.372 ms) is below the threshold.

This whole-run criterion (9 of 108 runs) is narrower than the within-run episode count of Section IV-D (25 of 108). E1 ran a cell's repetitions consecutively, so time and cell cannot be separated in the depth-3 cluster, and it recorded no host disk statistics, so the E2 disk observations cannot be checked for E1. The cause was not established in either experiment. The run orders differ in their exposure: in E1 the cluster fell on one cell, one of the inconclusive 16 KiB cells of Workload A, whereas E2's repetition-major order spread the window over all datasets and configurations, so most cells kept repetitions outside it and a sensitivity analysis could remove those runs. This supports two practices on shared or virtualized hosts: interleaving the repetitions of different cells in time, and recording host disk statistics during measurement.

## I. Relation to Prior Studies

Only direction and scope are compared, because the prior studies differ in workload, representation, indexing, concurrency and measurement layer. Urnikienė et al. [21] found PostgreSQL faster for filtering and analytical reads, as E1 did for reads, but with normalized tables, non-key queries and mostly non-indexed data, so E1 does not confirm their result; it adds the update evidence that [21] named as future work. The E2 baselines agree with [21] in direction at 1 KiB but not at 16 KiB. Pandiangan and Tjahjono [22] found equal performance under light load and a PostgreSQL advantage beyond saturation, through an application stack; E1, at the driver level with one client, is not in conflict, and their lower PostgreSQL P99 under contention and E1's higher PostgreSQL update P99 in four A cells come from different conditions. Their PostgreSQL runs did not use the intended indexes, whereas every E2 indexed run was accepted only if every plan did. Zolotukhina [15] found GIN costly to maintain and largest at the largest volume; E2 agrees on size, but its GIN update overhead at P50 matched the B-tree indexes, for updates of two small fields under durable commits. Several pitfalls listed by Raasveldt et al. [17] are addressed by design: identical operations on identical data, a warm-up before every measured phase, generation outside the timed insertion and validation against the generated data; the largely default configurations remain. Within these bounds, the experiments add what the reviewed comparisons lack: size, depth and read-to-update ratio as controlled factors, paired indexes with checked plans, and insertion methods compared within cells.

## J. Practical Implications

Under the tested conditions, for whole-document primary-key reads, alone or with a small share of updates, PostgreSQL JSONB gave higher throughput and lower read latency at every tested size and depth, although its advantage fell to 1.24 to 1.28 times at 16 KiB; the results give no performance reason to prefer MongoDB for this pattern. For update-heavy workloads, throughput alone does not support a choice, tail requirements need P99 measured directly, and repetitions differed by a factor of about two in several A cells, so a single run could favor either system by chance. For equality queries, an index that covers the whole predicate matters most, especially in PostgreSQL. A GIN index serves any field but costs much more space. For bulk loading, `COPY` was the faster PostgreSQL method, and MongoDB's `insert_many` with batches of 1,000 gave the highest 1 KiB rates in most cells.


# VI. LIMITATIONS AND THREATS TO VALIDITY

Table VII lists each threat once, with the results it affects and how it was handled; other sections refer to it.

TABLE VII: Threats to validity

| Threat | Affected results | How handled |
|---|---|---|
| **Scope.** Untested: range, sort-only, aggregation and nested-projection queries; fields other than `category`/`region`; updates of indexed fields; several indexes; `jsonb_ops`; wildcard indexes; GIN insertion; other read-to-update ratios; write-only work; a normalized relational baseline. E2 used two sizes and depths, and 1 KiB only at 200,000 documents. | All RQ answers | Conclusions limited to the tested access paths and three ratios; the ratio at which the E1 comparison changes is not located |
| **One client.** No contention. | Throughput is one stream's rate; tails come from stalls, not queueing | No claim about concurrency or saturation |
| **Testbed.** One laptop; Docker in WSL2 without limits; client on the same CPU via `127.0.0.1`. | Absolute values include virtualization and networking overhead | Comparisons made within one environment; no run flagged for client CPU; bare metal untested |
| **Configuration.** Largely default, untuned; caches not equalized; durability and group commit differ, and such settings strongly affect performance [18]. | Updates, insertion, absolute values | Settings verified and reported (Table II); results hold for these settings only |
| **Data regime.** Residency not verified for E2/E3 sizes, nor fully for either system; tables exceeded `shared_buffers` [23] at 16 KiB (E1) and 200,000 documents (E2); page cache not cleared. | Read results; size effect | Warm-up before measuring; stated as a condition, not an explanation. No E1 buffer hit ratios; E2 buffer counters recorded, not analyzed. No claim beyond memory, for cold caches or above 16 KiB |
| **Client-observed latency.** Includes transmission, commit acknowledgment and decoding (JSON in psycopg, BSON in PyMongo); psycopg prepared statements after five executions; E3 rates include serialization. | All latency, throughput and insertion rates | Differences describe the full client–server path, not server execution or formats alone |
| **Update type.** Single-field, size-preserving, individually committed. | E1, E2 updates | Not generalized to other update types |
| **Depth confounded with field path.** Query and update fields lie at the deepest level. | E1 depth effect on updates; E2 depth observations (Section V-E), where depth changes both value count and indexed-field path | Stated as a combined effect |
| **One dataset per size–depth** (seed 42). | Dataset-specific effects, e.g., the depth-3 dip | Stated as open |
| **Unexplained observations.** E1 update-latency episodes (25 of 108 runs); 16 KiB depth-3 dip; E2 depth-5 Q1 P99 of 17 to 20 ms. E1 recorded no flush timing or disk latency; no experiment recorded power or thermal state. | Workload A; 16 KiB depth comparison; E2 tail | Inconclusive cells marked; reported without assumed causes |
| **E2 window.** Plan orders 29–79: higher update and query latency, fewer disk writes, longer write wait; cause unknown. | E2 latencies; all-runs overhead at 200,000 documents, depth 5 (0.65 to 0.72) | Flagged, not excluded; all results given with and without (Section IV-F, Table A4) |
| **E2 construct.** Baseline plans differ by design (scan and sort versus `_id_` walk); PG-GIN used containment, the others path extraction; overhead measured at the median, for fields that the B-tree and MongoDB indexes do not cover. | Baselines; PG-GIN versus B-tree; update overhead | Stated with each result |
| **E3 counts.** Calibrated per cell; differ between index states in 15 of 18 groups. | Comparisons across cells (batch, size, depth) | Engines and methods compared within cells; index effect only for three equal-count groups |
| **E3 short runs.** 86 runs shorter than E3's 10 s target (4.7 to 10.0 s). | 16 cells | Kept; ≥10 s check found no reversal, but could not be applied to 9 and 7 cells |
| **E3 rejections.** 25 of 26 were MongoDB; one cell has no MongoDB result, one has two repetitions. | MongoDB E3 results, possibly selected toward runs without memory pressure | Rejected and accepted rates compared (median ratio 1.06; Table A5) |
| **Run design.** Engine order not strict ABBA; E1 phases of 43.6 to 154.1 s, so periodic events such as 60 s WiredTiger checkpoints [5] fell differently; warm-up updates kept; reload not compared with restore; no E1 plans; `track_wal_io_timing` only in E2/E3. | E1 comparisons; E1 versus E2/E3 values | Order partly balanced; checkpoints recorded; E2 checked every plan; E2 overhead only against E2 baselines |
| **Statistics.** Three to five repetitions and skewed latencies; median and range reported, because means, standard deviations and t-intervals would not be reliable at this number of repetitions. | Small differences, e.g., depth changes of a few percent; all classifications | No inferential claims; inconclusive cells marked (E1: 5; E2: 8, or 4 without the window; E3: 13 of 35); conclusive cells could change with more repetitions |

The scope rows bound where the results apply; the other rows qualify results within that scope. A throughput range above 10% is not an inconclusive comparison: seven E1 cells exceeded it, but only the five in which the faster system changed are inconclusive, and the variability in all seven was located but not explained. The three unexplained observations affect different results. The E1 episodes and dip limit the Workload A and 16 KiB depth comparisons, whereas the E2 window was spread over all cells by the run order and was checked by a sensitivity analysis.


# VII. CONCLUSION AND FUTURE WORK

We compared PostgreSQL 19.0 JSONB and MongoDB 8.0.18 in three experiments with one client on one host, within the bounds of Table VII.

**RQ1 (size and depth)** is answered for the tested conditions, with the stated qualifications. For primary-key reads, PostgreSQL stayed faster at every size, but its advantage narrowed from 1.42–1.47 to 1.24–1.28 times between 1 and 16 KiB; its largest loss coincided with the move into TOAST storage, consistent with the documented mechanism [4], whose contribution was not quantified. Depth had little systematic effect in Workloads C and B, apart from the 16 KiB dip, and varied in direction in A. Update effects are only partly characterized, because depth varied with the update-field path and the 16 KiB update-heavy cells were inconclusive. For insertion, no system was faster overall: MongoDB led at 1 KiB with batches of 1,000, and PostgreSQL in most conclusive 16 KiB cells, at different table sizes per cell.

**RQ2 (indexing)** is answered for equality queries on one and two fields. Latency depended mainly on whether the index covered the whole predicate. With compound indexes, PostgreSQL had the lowest two-field latency in every dataset; a single-field index raised its latency to 1.7–3.8 times that level at 16 KiB and at 200,000 documents, against 1.1–1.8 times in MongoDB. For the one-field query, PostgreSQL was faster at 1 KiB and 20,000 documents, MongoDB at 16 KiB and at 200,000 documents with depth 5; at 200,000 documents and depth 1, both the single-field and the compound pairs were inconclusive (Table VI, †). B-tree indexes were small and independent of document size; the GIN index was 9 to 85 times larger than the compound B-tree index and grew with depth. The updated fields were not covered by the B-tree indexes of either system but were covered by the GIN index; no tested index, including GIN, visibly changed update P50, although PostgreSQL's HOT share fell to near zero. These results hold with and without the window runs, apart from the differences in Section IV-F.

**RQ3 (read-to-update ratio)** is answered for the three tested ratios. At 100:0 and 95:5, PostgreSQL had higher throughput in every cell and repetition; its read latency was lower at all three percentiles in every cell of all three workloads. At 50:50, it was faster in every repetition in four cells, five were inconclusive, and its update P99 was higher in four. Updates then took 75% to 91% of request time, so the comparison depends mainly on the update path, where the systems were closest; why their update latencies differ was not established.

The differences depend on workload, percentile, index coverage and document size; neither system is generally superior. Future work:
- updates of indexed fields, several indexes, range and nested-path queries, `jsonb_ops` and wildcard indexes;
- E3 with equal counts or fixed starting sizes, longer phases and GIN insertion;
- concurrency, more ratios, size-changing updates, other durability settings, larger-than-memory data and bare-metal hosts;
- more repetitions and seeds, inferential analysis, a balanced engine order and fixed update-field paths;
- instrumentation of flushes, disk latency, cache residency, thermal state and decoding, to diagnose the E1 episodes, the depth-3 dip, the E2 window and depth-5 tail, and the MongoDB swap rejections.


# DATA AND CODE AVAILABILITY

Code and data will be made publicly available upon publication [repository URL to be added].


# REFERENCES

[1] Z. Brahmia, F. Grandi, and B. Oliboni, "A literature review on schema evolution in databases," *Computing Open*, vol. 2, Art. no. 2430001, 2024, doi: 10.1142/S2972370124300012.

[2] PostgreSQL Global Development Group, "8.14. JSON Types," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/datatype-json.html

[3] MongoDB, Inc., "Documents," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/document/

[4] PostgreSQL Global Development Group, "66.2. TOAST," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/storage-toast.html

[5] MongoDB, Inc., "WiredTiger Storage Engine," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/wiredtiger/

[6] MongoDB, Inc., "Index Types," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/indexes/index-types/

[7] PostgreSQL Global Development Group, "51.5. Planner/Optimizer," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/planner-optimizer.html

[8] MongoDB, Inc., "Query Plans," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/query-plans/

[9] PostgreSQL Global Development Group, "65.4. GIN Indexes," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/gin.html

[10] PostgreSQL Global Development Group, "11.7. Indexes on Expressions," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/indexes-expressional.html

[11] MongoDB, Inc., "Compound Indexes," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/indexes/index-types/index-compound/

[12] MongoDB, Inc., "Multikey Indexes," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/indexes/index-types/index-multikey/

[13] MongoDB, Inc., "Write Operation Performance," *MongoDB Manual*, v8.0. Accessed: Dec. 6, 2026. [Online]. Available: https://www.mongodb.com/docs/v8.0/core/write-performance/

[14] M. Abbasi, J. Silva, P. Vaz, F. Cardoso, and P. Martins, "JSON vs JSONB in PostgreSQL: Performance implications for querying and data management," in *Marketing and Smart Technologies: Proceedings of ICMarkTech 2025, Volume 1* (Smart Innovation, Systems and Technologies). Cham, Switzerland: Springer, 2026, pp. 255–272, doi: 10.1007/978-3-032-16284-7_17.

[15] D. Y. Zolotukhina, "Comparative analysis of indexing strategies in PostgreSQL under various load scenarios," *Software Systems and Computational Methods*, no. 1, pp. 21–31, 2025, doi: 10.7256/2454-0714.2025.1.73138.

[16] B. F. Cooper, A. Silberstein, E. Tam, R. Ramakrishnan, and R. Sears, "Benchmarking cloud serving systems with YCSB," in *Proc. 1st ACM Symp. Cloud Computing (SoCC '10)*, Indianapolis, IN, USA, 2010, pp. 143–154, doi: 10.1145/1807128.1807152.

[17] M. Raasveldt, P. Holanda, T. Gubner, and H. Mühleisen, "Fair benchmarking considered difficult: Common pitfalls in database performance testing," in *Proc. 7th Int. Workshop on Testing Database Systems (DBTest '18)*, Houston, TX, USA, 2018, pp. 1–6, doi: 10.1145/3209950.3209955.

[18] S. Ferreira, J. Mendonça, B. Nogueira, W. Tiengo, and E. Andrade, "Benchmarking consistency levels of cloud-distributed NoSQL databases using YCSB," *IEEE Access*, vol. 13, pp. 63428–63438, 2025, doi: 10.1109/ACCESS.2025.3558923.

[19] M. Fotache, C. Badea, M.-I. Cluci, and C.-Ș. Eșanu, "Query completion for small-scale distributed databases in PostgreSQL and MongoDB," *Database Systems Journal*, vol. 16, no. 1, pp. 11–27, 2025. [Online]. Available: https://www.dbjournal.ro/archive/36/36_2.pdf

[20] S. Belloni, D. Ritter, M. Schröder, and N. Rörup, "DeepBench: Benchmarking JSON document stores," in *Proc. 9th Int. Workshop on Testing Database Systems (DBTest '22)*, Philadelphia, PA, USA, 2022, pp. 1–9, doi: 10.1145/3531348.3532176.

[21] J. Urnikienė, V. Steponavičienė, and S. Atanasov, "Comparative read performance analysis of PostgreSQL and MongoDB in e-commerce: An empirical study of filtering and analytical queries," *Big Data and Cognitive Computing*, vol. 10, no. 2, Art. no. 66, 2026, doi: 10.3390/bdcc10020066.

[22] D. Pandiangan and L. M. Tjahjono, "Comparative benchmarking of PostgreSQL and MongoDB for nested document workloads under high concurrency," *Edumatic: Jurnal Pendidikan Informatika*, vol. 10, no. 3, pp. 709–718, 2026, doi: 10.29408/edumatic.v10i3.37210. [Online]. Available: https://e-journal.hamzanwadi.ac.id/index.php/edumatic/article/view/37210

[23] PostgreSQL Global Development Group, "19.4. Resource Consumption," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/runtime-config-resource.html

[24] PostgreSQL Global Development Group, "19.7. Query Planning," *PostgreSQL 19 Documentation*. Accessed: Dec. 6, 2026. [Online]. Available: https://www.postgresql.org/docs/19/runtime-config-query.html


# APPENDIX

TABLE A1: E1 measured and warm-up operation counts (fixed before any measured run)

| Workload | Measured operations (N) | Warm-up operations (W) |
|---|---:|---:|
| C | 142,700 | 14,280 |
| B | 122,760 | 12,280 |
| A | 60,340 | 6,040 |

TABLE A2: E2 index size (MiB) / median build time (s)

| Dataset | PG-1 | PG-2 | PG-GIN | MG-1 | MG-2 |
|---|---|---|---|---|---|
| 20k, 1 KiB, d1 | 0.16 / 0.016 | 0.62 / 0.019 | 5.75 / 0.186 | 0.20 / 0.049 | 0.31 / 0.047 |
| 20k, 1 KiB, d5 | 0.16 / 0.018 | 0.62 / 0.023 | 19.09 / 0.619 | 0.20 / 0.045 | 0.31 / 0.049 |
| 20k, 16 KiB, d1 | 0.16 / 0.258 | 0.62 / 0.419 | 5.59 / 0.577 | 0.20 / 0.049 | 0.31 / 0.051 |
| 20k, 16 KiB, d5 | 0.16 / 0.259 | 0.62 / 0.422 | 18.55 / 1.093 | 0.20 / 0.060 | 0.31 / 0.066 |
| 200k, 1 KiB, d1 | 1.32 / 0.099 | 1.97 / 0.140 | 51.81 / 1.774 | 1.74 / 0.326 | 2.73 / 0.333 |
| 200k, 1 KiB, d5 | 1.32 / 0.124 | 1.97 / 0.174 | 167.99 / 5.734 | 1.74 / 0.351 | 2.73 / 0.384 |

Notes: Sizes are from the storage statistics recorded after each build. They were identical in all repetitions except one PG-GIN cell, which had two distinct values.

TABLE A3: E3 median insertion rate (documents/s; accepted repetitions in parentheses where fewer than three)

| Size, depth | Batch | Index | Documents | PG INSERT | PG COPY | MongoDB | Faster engine |
|---|---|---|---|---|---|---|---|
| 1 KiB, d1 | 100 | none | 240,000 | 29,640 | 32,412 | 27,850 | PG |
| | 100 | PG-1/MG-1 | 380,000 | 27,442 | 28,387 | 25,053 | PG |
| | 1000 | none | 760,000 | 37,873 | 45,873 | 75,692 | MG |
| | 1000 | PG-1/MG-1 | 510,000 | 40,499 | 75,124 | 65,822 | PG |
| 1 KiB, d3 | 100 | none | 230,000 | 24,850 | 28,919 | 26,009 | PG |
| | 100 | PG-1/MG-1 | 250,000 | 23,556 | 27,105 | 24,492 | inconclusive |
| | 1000 | none | 740,000 | 33,094 | 45,292 | 64,414 | MG |
| | 1000 | PG-1/MG-1 | 620,000 | 28,927 | 48,208 | 58,252 | MG |
| 1 KiB, d5 | 100 | none | 310,000 | 21,670 | 25,686 | 26,146 | inconclusive |
| | 100 | PG-1/MG-1 | 190,000 | 19,905 | 24,666 | 23,715 | inconclusive |
| | 1000 | none | 640,000 | 27,655 | 49,068 | 58,750 | MG |
| | 1000 | PG-1/MG-1 | 520,000 | 26,581 | 46,230 | 53,030 | MG |
| 4 KiB, d1 | 100 | none | 170,000 | 16,504 | 19,117 | 19,267 | MG |
| | 100 | PG-1/MG-1 | 170,000 | 15,148 | 17,487 | 17,200 | PG |
| | 1000 | none | 410,000 | 14,459 | 19,317 | 17,636 | inconclusive |
| | 1000 | PG-1/MG-1 | 410,000 | 15,076 | 17,638 | 17,921 | inconclusive |
| 4 KiB, d3 | 100 | none | 190,000 | 13,122 | 16,559 | 17,345 | inconclusive |
| | 100 | PG-1/MG-1 | 150,000 | 13,895 | 16,238 | 17,220 | inconclusive |
| | 1000 | none | 220,000 | 17,521 | 22,104 | 28,522 | MG |
| | 1000 | PG-1/MG-1 | 360,000 | 14,125 | 18,503 | 24,993 | MG |
| 4 KiB, d5 | 100 | none | 200,000 | 13,354 | 15,654 | 16,193 | inconclusive |
| | 100 | PG-1/MG-1 | 200,000 | 12,738 | 16,485 | 17,211 | MG |
| | 1000 | none | 330,000 | 14,913 | 21,757 | 26,451 | inconclusive |
| | 1000 | PG-1/MG-1 | 340,000 | 15,153 | 19,439 | 23,450 | MG |
| 16 KiB, d1 | 100 | none | 100,000 | 5,232 | 5,435 | 4,743 | PG |
| | 100 | PG-1/MG-1 | 70,000 | 6,048 | 6,819 | 4,784 | inconclusive |
| | 1000 | none | 90,000 | 6,168 | 7,578 | 5,974 | PG |
| | 1000 | PG-1/MG-1 | 70,000 | 6,030 | 7,676 | 10,015 | inconclusive |
| 16 KiB, d3 | 100 | none | 90,000 | 5,252 | 4,817 | 5,008 | PG |
| | 100 | PG-1/MG-1 | 100,000 | 4,174 | 5,121 | 4,851 (2) | PG |
| | 1000 | none | 140,000 | 5,948 | 6,526 | – (0) | n/a |
| | 1000 | PG-1/MG-1 | 90,000 | 5,566 | 7,392 | 7,006 | PG |
| 16 KiB, d5 | 100 | none | 60,000 | 5,449 | 6,650 | 7,905 | MG |
| | 100 | PG-1/MG-1 | 40,000 | 5,517 | 6,806 | 7,604 | MG |
| | 1000 | none | 70,000 | 5,654 | 7,624 | 9,285 | inconclusive |
| | 1000 | PG-1/MG-1 | 100,000 | 5,826 | 7,096 | 6,705 | inconclusive |

Notes: Faster engine: the faster PostgreSQL method compared with MongoDB in each repetition; "inconclusive" means the faster engine differs between repetitions. Documents: the cell's document count, used by all methods of the cell.

TABLE A4: E2 query latency excluding the window runs, median P50 (ms)

| Dataset (runs used) | Query | PG-0 | PG-1 | PG-2 | PG-GIN | MG-0 | MG-1 | MG-2 |
|---|---|---|---|---|---|---|---|---|
| 20k, 1 KiB, d1 (24) | Q1 | 4.468 | 0.441 | 0.452 | 0.452 | 18.382 | 0.563 | 0.581 |
| | Q2 | 4.230 | 0.315 | **0.295** | 0.299 | 18.374 | 0.528 | 0.496 |
| 20k, 1 KiB, d5 (26) | Q1 | 9.600 | 0.540 | 0.548 | 0.552 | 20.862 | 0.615 | 0.631 |
| | Q2 | 9.193 | 0.325 | **0.302** | 0.307 | 20.973 | 0.527 | 0.497 |
| 20k, 16 KiB, d1 (25) | Q1 | 234.198 | 1.424 | 1.419 | 1.642 | 22.380 | 0.800 | 0.782 |
| | Q2 | 235.468 | 0.599 | **0.340** | 0.366 | 22.195 | 0.575 | 0.519 |
| 20k, 16 KiB, d5 (27) | Q1 | 239.608 | 1.539 | 1.536 | 1.760 | 34.231 | 0.902 | 0.891 |
| | Q2 | 238.055 | 0.602† | **0.347** | 0.372 | 33.638 | 0.595† | 0.533 |
| 200k, 1 KiB, d1 (17) | Q1 | 58.967 | 2.643 | 1.932† | 1.968 | 184.691 | 1.954 | 1.980† |
| | Q2 | 58.063 | 1.291 | **0.381** | 0.449 | 186.238 | 1.006 | 0.577 |
| 200k, 1 KiB, d5 (12) | Q1 | 85.785 | 3.996 | 3.150 | 4.283 | 207.173 | 2.695 | 2.802 |
| | Q2 | 85.073 | 1.538 | **0.423** | 0.732 | 212.121 | 1.051 | 0.584 |

Notes: Bold: lowest Q2 value in the dataset. †: inconclusive pair. Excluding the window leaves one baseline run per system at 200,000 documents and depth 5. Update overhead without the window ranged from 0.95 to 1.06 in all datasets (Section IV-E).

TABLE A5: Rejected E3 runs compared with accepted runs of the same cell and method

| Plan order | Retry | Size, depth | Batch | Index | Method | Swap-out (KiB) | Rejected (docs/s) | Accepted median (docs/s, n) | Ratio |
|---|---|---|---|---|---|---|---|---|---|
| 99 |  | 4 KiB, d1 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 19,012 | 17,921 (3) | 1.06 |
| 297 |  | 4 KiB, d1 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 22,491 | 17,921 (3) | 1.26 |
| 96 |  | 4 KiB, d1 | 1,000 | none | MongoDB | 12 | 23,669 | 17,636 (3) | 1.34 |
| 309 |  | 4 KiB, d1 | 1,000 | none | MongoDB | 12 | 22,320 | 17,636 (3) | 1.27 |
| 3 |  | 4 KiB, d3 | 100 | none | MongoDB | 16 | 17,695 | 17,345 (3) | 1.02 |
| 108 |  | 4 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 21,889 | 23,450 (3) | 0.93 |
| 18 |  | 16 KiB, d1 | 100 | PG-1/MG-1 | MongoDB | 8 | 5,766 | 4,784 (3) | 1.21 |
| 12 |  | 16 KiB, d1 | 100 | none | MongoDB | 4 | 4,357 | 4,743 (3) | 0.92 |
| 151 |  | 16 KiB, d1 | 100 | none | MongoDB | 12 | 5,597 | 4,743 (3) | 1.18 |
| 63 |  | 16 KiB, d1 | 1,000 | none | MongoDB | 32 | 8,109 | 5,974 (3) | 1.36 |
| 145 |  | 16 KiB, d1 | 1,000 | none | MongoDB | 728 | 7,805 | 5,974 (3) | 1.31 |
| 6 |  | 16 KiB, d3 | 100 | PG-1/MG-1 | MongoDB | 216 | 4,066 | 4,851 (2) | 0.84 |
| 6 | yes | 16 KiB, d3 | 100 | PG-1/MG-1 | MongoDB | 12 | 3,757 | 4,851 (2) | 0.77 |
| 4 |  | 16 KiB, d3 | 100 | PG-1/MG-1 | PG INSERT | 4 | 4,408 | 4,174 (3) | 1.06 |
| 93 |  | 16 KiB, d3 | 100 | none | MongoDB | 4 | 4,911 | 5,008 (3) | 0.98 |
| 66 |  | 16 KiB, d3 | 1,000 | PG-1/MG-1 | MongoDB | 16 | 9,279 | 7,006 (3) | 1.32 |
| 142 |  | 16 KiB, d3 | 1,000 | PG-1/MG-1 | MongoDB | 2,696 | 6,311 | 7,006 (3) | 0.90 |
| 102 |  | 16 KiB, d3 | 1,000 | none | MongoDB | 24 | 5,617 | – (0) | – |
| 187 |  | 16 KiB, d3 | 1,000 | none | MongoDB | 164 | 6,304 | – (0) | – |
| 315 |  | 16 KiB, d3 | 1,000 | none | MongoDB | 20 | 5,252 | – (0) | – |
| 102 | yes | 16 KiB, d3 | 1,000 | none | MongoDB | 32 | 5,336 | – (0) | – |
| 187 | yes | 16 KiB, d3 | 1,000 | none | MongoDB | 3,368 | 5,478 | – (0) | – |
| 315 | yes | 16 KiB, d3 | 1,000 | none | MongoDB | 3,112 | 5,747 | – (0) | – |
| 78 |  | 16 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 8 | 5,651 | 6,705 (3) | 0.84 |
| 124 |  | 16 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 8 | 7,150 | 6,705 (3) | 1.07 |
| 270 |  | 16 KiB, d5 | 1,000 | PG-1/MG-1 | MongoDB | 4 | 7,582 | 6,705 (3) | 1.13 |

Ratio: rejected rate divided by the median rate of the accepted runs of the same cell and method; 20 runs have a comparison (median 1.06, range 0.77 to 1.36). All 26 runs were rejected by the swap rule (swap-in 0). Rejected runs are not used in the results.
