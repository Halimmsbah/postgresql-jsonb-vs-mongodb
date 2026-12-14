# APPENDIX

TABLE A1: E1 measured and warm-up operation counts (approved before any measured run)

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
