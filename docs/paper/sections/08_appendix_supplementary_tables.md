# APPENDIX: SUPPLEMENTARY TABLES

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

Excluding the window leaves one baseline run per system at 200,000 documents and depth 5. Update overhead without the window ranged from 0.95 to 1.06 in all datasets (Section IV-G5).

TABLE S2: Rejected E3 runs compared with accepted runs of the same cell and method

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
