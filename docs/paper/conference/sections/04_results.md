# IV. RESULTS

Values are medians over repetitions with min–max ranges; ratios above 1.0 favor PostgreSQL.

## A. E1: Read-Only and Read-Mostly Workloads

PostgreSQL had higher median throughput than MongoDB in all nine cells of Workload C and all nine of Workload B (Fig. 3). It was also faster in every one of the 27 paired repetitions of each workload (Fig. 4). The ratio of median throughputs was 1.242 to 1.471 in C and 1.267 to 1.433 in B. The per-repetition ratios were 1.089 to 1.477 in C and 1.249 to 1.443 in B. The lowest value, at 16 KiB and depth 1 in C, came from MongoDB's third repetition, which was faster than its other two.

![Fig. 3. Throughput versus document size for Workloads C, B and A. Lines connect cells of equal nesting depth (solid: depth 1, dashed: depth 3, dotted: depth 5; filled markers: depth 1). Points: median of three repetitions; bars: range of the three repetitions. The size axis is logarithmic (base 2). Note the different y-axis ranges per workload.](../../../../results/e1/figures/fig1_throughput_by_size.png)

The advantage narrowed as documents grew. In C, the ratio was 1.453 to 1.471 at 1 KiB, 1.327 to 1.350 at 4 KiB and 1.242 to 1.273 at 16 KiB; in B, it was 1.423 to 1.433, 1.319 to 1.340 and 1.267 to 1.281.

PostgreSQL had lower P50, P95 and P99 read latency in every cell of both workloads (Fig. 5). In Workload B, it also had lower update latency at all three percentiles in all nine cells (Fig. 6); at P95, MongoDB's update latency was 1.70 to 2.07 times PostgreSQL's. No Workload B cell had a throughput range above 10%; the largest was 3.89% (MongoDB, 16 KiB, depth 3).

![Fig. 4. PostgreSQL/MongoDB throughput ratio for all 27 cells. Black bar: ratio of the median throughputs; open grey markers: ratio within each repetition (circle, triangle, diamond = repetitions 1, 2, 3). Dashed line: parity (1.0); values above 1.0 mean PostgreSQL was faster. Shaded cells: the faster engine differs between repetitions.](../../../../results/e1/figures/fig3_throughput_ratio.png)

![Fig. 5. Read latency (P50, P95, P99) per cell for Workloads C (top), B (middle) and A (bottom). Points: median of the three per-run percentiles; bars: their range. Linear y-axis starting at zero.](../../../../results/e1/figures/fig4_read_latency.png)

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

![Fig. 6. Update latency (P50, P95, P99) per cell for Workloads B (top) and A (bottom); Workload C has no updates. Points: median of the three per-run percentiles; bars: their range. Logarithmic y-axis because the A P99 values span 1.7–31.7 ms.](../../../../results/e1/figures/fig5_update_latency.png)

For both systems at every size and depth, median throughput was lowest in A and highest in C. Per-run latency records show that updates accounted for 75% to 91% of the summed request latency in A (77% to 91% for PostgreSQL, 75% to 88% for MongoDB), against 15% to 18% in B.

![Fig. 7. Individual repetitions in Workload A, by document size and depth. PostgreSQL left, MongoDB right of each depth position; marker shape = repetition (circle, triangle, diamond = 1, 2, 3); horizontal bar = median. Open PostgreSQL markers: PostgreSQL autovacuum overlapped that run's measured phase. Shaded: the faster engine differs between repetitions.](../../../../results/e1/figures/fig6_workload_a_variability.png)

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

![Fig. 8. E2 query latency (median P50, log scale) per dataset and index configuration for Q1 (top) and Q2 (bottom). Bars: median over repetitions (all runs, including the window); whiskers: min–max over repetitions. Hatched: full-scan baselines; dotted: PG-GIN. †: inconclusive PostgreSQL/MongoDB pair (the faster engine differs between repetitions).](../../figures/fig_e2_query_latency.png)

**Full scans.** Without a secondary index, PostgreSQL was faster at 1 KiB and MongoDB at 16 KiB, in all repetitions and for both queries (Table VI). This reversal is consistent with PostgreSQL's documented out-of-line storage of large `jsonb` values [4], which E1 recorded at 4 and 16 KiB; E2 did not isolate the cost of retrieving that storage.

**Two-field query (Q2).** PG-2 had the lowest P50 of all seven configurations in every dataset and was faster than MG-2 in every repetition. At 20,000 documents and 1 KiB, PG-2 and PG-GIN were close, and PG-GIN had a lower Q2 P50 than PG-2 in one of five repetitions at depth 1 and two of five at depth 5. The single-field indexes cost more in PostgreSQL than in MongoDB. At 16 KiB, PG-1 was about 1.9 and 1.7 times PG-2, and MG-1 about 1.1 times MG-2. At 200,000 documents, the ratio was 3.3 and 3.8 for PostgreSQL and 1.8 for MongoDB at both depths. MongoDB's plans show that MG-1 examined all documents of the selected category (20 for 1 result at 20,000; 200 for 10 at 200,000), whereas MG-2 examined only the returned documents, consistent with the documented behavior of compound indexes [11]. PostgreSQL's plans used PG-1 in a bitmap heap scan; the rows it examined were not recorded.

**One-field query (Q1).** The faster system changed with document and dataset size. At 20,000 documents and 1 KiB, all three PostgreSQL indexes were faster than both MongoDB indexes in every repetition. At 16 KiB, MongoDB's indexes were faster than PostgreSQL's in every repetition. At 200,000 documents, MongoDB was faster in every repetition at depth 5, whereas both pairs were inconclusive at depth 1. At 200,000 documents and depth 5, the Q1 P99 of all five indexed configurations was 16.99 to 20.09 ms, against 2.22 to 4.77 ms at depth 1, in both systems and all three repetitions. About 1.5 queries per round of 200 exceeded 10 ms, at regular intervals and independent of the parameter. The cause was not investigated.

![Fig. 9. E2 index size (left) and median build time (right), log scales, per dataset and configuration. Whiskers: min–max over repetitions. Sizes were identical in all repetitions except one PG-GIN cell.](../../figures/fig_e2_index_size_build.png)

**Index size and build time.** For a given number of documents, the size of each B-tree index did not change with document size or depth (Fig. 9), although the sizes differed between the two systems (Table A2). The GIN index grew by a factor of about 3.3 from depth 1 to depth 5 (3.32 at both 20,000-document sizes, 3.24 at 200,000) and changed by less than 3% between 1 and 16 KiB. It was 9 to 85 times the size of PG-2. The documentation states that `jsonb_path_ops` creates one index item per value, including array elements [2]; depth sets the number of values (12 at depth 1, 40 at depth 5), whereas size changes only the text length (Table III). The growth is consistent with this. PostgreSQL B-tree builds took about 14 to 22 times longer at 16 KiB than at 1 KiB for indexes of equal size, whereas MongoDB's build times differed by at most 1.4 times. This is consistent with the index expression being evaluated on out-of-line documents [4], [10]; the build components were not timed. GIN builds took the longest in every dataset.

**Updates with indexes.** Excluding the window runs, update overhead was 0.95 to 1.06 for every index in all six datasets, in both systems. With all runs, it was 0.96 to 1.06 in five datasets. At 200,000 documents and depth 5 it was 0.65 to 0.72, because two of the three baseline runs of each system fell in the window. PG-GIN, whose entries every update changed, lay in the same range as the B-tree indexes (0.96 to 1.04 in the five datasets with all runs; 0.96 to 1.06 in all six without the window). The share of HOT updates fell when an index was present. Without a secondary index it was 0.49 to 0.55 at 20,000 documents and 1 KiB, 0.94 at 16 KiB and 0.07 to 0.09 at 200,000 documents; with any of the three PostgreSQL indexes it was 0.034 to 0.039, 0.000 and 0.004 to 0.008.

## F. E2: Time-Clustered Elevation and Sensitivity

The 51 runs with plan orders 29 to 79 started between 16:18 and 17:34, within a stage that ran from 15:37 to 19:28. They covered all six datasets and all seven configurations, and each had an elevated update P50. Relative to the other runs of the same dataset and configuration, their update P50 was a median 1.53 times higher (1.39 to 2.21), their indexed-query P50 1.54 times (1.24 to 2.92) and their baseline query P50 1.10 times (1.01 to 2.20). Update latency was elevated throughout each window run rather than in episodes. During the update phase, the dominant disk recorded fewer writes per second in window runs than in other runs (median 895 versus 1,403), with a higher mean write wait (0.55 versus 0.39 ms). The cause was not established.

Without the window runs (Table A4), every statement of Section IV-E holds, apart from the update-overhead difference noted there. Two classifications change. PG-1/MG-1 is no longer inconclusive for Q2 at 16 KiB and depth 1, nor for Q1 and Q2 at 200,000 documents and depth 1; MongoDB is faster in all remaining repetitions. PG-1/MG-1 for Q2 at 16 KiB and depth 5, and PG-2/MG-2 for Q1 at 200,000 documents and depth 1, remain inconclusive in both analyses.

## G. E3: Bulk Insertion

Of 346 attempts, 320 were accepted. The other 26 were rejected by the swap rule, with zero swap-in in all of them; 25 were MongoDB runs. Each of the 22 plan positions without an accepted run was retried once, and 18 retries were accepted. The four positions still missing are MongoDB runs at 16 KiB and depth 3. The cell with batch 1,000 and no index therefore has no MongoDB result, and the cell with batch 100 and the index has two MongoDB repetitions. The rejected runs' rates were close to those of the accepted runs of the same cell and method (median ratio 1.06, range 0.77 to 1.36, 20 runs; Table A5). Insertion rates rose at the larger final counts, and 86 accepted runs, in 16 cells, had a timed insertion of 4.7 to 10.0 s; they are included. Using only repetitions in which all compared runs lasted at least 10 s, no conclusive faster-engine or `COPY`-versus-`INSERT` result in these cells reversed, although 9 and 7 of them, respectively, had no such repetition. Fig. 10 shows the rates (values in Table A3).

![Fig. 10. E3 insertion rate (documents/s, median over accepted repetitions, log scale) by method, document size and depth, for each batch size and index state. Whiskers: min–max over repetitions. The second tick line gives the cell's document count, which differs between cells. †: inconclusive (the faster of the two PostgreSQL methods versus MongoDB differs between repetitions); n/a: no accepted MongoDB run; n=2: two accepted MongoDB repetitions.](../../figures/fig_e3_insertion_rate.png)

**Methods and batch size.** `COPY` was faster than multi-row `INSERT` in all three repetitions in 32 of 36 cells, and in two of three in the other four. At 1 KiB with batches of 1,000, MongoDB was faster than both PostgreSQL methods in all repetitions in five of six cells; the exception was depth 1 with the index, where `COPY` was faster. With batches of 100, `COPY` was faster than MongoDB in all repetitions in three 1 KiB cells, and the other three were inconclusive. At 1 KiB, every batch-size comparison favored 1,000 over 100 documents for the same method, depth and index state: by 1.23 to 1.48 times for `INSERT`, 1.42 to 2.65 for `COPY` and 2.24 to 2.72 for MongoDB, at different document counts. At 4 and 16 KiB, the faster engine varied, and six of 12 cells at 4 KiB and four of 11 comparable cells at 16 KiB were inconclusive. Of the conclusive cells, MongoDB was faster in five and PostgreSQL in one at 4 KiB, and PostgreSQL in five and MongoDB in two at 16 KiB. The batch-size ratio at these sizes was 0.88 to 2.09, with no consistent direction. Overall, 13 of the 35 cells with results for both systems were inconclusive.

**Index cost.** Only three groups used the same count in both index states, all at 4 KiB: depth 1 with batch 100 (170,000 documents), depth 1 with batch 1,000 (410,000) and depth 5 with batch 100 (200,000). The ratio of the median rate with the index to that without was 0.918, 1.043 and 0.954 for `INSERT`, 0.915, 0.913 and 1.053 for `COPY`, and 0.893, 1.016 and 1.063 for MongoDB. Only for MongoDB at depth 1 with batch 100 did all repetitions with the index fall below all repetitions without it; the other eight ranges overlapped. The index effect is not reported for the other 15 groups, whose counts differ.
