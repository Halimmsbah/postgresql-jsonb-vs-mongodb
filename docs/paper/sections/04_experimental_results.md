# IV. EXPERIMENTAL RESULTS

## A. Overview of Experimental Results

The E1 experiment comprised 27 experimental cells formed by combining three document sizes (1, 4, and 16 KiB), three nesting depths (1, 3, and 5), and three workload configurations (C, B, and A). Each cell was executed three times on PostgreSQL 19.0 and MongoDB 8.0.18, resulting in 162 measured runs: 81 per database system. All 162 runs passed the predefined acceptance checks, with no flagged, rejected, or aborted measured runs.

Throughput is reported as the median of the three repetitions, accompanied by the minimum–maximum range. Latency values represent the median of the three per-run latency percentiles (P50, P95, and P99); percentiles were not pooled across repetitions. The PostgreSQL-to-MongoDB throughput ratio is calculated by dividing the median PostgreSQL throughput by the median MongoDB throughput. A ratio above 1.0 therefore indicates higher median throughput for PostgreSQL. These statistics are descriptive; no statistical-significance testing was performed.

The results are presented by workload because the relative performance of the two database systems varied with the read-to-update composition. Document-size and nesting-depth observations are then summarized across the workloads. Median throughput is shown by document size in Fig. 1 and by nesting depth in Fig. 2. Fig. 3 presents the PostgreSQL-to-MongoDB throughput ratios, including the ratio within each repetition, so the paired per-repetition ratios behind each median ratio can be read from it. Fig. 4 and Fig. 5 present read and update latency, and Fig. 6 presents the individual Workload A repetitions.

![Fig. 1. Throughput versus document size for Workloads C, B and A. Lines connect cells of equal nesting depth (solid: depth 1, dashed: depth 3, dotted: depth 5; filled markers: depth 1). Points: median of three repetitions; bars: range of the three repetitions. The size axis is logarithmic (base 2). Note the different y-axis ranges per workload.](../../../results/e1/figures/fig1_throughput_by_size.png)

![Fig. 2. Throughput versus nesting depth for Workloads C, B and A. Lines connect cells of equal document size (solid: 1 KiB, dashed: 4 KiB, dotted: 16 KiB). Points: median; bars: range of three repetitions. Engines are offset slightly on the x-axis for legibility.](../../../results/e1/figures/fig2_throughput_by_depth.png)

## B. Workload C: Read-Only Workload

Workload C consisted exclusively of point-read operations, with 20 reads and no updates in each 20-operation block. PostgreSQL achieved higher median throughput than MongoDB in all nine experimental cells (Fig. 1). The PostgreSQL-to-MongoDB throughput ratio ranged from 1.242 to 1.471 (Fig. 3), corresponding to a consistent PostgreSQL advantage across the tested document sizes and nesting depths.

The direction of this result was also consistent across all 27 paired repetitions: PostgreSQL achieved higher throughput in every repetition pair. The per-repetition ratios ranged from 1.089 to 1.477. The lowest value occurred at 16 KiB and depth 1, where MongoDB's third repetition achieved higher throughput than its other two repetitions, reducing the corresponding paired ratio.

Read latency showed the same overall direction (Fig. 4). PostgreSQL recorded lower cell-median P50, P95, and P99 read latency in all nine cells. Its median P50 values ranged from 0.306 to 0.377 ms, compared with 0.448 to 0.476 ms for MongoDB.

The throughput advantage narrowed as document size increased. Across the three nesting depths, the ratio ranged from 1.453 to 1.471 at 1 KiB, from 1.327 to 1.350 at 4 KiB, and from 1.242 to 1.273 at 16 KiB. Thus, although PostgreSQL remained faster in every read-only cell, the relative difference between the systems was smaller for larger documents.

![Fig. 3. PostgreSQL/MongoDB throughput ratio for all 27 cells. Black bar: ratio of the median throughputs; open grey markers: ratio within each repetition (circle, triangle, diamond = repetitions 1, 2, 3). Dashed line: parity (1.0); values above 1.0 mean PostgreSQL was faster. Shaded cells: the faster engine differs between repetitions.](../../../results/e1/figures/fig3_throughput_ratio.png)

![Fig. 4. Read latency (P50, P95, P99) per cell for Workloads C (top), B (middle) and A (bottom). Points: median of the three per-run percentiles; bars: their range. Linear y-axis starting at zero.](../../../results/e1/figures/fig4_read_latency.png)

## C. Workload B: Read-Mostly Workload

Workload B consisted of 19 reads and one update per 20-operation block, representing a 95:5 read-to-update ratio. PostgreSQL achieved higher median throughput in all nine cells (Fig. 1). The ratio of median throughputs ranged from 1.267 to 1.433 (Fig. 3). PostgreSQL was also faster in all 27 paired repetitions, with per-repetition ratios between 1.249 and 1.443.

The read-latency results were consistent with the throughput comparison. PostgreSQL recorded lower P50, P95, and P99 read latency in every cell (Fig. 4). Median read P50 ranged from 0.308 to 0.379 ms for PostgreSQL and from 0.449 to 0.488 ms for MongoDB.

PostgreSQL also recorded lower update latency at all three reported percentiles in all nine cells (Fig. 5). Its update P50 ranged from 1.153 to 1.493 ms, compared with 1.453 to 1.581 ms for MongoDB. The difference was particularly visible at P95: MongoDB's P95 update latency was approximately 1.70 to 2.07 times the corresponding PostgreSQL value across the nine cells.

As in Workload C, the relative throughput advantage narrowed with increasing document size. Across nesting depths, the PostgreSQL-to-MongoDB ratio ranged from 1.423 to 1.433 at 1 KiB, 1.319 to 1.340 at 4 KiB, and 1.267 to 1.281 at 16 KiB.

No Workload B cell exhibited a throughput range greater than 10% across its three repetitions. The largest range was 3.89%, observed for MongoDB at 16 KiB and depth 3.

![Fig. 5. Update latency (P50, P95, P99) per cell for Workloads B (top) and A (bottom); Workload C has no updates. Points: median of the three per-run percentiles; bars: their range. Logarithmic y-axis because the A P99 values span 1.7–31.7 ms.](../../../results/e1/figures/fig5_update_latency.png)

## D. Workload A: Update-Heavy Workload

Workload A consisted of ten reads and ten updates per 20-operation block, representing a 50:50 read-to-update ratio. Unlike Workloads C and B, its results showed substantial variation across experimental cells and repetitions.

The ratio of median throughputs ranged from 0.807 to 1.705 (Fig. 3). It was above 1.0 in six cells, all at 1 KiB and 4 KiB, and below 1.0 in the three cells at 16 KiB. However, the ratio of medians alone does not establish a consistent winner across repetitions.

PostgreSQL achieved higher throughput in all three repetitions in four cells: 1 KiB at depths 3 and 5, and 4 KiB at depths 3 and 5. In the remaining five cells, the direction of the paired comparison changed across repetitions. These cells, shaded in Fig. 3 and Fig. 6, are therefore classified as inconclusive at three repetitions.

The three 16 KiB cells require particular care. Their median throughput ratios were 0.807, 0.926, and 0.922 at depths 1, 3, and 5, respectively. Although these median ratios favor MongoDB, each cell contained one repetition in which PostgreSQL achieved higher throughput. For example, the per-repetition ratios at 16 KiB and depth 3 were 0.926, 1.004, and 0.773. The second repetition therefore slightly favored PostgreSQL (405.1 versus 403.5 ops/s). Consequently, none of the three 16 KiB cells supports a conclusive claim that MongoDB was faster.

Read latency was more consistent than throughput. PostgreSQL recorded lower P50, P95, and P99 read latency in all nine Workload A cells (Fig. 4). Median read P50 ranged from 0.339 to 0.466 ms for PostgreSQL and from 0.481 to 0.577 ms for MongoDB.

Update latency, however, depended on the percentile considered (Fig. 5). PostgreSQL had lower update P50 in eight of nine cells; the exception was 16 KiB at depth 3, where PostgreSQL recorded 3.251 ms compared with MongoDB's 2.937 ms. At P95, PostgreSQL was lower in eight cells, with the exception at 16 KiB and depth 5 (4.265 ms versus 3.913 ms). At P99, PostgreSQL recorded higher latency than MongoDB in four cells: 1 KiB at depth 5, and 16 KiB at depths 1, 3, and 5. The largest difference occurred at 16 KiB and depth 3, where the P99 values were 31.721 ms for PostgreSQL and 12.529 ms for MongoDB. At 16 KiB, the mean update latency, calculated as the median of the three per-run means, was higher for PostgreSQL than for MongoDB at all three depths: 2.79 versus 2.09 ms at depth 1, 4.61 versus 4.13 ms at depth 3, and 2.32 versus 2.01 ms at depth 5. This was also the case at depths 1 and 5, where PostgreSQL's update P50 was lower.

Across all sizes and depths, median throughput followed the same workload ordering for both systems: Workload A produced lower throughput than Workload B, which in turn produced lower throughput than Workload C. Workload A also exhibited the largest repetition variability. Calculated from the per-run latency records, updates accounted for 75% to 91% of the summed request latency in Workload A (77% to 91% for PostgreSQL and 75% to 88% for MongoDB), compared with 15% to 18% in Workload B.

![Fig. 6. Individual repetitions in Workload A, by document size and depth. PostgreSQL left, MongoDB right of each depth position; marker shape = repetition (circle, triangle, diamond = 1, 2, 3); horizontal bar = median. Open PostgreSQL markers: PostgreSQL autovacuum overlapped that run's measured phase. Shaded: the faster engine differs between repetitions.](../../../results/e1/figures/fig6_workload_a_variability.png)

## E. Effects of Document Size and Nesting Depth

### 1) Document Size

For Workloads C and B, median throughput decreased as document size increased from 1 to 16 KiB (Fig. 1). In Workload C, PostgreSQL throughput decreased by approximately 16.5% to 18.4% across the three depths, while MongoDB throughput decreased by approximately 3.3% to 6.7%. In Workload B, the corresponding decreases were approximately 16.6% to 18.9% for PostgreSQL and 6.1% to 9.9% for MongoDB. For PostgreSQL, the throughput decrease from 1 to 4 KiB was 9.2% to 11.4% across Workloads C and B and the three depths, compared with 6.3% to 10.6% from 4 to 16 KiB. Although the percentage decreases were of a similar magnitude, the first occurred over a 3 KiB increase in document size, whereas the second occurred over a 12 KiB increase. The larger reduction per added KiB therefore occurred in the first step. The run diagnostics also recorded a corresponding change in PostgreSQL's physical storage: after loading, the 1 KiB documents were held in the main table (heap 22.8–26.1 MiB, with no TOAST data), whereas at 4 and 16 KiB almost all document data was stored in the out-of-line TOAST relation (heap 1.2 MiB; TOAST 59.5 MiB and 197.4–197.5 MiB, respectively).

The larger throughput reduction for PostgreSQL resulted in a narrower relative advantage at 16 KiB than at 1 KiB in both workloads. Nevertheless, PostgreSQL retained higher median throughput in every cell of Workloads C and B.

Read P50 latency also increased with document size in these workloads. From 1 to 16 KiB, the increase ranged from 19.1% to 21.8% for PostgreSQL and from 3.1% to 7.5% for MongoDB.

The size-related pattern was less consistent in Workload A. Throughput changes were non-monotonic in some depth configurations, and the large repetition ranges in several cells complicate comparisons across sizes. In particular, all three 16 KiB Workload A cells were inconclusive at three repetitions. Therefore, the Workload A results do not support an unqualified conclusion about the effect of document size.

### 2) Nesting Depth

For the read-only and read-mostly workloads, changing nesting depth from 1 to 5 produced relatively small differences in median throughput (Fig. 2). Across the tested sizes, the changes ranged from −2.3% to −0.1% for PostgreSQL and from −1.3% to +0.9% for MongoDB in Workload C. In Workload B, the corresponding ranges were −1.9% to −0.2% and −2.2% to −1.4%.

These differences were of a similar order to the typical repetition spread across cells. At 16 KiB, however, depth 3 produced the lowest median throughput of the three depths for both systems in all three workloads, up to 4.8% below depth 1 in Workloads C and B. Because this pattern is non-monotonic, it is not interpreted as a nesting-depth effect, and its cause was not determined. Accordingly, the observed values do not establish a distinct nesting-depth effect in Workloads C and B.

Workload A showed larger but non-monotonic changes. The throughput difference between depths 1 and 5 varied in direction across document sizes, from −16.2% to +18.0% for PostgreSQL and from −7.9% to +32.2% for MongoDB. The 16 KiB, depth-3 configuration also produced the lowest median throughput for both systems in this workload. However, this configuration coincided with elevated update-latency episodes and substantial repetition-level variation.

Furthermore, nesting depth and the path length to the updated attributes were varied together: the mutable fields were located at the deepest object level. Their individual effects therefore cannot be isolated in E1. The observed depth-related differences should be interpreted as the combined effect of structural nesting and update-path length, rather than as an independent measurement of nesting alone.

## F. Repetition Variability and Inconclusive Results

Five Workload A cells exhibited a change in the faster engine across the three paired repetitions. These were 1 KiB at depth 1, 4 KiB at depth 1, and 16 KiB at depths 1, 3, and 5. All three per-repetition throughput values for both systems are reported in Table II to make the direction changes explicit.

TABLE II: Per-repetition throughput in inconclusive Workload A cells

| Cell | PostgreSQL, rep 1 / 2 / 3 (ops/s) | MongoDB, rep 1 / 2 / 3 (ops/s) | PG/Mongo ratio, rep 1 / 2 / 3 |
|---|---|---|---|
| 1 KiB, depth 1 | 1,316.6 / 1,288.1 / 610.5 | 1,035.2 / 1,032.0 / 856.7 | 1.272 / 1.248 / 0.713 |
| 4 KiB, depth 1 | 1,212.1 / 1,189.8 / 618.8 | 698.0 / 918.0 / 632.9 | 1.736 / 1.296 / 0.978 |
| 16 KiB, depth 1 | 609.5 / 872.3 / 613.2 | 675.9 / 857.8 / 759.4 | 0.902 / 1.017 / 0.807 |
| 16 KiB, depth 3 | 392.8 / 405.1 / 391.6 | 424.3 / 403.5 / 506.6 | 0.926 / 1.004 / 0.773 |
| 16 KiB, depth 5 | 723.5 / 797.9 / 708.1 | 824.8 / 734.9 / 784.3 | 0.877 / 1.086 / 0.903 |

Seven distinct cells, including all five inconclusive cells, exhibited a throughput range greater than 10% in at least one database system, where the range is calculated as (maximum − minimum) divided by the median. This set included six Workload A cells and one read-only cell (16 KiB, depth 1, Workload C). A range above 10% did not necessarily imply an inconclusive engine comparison: for example, PostgreSQL was faster in all three repetitions at 1 KiB, depth 5, Workload A, despite the range exceeding 10% for both systems.

The variability analysis identified episodes of elevated update latency in 25 of the 108 measured runs containing updates. These episodes appeared in both database systems and clustered in time. In affected repetitions, update latency was elevated for part or all of the measured phase, while read latency changed much less. The cause of these episodes was not established by the available diagnostics.

Background activity was recorded rather than suppressed. PostgreSQL autovacuum overlapped eight measured runs, all in 1 KiB Workload A configurations (Fig. 6). Requested PostgreSQL checkpoints occurred during the measured phase only in the nine 16 KiB Workload A runs. MongoDB recorded one WiredTiger checkpoint during the measured phase in 76 runs and two in 5 runs. These observations did not distinguish consistently between faster and slower repetitions and are not treated as explanations for the observed variability.

The results should therefore be interpreted descriptively. With only three repetitions per cell, the five inconsistent Workload A comparisons remain inconclusive, and the cause of the observed latency episodes remains unresolved.

## G. Indexing Experiment (E2)

### 1) Runs and Reporting

E2 compared the seven index configurations of Section III-J (PG-0, PG-1, PG-2 and PG-GIN in PostgreSQL; MG-0, MG-1 and MG-2 in MongoDB) on six datasets. All 182 runs were accepted, and in every indexed run the recorded plan of every query parameter used the intended index. Table III reports the median P50 of Q1 (about 20 documents at 20,000 and 200 at 200,000) and of Q2 (about 1 and 10 documents). Inconclusive comparisons (Section III-J) are marked †. The 51 window runs (plan orders 29–79) are counted in Table III and described in Section IV-G6; Table S1 repeats the statistics without them.

TABLE III: E2 query latency, median P50 (ms)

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

Bold: lowest Q2 value in the dataset. †: faster engine differs between repetitions for that PostgreSQL/MongoDB pair (inconclusive). PG-GIN has no MongoDB counterpart. Window runs: runs of that dataset in plan orders 29–79 / all runs of that dataset.

### 2) Full-Scan Baselines

Without a secondary index, both systems scanned the whole table or collection. PostgreSQL had the lower P50 at 1 KiB and MongoDB at 16 KiB, in all repetitions and for both queries. At 1 KiB, PostgreSQL's Q1 P50 was 4.579 and 9.643 ms with 20,000 documents and 58.967 and 93.959 ms with 200,000 documents, against 18.604 to 215.913 ms for MongoDB. At 16 KiB, MongoDB recorded 22.428 and 34.356 ms, against 234.616 and 239.891 ms for PostgreSQL. This reversal is consistent with the documented out-of-line storage of large `jsonb` values in PostgreSQL [4], which E1 recorded at 4 and 16 KiB (Section IV-E). E2 did not isolate the cost of retrieving that storage.

### 3) Indexed Queries

For Q2, PG-2 recorded the lowest median P50 of all seven configurations in every dataset, from 0.297 to 0.432 ms. It was also faster than MG-2 in every repetition of every dataset. Within PostgreSQL, the difference between PG-2 and PG-GIN was small at 20,000 documents and 1 KiB (0.297 versus 0.310 ms and 0.304 versus 0.308 ms), and PG-GIN had the lower Q2 P50 in one of five repetitions at depth 1 and two of five at depth 5.

The single-field indexes behaved differently in the two systems for Q2. At 16 KiB, PG-1 recorded 0.654 and 0.602 ms, about 1.9 and 1.7 times PG-2 (0.341 and 0.349 ms). MG-1 recorded 0.576 and 0.595 ms, about 1.1 times MG-2 (0.522 and 0.536 ms). At 200,000 documents the ratio was 3.3 and 3.8 for PostgreSQL and 1.8 for MongoDB at both depths. MongoDB's recorded plans show that MG-1 examined all documents of the selected category to return the Q2 result (20 documents for 1 at 20,000; 200 for 10 at 200,000), whereas MG-2 examined only the returned documents. This is consistent with the documented behavior of compound indexes [11]. PostgreSQL's plans used the PG-1 index in a bitmap heap scan; the number of rows it examined was not recorded.

For Q1, the faster system changed with document size and dataset size. At 20,000 documents and 1 KiB, all three PostgreSQL indexes (0.451 to 0.554 ms) were faster than both MongoDB indexes (0.575 to 0.643 ms), and the paired comparisons favored PostgreSQL in every repetition. At 16 KiB, MongoDB's indexes (0.787 to 0.935 ms) were faster than PostgreSQL's (1.432 to 1.878 ms) in every repetition. At 200,000 documents and depth 5, MongoDB was faster in every repetition (2.716 and 2.920 ms versus 3.332 to 4.331 ms). At 200,000 documents and depth 1, both index pairs were inconclusive, and the five indexed configurations lay between 1.987 and 2.643 ms.

At 200,000 documents and depth 5, the Q1 P99 of all five indexed configurations was 16.99 to 20.09 ms, compared with 2.22 to 4.77 ms at depth 1. This occurred in both systems and in all three repetitions. The slow queries were not specific to query parameters: about 1.5 queries per round of 200 exceeded 10 ms, at regular intervals. The cause was not investigated.

### 4) Index Size and Build Time

TABLE IV: Index size (MiB) and median build time (s)

| Dataset | PG-1 | PG-2 | PG-GIN | MG-1 | MG-2 |
|---|---|---|---|---|---|
| 20k, 1 KiB, d1 | 0.16 / 0.016 | 0.62 / 0.019 | 5.75 / 0.186 | 0.20 / 0.049 | 0.31 / 0.047 |
| 20k, 1 KiB, d5 | 0.16 / 0.018 | 0.62 / 0.023 | 19.09 / 0.619 | 0.20 / 0.045 | 0.31 / 0.049 |
| 20k, 16 KiB, d1 | 0.16 / 0.258 | 0.62 / 0.419 | 5.59 / 0.577 | 0.20 / 0.049 | 0.31 / 0.051 |
| 20k, 16 KiB, d5 | 0.16 / 0.259 | 0.62 / 0.422 | 18.55 / 1.093 | 0.20 / 0.060 | 0.31 / 0.066 |
| 200k, 1 KiB, d1 | 1.32 / 0.099 | 1.97 / 0.140 | 51.81 / 1.774 | 1.74 / 0.326 | 2.73 / 0.333 |
| 200k, 1 KiB, d5 | 1.32 / 0.124 | 1.97 / 0.174 | 167.99 / 5.734 | 1.74 / 0.351 | 2.73 / 0.384 |

Sizes are from the storage statistics recorded after each build. They were identical in all repetitions except one PG-GIN cell, which had two distinct values.

The B-tree indexes of both systems had the same size at both document sizes and both depths for a given number of documents. The GIN `jsonb_path_ops` index grew by a factor of about 3.3 from depth 1 to depth 5 (3.32 at both 20,000-document sizes and 3.24 at 200,000), and changed by less than 3% between 1 and 16 KiB. The PostgreSQL documentation states that this operator class creates one index item for each value in the data, including array elements, as a hash of the value and the keys leading to it [2]. In the generated documents, depth determines the number of values (12 at depth 1, 40 at depth 5), whereas document size changes only the length of the text strings (Section III-D). The observed growth is consistent with this.

Building a PostgreSQL B-tree index took about 14 to 22 times longer at 16 KiB than at 1 KiB (0.258 to 0.422 s versus 0.016 to 0.023 s) for indexes of the same size, whereas MongoDB's build times differed by a factor of at most 1.4. This is consistent with the index expression being evaluated on out-of-line stored documents at 16 KiB [4], [10]; the build components were not timed separately. GIN builds took the longest in every dataset.

### 5) Update Overhead with Indexes

Each run applied 5,000 updates of E1's update mix, which modify `status` and `counter`. Neither field is indexed by PG-1, PG-2, MG-1 or MG-2. PG-GIN, by contrast, indexes every value of the document, including these two fields, so each update changes its entries. Update overhead is the median update P50 with an index divided by that of the same system's baseline on the same dataset. Excluding the window runs, it was between 0.95 and 1.06 for every index in all six datasets, in both systems. With all runs, it was between 0.96 and 1.06 in five datasets. At 200,000 documents and depth 5, the values were 0.65 to 0.72, because two of the three baseline runs of each system fell in the window (Section IV-G6).

Measured by update P50, the PostgreSQL indexes therefore added no visible update latency, although the share of heap-only tuple (HOT) updates fell when an index was present. Without a secondary index the HOT share was 0.49 to 0.55 at 20,000 documents and 1 KiB, 0.94 at 16 KiB and 0.07 to 0.09 at 200,000 documents. With any of the three indexes it was 0.034 to 0.039, 0.000 and 0.004 to 0.008, respectively. A non-HOT update must recompute indexed expressions [10]. In MongoDB, an update maintains only the indexes whose keys it affects [13], and E2 updates did not change the fields indexed by MG-1 or MG-2. The update overhead of PG-GIN, whose entries the updates did change, lay in the same range as that of the B-tree indexes (0.96 to 1.04 in the five datasets with all runs; 0.96 to 1.06 in all six without the window). For the B-tree and MongoDB indexes, the measurement is conditional on updates of non-indexed fields; updates of the fields they index were not tested.

### 6) Time-Clustered Latency Elevation

The 51 runs with plan orders 29 to 79 started between 16:18 and 17:34 on 11 December 2026, during an E2 stage that ran from 15:37 to 19:28. They covered all six datasets and all seven configurations, and their update P50 was elevated in every one of them. Relative to the other runs of the same dataset and configuration, the window runs showed:
- update P50 a median of 1.53 times higher (range 1.39 to 2.21);
- indexed-query P50 a median of 1.54 times higher (range 1.24 to 2.92);
- full-scan baseline query P50 a median of 1.10 times higher (range 1.01 to 2.20).

Within each window run, update latency was elevated throughout the measured update phase rather than in episodes. During the update phase, the dominant disk device recorded fewer writes per second in window runs than in the other runs (median 895 versus 1,403), with a higher mean write wait (0.55 versus 0.39 ms). The cause of the elevation was not established.

### 7) Sensitivity to the Window

Without the window runs (Table S1), every statement in Sections IV-G2 to IV-G5 holds, with the update-overhead difference already noted in Section IV-G5. The classification of the PostgreSQL/MongoDB comparisons changes in two places:
- PG-1/MG-1 is no longer inconclusive for Q2 at 16 KiB and depth 1, nor for Q1 and Q2 at 200,000 documents and depth 1; MongoDB is faster in all remaining repetitions.
- PG-1/MG-1 for Q2 at 16 KiB and depth 5, and PG-2/MG-2 for Q1 at 200,000 documents and depth 1, remain inconclusive in both versions.

## H. Bulk-Insertion Experiment (E3)

### 1) Runs and Reporting

E3 compared the three insertion methods of Section III-K in 36 cells, with 324 planned runs.

Document counts were set per cell from a calibration at 20,000 documents (Section III-K) and range from 40,000 to 760,000. The 10 s minimum insertion time was a design target for measurement stability, not a validity criterion. Insertion rates rose at the larger final counts, and 86 of the 320 accepted runs, in 16 of the 36 cells, had a timed insertion of 4.7 to 10.0 s; these runs are included. For comparison, E1 flagged measured phases shorter than 30 s for review. Using only repetitions in which all compared runs lasted at least 10 s, no conclusive faster-engine or `COPY`-versus-`INSERT` result in these 16 cells reversed, although 9 and 7 of them, respectively, had no such repetition. All methods and both systems in a cell used the same count, so engines and methods are compared within a cell. Counts differ between cells, including between the two index states of the same size, depth and batch size in 15 of 18 groups. Comparisons across cells therefore compare rates measured at different final table sizes.

There were 346 run attempts:
- 320 were accepted.
- 26 were rejected under E1's swap rule, which allows no swap activity during the measured interval; swap-in was zero in all of them. Of the rejected runs, 25 were MongoDB runs and one a PostgreSQL run.
- Each plan position without an accepted run was retried once. This applied to 22 positions; 18 retries were accepted.

The four plan positions that remain without an accepted run are all MongoDB runs at 16 KiB and depth 3. As a result, the cell at batch size 1,000 without an index has no MongoDB result, and the cell at batch size 100 with an index has two MongoDB repetitions. Table S2 compares each rejected run's insertion rate with the accepted runs of the same cell and method. The median ratio was 1.06 (range 0.77 to 1.36, 20 runs). Rejected runs are not used in the results. Table V reports the median insertion rate per cell.

TABLE V: E3 median insertion rate (documents/s; accepted repetitions in parentheses where fewer than three)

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

Faster engine: the faster PostgreSQL method compared with MongoDB in each repetition; "inconclusive" means the faster engine differs between repetitions.

### 2) Methods and Batch Size

Within PostgreSQL, `COPY` achieved a higher rate than multi-row `INSERT` in all three repetitions in 32 of 36 cells, and in two of three repetitions in the other four.

At 1 KiB the results followed a consistent pattern. With batches of 1,000 documents, MongoDB was faster than both PostgreSQL methods in all repetitions in five of six cells, at 53,030 to 75,692 documents/s. The exception was depth 1 with an index, where `COPY` was faster in all repetitions (75,124 versus 65,822 documents/s). With batches of 100 documents, `COPY` was faster than MongoDB in all repetitions in three cells, and the other three were inconclusive. Every 1 KiB comparison of batch sizes showed a higher rate at 1,000 documents than at 100 documents for the same method, depth and index state:
- `INSERT`: 1.23 to 1.48 times higher;
- `COPY`: 1.42 to 2.65 times higher;
- MongoDB: 2.24 to 2.72 times higher.

These comparisons involve different document counts.

At 4 and 16 KiB the faster engine varied between cells, and many comparisons were inconclusive: six of 12 cells at 4 KiB and four of 11 comparable cells at 16 KiB. Of the conclusive cells, MongoDB was faster in five and PostgreSQL in one at 4 KiB, while PostgreSQL was faster in five and MongoDB in two at 16 KiB. The batch-size ratio at these sizes ranged from 0.88 to 2.09, with no consistent direction. Across all sizes, 13 of the 35 cells with results for both systems were inconclusive.

### 3) Index Cost on Insertion

The cost of the index during insertion can be compared only where both index states used the same document count. This applies to three groups, all at 4 KiB:
- depth 1, batch 100 (170,000 documents);
- depth 1, batch 1,000 (410,000 documents);
- depth 5, batch 100 (200,000 documents).

In these groups, the ratio of the median rate with the index to that without it was:
- `INSERT`: 0.918, 1.043 and 0.954;
- `COPY`: 0.915, 0.913 and 1.053;
- MongoDB: 0.893, 1.016 and 1.063.

Only in one case did all repetitions with the index fall below all repetitions without it: MongoDB at depth 1 with batch size 100. In the other eight method-group combinations the ranges overlapped. In the remaining 15 groups, the two index states used different document counts, so the effect of the index on insertion is not reported for them (Section IV-H1).

## I. Summary of Observed Results

The E1 results show workload-dependent performance differences between PostgreSQL JSONB and MongoDB. PostgreSQL achieved higher median throughput in all read-only and read-mostly cells, and the direction was consistent across all paired repetitions in those workloads. It also recorded lower read latency at P50, P95, and P99 in all 27 cells across the three workloads. Under the update-heavy workload, the throughput comparison was less consistent: PostgreSQL was faster in every repetition in four cells, five cells remained inconclusive, and PostgreSQL recorded higher P99 update latency in four cells. Increasing document size was associated with lower throughput in the read-only and read-mostly workloads, although the relative throughput difference between the systems narrowed. Nesting-depth differences were small in those workloads, and Workload A showed larger variability and non-monotonic changes.

In E2, the faster system depended on the index and the query. With the compound indexes, PostgreSQL had the lowest latency for the two-field query in every dataset and was faster than MongoDB in every repetition; with the single-field indexes, its latency for that query rose more than MongoDB's. Without a secondary index, PostgreSQL was faster at 1 KiB and MongoDB at 16 KiB. B-tree index sizes did not depend on document size, the GIN index grew with nesting depth, and no index visibly changed median update latency. These statements hold with and without the 51 window runs, apart from the differences stated in Section IV-G7.

In E3, `COPY` was faster than multi-row `INSERT` in almost every cell. MongoDB was faster at 1 KiB with batches of 1,000 documents, PostgreSQL in most conclusive cells at 16 KiB, and many cells at 4 and 16 KiB were inconclusive. Where the two index states could be compared at equal document counts, the index changed insertion rates by at most 11%.

These findings are limited to the access paths and conditions tested in the three experiments.
