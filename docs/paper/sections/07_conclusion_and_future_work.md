# VII. CONCLUSION AND FUTURE WORK

This paper compared PostgreSQL 19.0 with JSONB storage and MongoDB 8.0.18 in three experiments on one testbed:
- **E1** measured primary-key point reads and point updates across three document sizes (1, 4 and 16 KiB), three nesting depths (1, 3 and 5) and three read-to-update workload compositions. All 162 runs were accepted.
- **E2** compared single-field, compound and GIN indexes for two equality queries on six datasets of 20,000 and 200,000 documents. All 182 runs were accepted.
- **E3** compared three bulk-insertion methods across sizes, depths, batch sizes and two index states, with 320 of 324 planned runs accepted.

The conclusions are limited to a single client on one host, datasets of 20,000 to 760,000 documents whose cache residency was not fully verified, and the tested access paths.

## A. Answers to the Research Questions

RQ1 is answered for the tested conditions, with the qualifications stated below. In the read-only and read-mostly workloads, larger documents reduced throughput more strongly in PostgreSQL than in MongoDB, so PostgreSQL's advantage narrowed from 1.42–1.47 times MongoDB's at 1 KiB to 1.24–1.28 times at 16 KiB, but it remained faster at every tested size. Its largest reduction per added kilobyte occurred between 1 and 4 KiB, coinciding with the move of document data into out-of-line TOAST storage. The documented TOAST mechanism [4] is consistent with this pattern, but its contribution was not isolated or quantified. In the read-only and read-mostly workloads, nesting depth up to five levels had little systematic influence on primary-key access, apart from the non-monotonic dip at 16 KiB. In the update-heavy workload, depth-related changes were variable across document sizes, and no general depth effect could be established. For updates, the effects of size and depth are only partly characterized, because depth varied together with the path length to the updated fields and the update-heavy results at 16 KiB were inconclusive. For insertion, E3 found no single faster system. At 1 KiB, MongoDB's `insert_many` was faster than both PostgreSQL methods in five of six cells with batches of 1,000 documents, while with batches of 100 PostgreSQL's `COPY` was faster in three cells and the other three were inconclusive. At 4 KiB, half of the cells were inconclusive, and at 16 KiB PostgreSQL was faster in five of the seven conclusive cells. Within PostgreSQL, `COPY` was faster than multi-row `INSERT` in all repetitions of 32 of 36 cells. Because E3's document counts differ between cells, these results describe rates at different final table sizes, and the effects of size, depth and batch size on insertion are characterized only in this sense.

RQ2 is answered for two equality queries. Query performance depended mainly on whether the index covered the whole predicate.
- **Compound indexes.** For the two-field query, the PostgreSQL compound index had the lowest median latency in all six datasets and was faster than the MongoDB compound index in every repetition.
- **Single-field indexes.** With a single-field index, PostgreSQL's latency for that query rose to 1.7–3.8 times its compound-index latency at 16 KiB and at 200,000 documents, compared with 1.1–1.8 times in MongoDB. At 200,000 documents and depth 5, MongoDB was then faster in every repetition.
- **One-field query.** For the one-field query, the faster system changed with document size: PostgreSQL at 1 KiB and 20,000 documents, MongoDB at 16 KiB and at 200,000 documents with depth 5.
- **Storage overhead.** B-tree indexes in both systems were small and independent of document size. The GIN `jsonb_path_ops` index was 9 to 85 times larger than the compound B-tree index and grew with nesting depth, consistent with its documented one item per value [2].
- **Update latency.** With updates of fields not covered by the B-tree and MongoDB indexes, no index visibly changed median update latency in either system, although PostgreSQL's HOT share fell to near zero.

These results hold with and without the 51 runs of the elevated-latency window, except for a few comparisons that are inconclusive only with all runs and for the update overhead at 200,000 documents and depth 5 (Section IV-G7).

RQ3 is answered for the three tested ratios. In the read-only (100:0) and read-mostly (95:5) workloads, PostgreSQL achieved higher throughput in every cell and every paired repetition; its read latency was lower at P50, P95 and P99 in all cells of all three workloads. In the update-heavy workload (50:50), the comparison was mixed. PostgreSQL was faster in every repetition in four cells (1 and 4 KiB at depths 3 and 5), whereas five cells, in which the faster system changed between repetitions, remain inconclusive. Update latency in this workload depended on the percentile: PostgreSQL was lower at P50 and P95 in eight of nine cells but higher at P99 in four. As interpreted in Section V, updates accounted for 75% to 91% of the request time in this workload, against 15% to 18% in the read-mostly workload, so the comparison depends mainly on the update path, where the systems were closest. Why their update latencies differ was not established, and the ratio at which the comparison changes cannot be located from three tested ratios.

Four observations remain unexplained:
- **E1 update-latency episodes.** Elevated update-latency episodes occurred in 25 of the 108 E1 runs containing updates, in both systems. Seven E1 cells had a throughput range above 10%; the five inconclusive cells are among them, while the other two varied substantially without a change in the faster system.
- **E1 depth-3 dip at 16 KiB.** At 16 KiB, depth 3 produced the lowest median throughput of the three depths in all workloads and for both systems.
- **E2 time window.** In E2, 51 consecutive runs showed elevated update and indexed-query latency, with a lower disk write rate. E1 contains a comparable contiguous cluster in one cell.
- **E2 depth-5 tail latency.** At 200,000 documents and depth 5, the one-field query had a P99 of 17 to 20 ms in both systems.

The causes of these observations were not determined.

## B. Contributions

The study contributes a controlled comparison framework applied in three experiments. It used identical, deterministically generated datasets and operation schedules for both systems, logically equivalent operations, verified durability settings and validation of the stored data in every run. In E2, it also recorded and checked the query plan of every indexed query. Within this framework, the study provides:
- a factor-based evaluation of document size and nesting depth for primary-key reads and updates (E1), index size (E2) and insertion (E3);
- an evaluation of three read-to-update workload compositions (E1);
- a comparison of paired index configurations with their storage, build and update costs (E2);
- a comparison of bulk-insertion methods (E3).

The results are reported with their run-to-run variability, inconclusive comparisons are identified, and where a subset of runs was affected by a time-clustered disturbance, the results are reported both with and without it. The discussion separates observations from documented mechanisms and from unverified explanations. The results identify workload-dependent, percentile-dependent, index-dependent and size-dependent differences between the two systems under the tested conditions; they do not establish that either system is generally superior.

## C. Future Work

The indexing and insertion results suggest several direct extensions:
- **Indexing.** Updates of indexed fields, several indexes per collection, range and sort queries, the `jsonb_ops` operator class and MongoDB wildcard indexes would test how far the E2 findings extend. Recording PostgreSQL's examined-row counts would allow the larger single-field index penalty to be explained.
- **Insertion.** For E3, equal document counts across cells, or insertion into tables of fixed starting size, would separate the effects of size, depth, batch size and index state from table size. Longer timed phases would remove the short-run limitation, and insertion with a GIN index remains untested.
- **Diagnostics.** The E2 time window, the depth-5 tail latency and the swap-rule rejections concentrated in MongoDB during insertion call for targeted diagnosis, including client-side measurements, without assuming their causes.

The access patterns and workloads could also be broadened. Queries that filter, project or aggregate on nested fields would test whether the small depth effect observed for whole-document access holds when the server must navigate the document structure. Concurrent clients, further read-to-update ratios, size-changing updates and other durability settings would extend the comparison beyond the tested conditions.

Generalization could be tested with datasets larger than memory, cold-cache and controlled-start conditions, equalized or varied cache sizes, and bare-metal hardware with a separate client host.

Inference could be strengthened with more repetitions, an appropriate statistical analysis, a fully balanced engine order, calibration per cell or by fixed duration in E1, and an empirical comparison of the reload and restore protocols. Instrumenting commit-flush timing, disk latency, database-internal activity, power and thermal state, cache residency and client-side decoding, with automatic statement preparation optionally disabled, would allow latency components to be separated.

Finally, placing the updated fields at a fixed path at every depth and generating datasets from additional seeds would separate nesting depth from update-path length and from dataset content. The update-latency episodes and the 16 KiB depth-3 dip call for targeted study with this instrumentation and a different run order, without assuming their causes.
