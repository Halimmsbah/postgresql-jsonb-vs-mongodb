<!-- DRAFT for review (Step 4). New subsections of Section IV for E2 and E3. Not yet merged into 04_experimental_results.md; Sections I–VII unchanged. Every number is mapped to its source in section_IV_E2E3_evidence.md. -->

## H. Indexing Experiment (E2)

### 1) Runs and Reporting

E2 compared seven index configurations on six datasets: 1 and 16 KiB documents at depths 1 and 5 with 20,000 documents, and 1 KiB documents at depths 1 and 5 with 200,000 documents. The PostgreSQL configurations were the primary key only (PG-0), a B-tree expression index on `category` (PG-1), a compound B-tree expression index on `category` and `region` (PG-2) and a GIN `jsonb_path_ops` index on the whole document (PG-GIN). The MongoDB configurations were `_id` only (MG-0), a single-field index on `category` (MG-1) and a compound index on `category` and `region` (MG-2). Q1 selects one `category` value (about 20 documents at 20,000 and 200 at 200,000) and Q2 one `category` and one `region` value (about 1 and 10 documents). The 20,000-document datasets were run five times and the 200,000-document datasets three times, giving 182 runs. All 182 runs were accepted, and in every indexed run the recorded plan of every query parameter used the intended index.

Latency values are medians of the per-run P50 or P99 across repetitions. A PostgreSQL/MongoDB comparison of corresponding configurations (PG-0/MG-0, PG-1/MG-1, PG-2/MG-2) is classified as inconclusive when the faster engine differs between repetitions, as in E1; such comparisons are marked † in Table III. Fifty-one runs (plan orders 29–79) fell in a time window with elevated latency, described in Section IV-H6. The primary analysis uses all accepted runs; Table S1 repeats the statistics without the window runs. A statement below that does not hold in both versions is reported with the difference.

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

Each run applied 5,000 updates of E1's update mix, which modify `status` and `counter`. Neither field is indexed. Update overhead is the median update P50 with an index divided by that of the same system's baseline on the same dataset. Excluding the window runs, it was between 0.95 and 1.06 for every index in all six datasets, in both systems. With all runs, it was between 0.96 and 1.06 in five datasets. At 200,000 documents and depth 5, the values were 0.65 to 0.72, because two of the three baseline runs of each system fell in the window (Section IV-H6).

Measured by update P50, the PostgreSQL indexes therefore added no visible update latency, although the share of heap-only tuple (HOT) updates fell when an index was present. Without a secondary index the HOT share was 0.49 to 0.55 at 20,000 documents and 1 KiB, 0.94 at 16 KiB and 0.07 to 0.09 at 200,000 documents. With any of the three indexes it was 0.034 to 0.039, 0.000 and 0.004 to 0.008, respectively. A non-HOT update must recompute indexed expressions [10]. In MongoDB, an update maintains only the indexes whose keys it affects [13], and E2 updates did not change indexed fields. The measurement is therefore conditional on updates of non-indexed fields; updates of indexed fields were not tested.

### 6) Time-Clustered Latency Elevation

The 51 runs with plan orders 29 to 79 started between 16:18 and 17:34 on 11 December 2026, during an E2 stage that ran from 15:37 to 19:28. They covered all six datasets and all seven configurations, and their update P50 was elevated in every one of them. Relative to the other runs of the same dataset and configuration, the window runs showed:
- update P50 a median of 1.53 times higher (range 1.39 to 2.21);
- indexed-query P50 a median of 1.54 times higher (range 1.24 to 2.92);
- full-scan baseline query P50 a median of 1.10 times higher (range 1.01 to 2.20).

Within each window run, update latency was elevated throughout the measured update phase rather than in episodes. During the update phase, the dominant disk device recorded fewer writes per second in window runs than in the other runs (median 895 versus 1,403), with a higher mean write wait (0.55 versus 0.39 ms). The cause of the elevation was not established.

### 7) Sensitivity to the Window

Without the window runs (Table S1), every statement in Sections IV-H2 to IV-H5 holds, with the update-overhead difference already noted in Section IV-H5. The classification of the PostgreSQL/MongoDB comparisons changes in two places:
- PG-1/MG-1 is no longer inconclusive for Q2 at 16 KiB and depth 1, nor for Q1 and Q2 at 200,000 documents and depth 1; MongoDB is faster in all remaining repetitions.
- PG-1/MG-1 for Q2 at 16 KiB and depth 5, and PG-2/MG-2 for Q1 at 200,000 documents and depth 1, remain inconclusive in both versions.

## I. Bulk Insertion Experiment (E3)

### 1) Runs and Reporting

E3 measured three insertion methods: PostgreSQL multi-row `INSERT` per batch, PostgreSQL `COPY` per batch, and MongoDB unordered `insert_many`. The factors were batch sizes of 100 and 1,000 documents, the nine E1 size and depth combinations, and two index states: primary key only, or the PG-1 or MG-1 index. These form 36 cells, each run three times per method, for 324 planned runs. Durability settings were those of E1.

Each cell's document count was set from a one-repetition calibration at 20,000 documents, with a timed insertion of at least 10 s for the fastest method as the design target (Section III-K). The counts range from 40,000 to 760,000 documents. The 10 s target served measurement stability and was not a validity criterion. Insertion rates rose at the larger final counts, and 86 of the 320 accepted runs, in 16 of the 36 cells, had a timed insertion of 4.7 to 10.0 s; these runs are included. For comparison, E1 flagged measured phases shorter than 30 s for review. Using only repetitions in which all compared runs lasted at least 10 s, no conclusive faster-engine or `COPY`-versus-`INSERT` result in these 16 cells reversed, although 9 and 7 of them, respectively, had no such repetition. All methods and both systems in a cell used the same count, so engines and methods are compared within a cell. Counts differ between cells, including between the two index states of the same size, depth and batch size in 15 of 18 groups. Comparisons across cells therefore compare rates measured at different final table sizes.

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

Only in one case did all repetitions with the index fall below all repetitions without it: MongoDB at depth 1 with batch size 100. In the other eight method-group combinations the ranges overlapped. In the remaining 15 groups, the two index states used different document counts, so the effect of the index on insertion is not reported for them (Section IV-I1).

## Supplementary Tables

TABLE S1: E2 query latency excluding the window runs, median P50 (ms)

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

Excluding the window leaves one baseline run per system at 200,000 documents and depth 5. Update overhead without the window ranged from 0.95 to 1.06 in all datasets (Section IV-H5).

TABLE S2: Rejected E3 runs compared with accepted runs of the same cell and method: see `docs/e2e3/e3_final_counts_sensitivity.md`, which has 26 rows (20 with an accepted comparison; median ratio 1.06, range 0.77 to 1.36). The table is reproduced in the supplementary material.
