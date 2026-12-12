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

## G. Summary of Observed Results

The E1 results show workload-dependent performance differences between PostgreSQL JSONB and MongoDB. PostgreSQL achieved higher median throughput in all read-only and read-mostly cells, and the direction was consistent across all paired repetitions in those workloads. It also recorded lower read latency at P50, P95, and P99 in all 27 cells across the three workloads.

Under the update-heavy workload, the throughput comparison was less consistent. PostgreSQL was faster in every repetition in four cells, while five cells remained inconclusive. Update latency also varied by percentile, with PostgreSQL recording higher P99 latency in four Workload A cells.

Increasing document size was associated with lower throughput in the read-only and read-mostly workloads, although the relative throughput difference between the systems narrowed. Nesting-depth differences were small in those workloads and did not establish a distinct depth effect. Workload A showed larger variability and non-monotonic changes, preventing a clear attribution of its throughput patterns to document size or nesting depth.

These findings are limited to the primary-key point-read and point-update operations evaluated in E1. They do not establish comparative performance for insertion or alternative indexing strategies, which were not evaluated in this experiment.
