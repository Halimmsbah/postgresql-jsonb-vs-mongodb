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

TABLE S2: Rejected E3 runs compared with accepted runs of the same cell and method: see `docs/e2e3/e3_final_counts_sensitivity.md`, which has 26 rows (20 with an accepted comparison; median ratio 1.06, range 0.77 to 1.36). The table is reproduced in the supplementary material.
