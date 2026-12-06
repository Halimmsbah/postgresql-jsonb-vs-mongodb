# M3 E1 results report: PostgreSQL 19.0 JSONB vs MongoDB 8.0.18

| | |
|---|---|
| Executed | 2026-12-06, 05:52–10:11 +0200, sequential, single client |
| Code | commit `bc34826` (runs record `dirty: true` only because of untracked non-code files) |
| Plan | `results/e1/plans/plan_seed42.json` (sha256 `f98688557282fc55…`), 27 cells × 3 reps × 2 engines = 162 runs, executed in plan order |
| Protocol | Q9 `reload`: reload → validate → stabilize → full workload-matched warm-up → measured phase on the same session → final-state verification |
| Counts | approved calibration (content sha256 `f768e742…`): C N=142,700 W=14,280; B N=122,760 W=12,280; A N=60,340 W=6,040 |
| Dataset | 20,000 documents per target, seed 42; sizes 1/4/16 KiB, depths 1/3/5 |
| Outcome | **162 accepted**, 0 flagged, 0 rejected, 0 aborted |
| Per-run data | `results/e1/summary/e1_runs_summary.csv` (sha256 `86589a9aae57d995b9af5af577221d16b3a638a8adacdbf9e18e362836f8075a`); raw folders `results/e1/raw/` (all 162 `SHA256SUMS` verify) |

**How values are aggregated.** All values are computed from the unrounded statistics in the raw `run.json` files.
* Throughput: measured operations / wall time of the measured loop, per run; the table shows the **median of the three repetitions** per cell and engine.
* Latency (client-observed, ms): each run's own P50/P95/P99 (numpy linear); the table shows the **median of the three per-run percentiles**, not percentiles pooled across runs.
* PG/Mongo: the **ratio of the two median throughputs** (> 1: PostgreSQL faster), not the median of per-repetition ratios. Per-repetition ratios are given where their direction is not consistent (see "Repetition spread").

This report is descriptive; statistical analysis is the next step.

## Workload C (read-only, 20:0)

| Size | Depth | PG ops/s | Mongo ops/s | PG/Mongo | PG read P50 / P95 / P99 | Mongo read P50 / P95 / P99 |
|---|---|---|---|---|---|---|
| 1 KiB | 1 | 3,233 | 2,198 | 1.47 | 0.306 / 0.354 / 0.385 | 0.448 / 0.524 / 0.581 |
| 1 KiB | 3 | 3,194 | 2,191 | 1.46 | 0.311 / 0.359 / 0.392 | 0.450 / 0.523 / 0.577 |
| 1 KiB | 5 | 3,158 | 2,174 | 1.45 | 0.313 / 0.362 / 0.391 | 0.453 / 0.527 / 0.576 |
| 4 KiB | 1 | 2,866 | 2,123 | 1.35 | 0.343 / 0.396 / 0.443 | 0.462 / 0.540 / 0.614 |
| 4 KiB | 3 | 2,866 | 2,156 | 1.33 | 0.343 / 0.396 / 0.432 | 0.456 / 0.532 / 0.585 |
| 4 KiB | 5 | 2,843 | 2,143 | 1.33 | 0.346 / 0.400 / 0.435 | 0.459 / 0.535 / 0.586 |
| 16 KiB | 1 | 2,640 | 2,126 | 1.24 | 0.372 / 0.434 / 0.479 | 0.462 / 0.538 / 0.590 |
| 16 KiB | 3 | 2,604 | 2,045 | 1.27 | 0.377 / 0.440 / 0.502 | 0.476 / 0.577 / 0.715 |
| 16 KiB | 5 | 2,637 | 2,099 | 1.26 | 0.373 / 0.433 / 0.478 | 0.468 / 0.551 / 0.613 |

## Workload B (read-mostly, 19:1)

| Size | Depth | PG ops/s | Mongo ops/s | PG/Mongo | PG read P50 / P95 / P99 | Mongo read P50 / P95 / P99 | PG update P50 / P95 / P99 | Mongo update P50 / P95 / P99 |
|---|---|---|---|---|---|---|---|---|
| 1 KiB | 1 | 2,801 | 1,955 | 1.43 | 0.308 / 0.361 / 0.393 | 0.449 / 0.529 / 0.586 | 1.153 / 1.319 / 1.833 | 1.453 / 2.699 / 3.062 |
| 1 KiB | 3 | 2,759 | 1,939 | 1.42 | 0.314 / 0.366 / 0.397 | 0.454 / 0.535 / 0.587 | 1.169 / 1.346 / 1.677 | 1.459 / 2.724 / 2.979 |
| 1 KiB | 5 | 2,746 | 1,928 | 1.42 | 0.317 / 0.368 / 0.396 | 0.457 / 0.536 / 0.590 | 1.158 / 1.306 / 1.692 | 1.467 / 2.704 / 3.006 |
| 4 KiB | 1 | 2,481 | 1,880 | 1.32 | 0.344 / 0.402 / 0.439 | 0.457 / 0.544 / 0.604 | 1.309 / 1.668 / 2.537 | 1.506 / 2.843 / 3.758 |
| 4 KiB | 3 | 2,504 | 1,869 | 1.34 | 0.347 / 0.405 / 0.443 | 0.461 / 0.542 / 0.593 | 1.242 / 1.431 / 2.183 | 1.497 / 2.901 / 3.402 |
| 4 KiB | 5 | 2,477 | 1,854 | 1.34 | 0.350 / 0.408 / 0.443 | 0.465 / 0.548 / 0.606 | 1.246 / 1.444 / 2.031 | 1.504 / 2.901 / 3.675 |
| 16 KiB | 1 | 2,326 | 1,835 | 1.27 | 0.373 / 0.438 / 0.482 | 0.464 / 0.547 / 0.604 | 1.347 / 1.620 / 2.579 | 1.509 / 2.973 / 4.322 |
| 16 KiB | 3 | 2,238 | 1,747 | 1.28 | 0.379 / 0.448 / 0.492 | 0.488 / 0.575 / 0.646 | 1.493 / 1.756 / 3.680 | 1.581 / 3.128 / 4.500 |
| 16 KiB | 5 | 2,289 | 1,795 | 1.28 | 0.379 / 0.446 / 0.488 | 0.474 / 0.558 / 0.617 | 1.352 / 1.552 / 2.759 | 1.524 / 3.004 / 4.120 |

## Workload A (update-heavy, 10:10)

| Size | Depth | PG ops/s | Mongo ops/s | PG/Mongo | PG read P50 / P95 / P99 | Mongo read P50 / P95 / P99 | PG update P50 / P95 / P99 | Mongo update P50 / P95 / P99 |
|---|---|---|---|---|---|---|---|---|
| 1 KiB | 1 | 1,288 | 1,032 | 1.25 | 0.341 / 0.417 / 0.459 | 0.481 / 0.568 / 0.641 | 1.134 / 1.327 / 2.676 | 1.361 / 2.532 / 2.778 |
| 1 KiB | 3 | 1,304 | 1,027 | 1.27 | 0.339 / 0.408 / 0.454 | 0.483 / 0.573 / 0.633 | 1.139 / 1.311 / 1.668 | 1.370 / 2.549 / 2.762 |
| 1 KiB | 5 | 1,079 | 950 | 1.14 | 0.345 / 0.418 / 0.495 | 0.508 / 0.633 / 0.751 | 1.155 / 2.639 / 3.283 | 1.449 / 2.644 / 3.139 |
| 4 KiB | 1 | 1,190 | 698 | 1.70 | 0.375 / 0.458 / 0.505 | 0.536 / 0.653 / 0.745 | 1.201 / 1.748 / 2.823 | 1.524 / 5.103 / 7.611 |
| 4 KiB | 3 | 1,216 | 916 | 1.33 | 0.372 / 0.448 / 0.493 | 0.501 / 0.600 / 0.691 | 1.220 / 1.420 / 1.857 | 1.403 / 2.699 / 3.124 |
| 4 KiB | 5 | 1,209 | 923 | 1.31 | 0.374 / 0.455 / 0.502 | 0.498 / 0.595 / 0.676 | 1.194 / 1.405 / 2.776 | 1.398 / 2.648 / 3.085 |
| 16 KiB | 1 | 613 | 759 | 0.81 | 0.440 / 0.554 / 0.624 | 0.532 / 0.657 / 0.745 | 1.372 / 4.144 / 8.868 | 1.472 / 4.891 / 6.692 |
| 16 KiB | 3 | 393 | 424 | 0.93 | 0.466 / 0.599 / 0.731 | 0.577 / 0.763 / 0.912 | 3.251 / 6.751 / 31.721 | 2.937 / 7.301 / 12.529 |
| 16 KiB | 5 | 723 | 784 | 0.92 | 0.433 / 0.547 / 0.636 | 0.521 / 0.659 / 0.754 | 1.348 / 4.265 / 12.446 | 1.461 / 3.913 / 5.734 |

## Repetition spread (throughput)

Max relative range across the three repetitions ((max − min) / median), per engine:

* postgres: median 1.2 %, max 54.8 % (1 KiB d1 A)
* mongo: median 1.5 %, max 40.8 % (4 KiB d1 A)

Cells with a repetition range above 10 % in either engine (throughput per rep 1 / 2 / 3, ops/s; range = (max − min) / median; PG runs with autovacuum overlapping the measured phase marked †):

| Cell | PostgreSQL | MongoDB |
|---|---|---|
| 1 KiB d1 A | 1,317† / 1,288† / 610† (55 %) | 1,035 / 1,032 / 857 (17 %) |
| 1 KiB d5 A | 1,079† / 1,187† / 994 (18 %) | 950 / 973 / 745 (24 %) |
| 4 KiB d1 A | 1,212 / 1,190 / 619 (50 %) | 698 / 918 / 633 (41 %) |
| 16 KiB d1 C | 2,652 / 2,636 / 2,640 (1 %) | 2,126 / 2,126 / 2,424 (14 %) |
| 16 KiB d1 A | 610 / 872 / 613 (43 %) | 676 / 858 / 759 (24 %) |
| 16 KiB d3 A | 393 / 405 / 392 (3 %) | 424 / 404 / 507 (24 %) |
| 16 KiB d5 A | 723 / 798 / 708 (12 %) | 825 / 735 / 784 (11 %) |

Per-repetition PG/Mongo throughput ratio, for every cell in which the direction is **not** the same in all three repetitions:

| Cell | Rep 1 | Rep 2 | Rep 3 | Ratio of medians |
|---|---|---|---|---|
| 1 KiB d1 A | 1.27 | 1.25 | 0.71 | 1.25 |
| 4 KiB d1 A | 1.74 | 1.30 | 0.98 | 1.70 |
| 16 KiB d1 A | 0.90 | 1.02 | 0.81 | 0.81 |
| 16 KiB d3 A | 0.93 | 1.00 | 0.77 | 0.93 |
| 16 KiB d5 A | 0.88 | 1.09 | 0.90 | 0.92 |

**Interpretation.** In 22 of 27 cells the faster engine is the same in all three repetitions; this includes every cell of workloads C and B, where PostgreSQL was faster in every repetition. In the 5 workload-A cells above, the direction differs between repetitions (or one repetition is a tie at 1.00), so at n = 3 these cells are **inconclusive** about which engine is faster; this applies in particular to 4 KiB d1 A (ratio of medians 1.70) and to all three 16 KiB A cells (0.81–0.93). They should be reported with their per-repetition values.

**Variability in workload A.** The large spread is concentrated in update-heavy workload A. All affected runs are `accepted` under the approved validity rules and are kept. The recorded data does not establish its cause:
* 1 KiB d1 A: PostgreSQL autovacuum overlapped the measured phase in **all three** repetitions, the two fast ones (1,317 and 1,288 ops/s) and the slow one (610 ops/s), so the overlap does not explain the slow repetition.
* 4 KiB d1 A: the slow PostgreSQL repetition (rep 3, 619 ops/s) had no autovacuum overlap; MongoDB also varied (633–918 ops/s).
* 16 KiB d1 A: PostgreSQL repetitions 1 and 3 were similar (610 and 613 ops/s) and repetition 2 was faster (872 ops/s), with no autovacuum overlap in any of them; MongoDB varied between 676 and 858 ops/s.

## Validity and background activity

* All 162 runs passed every post-run check (zero errors, one matched document per update, sampled reads, final state = replay of warm-up + measured schedules, no open transaction) and the validity rules (no swap in the measured window, available memory ≥ 1 GiB, monitor samples present).
* Client CPU > 90 % in > 10 % of samples: 0 runs flagged (none).
* PostgreSQL autovacuum overlapped the measured phase in 8 of 81 runs: 1 KiB d1 A, 1 KiB d3 A, 1 KiB d5 A. It occurred in fast and slow repetitions alike (see "Variability in workload A"); recorded, not suppressed (design §8.4).
* MongoDB checkpoints during the measured phase (all 81 numeric): distribution {1: 76, 2: 5}.

## Preservation checks after execution

* PostgreSQL and MongoDB `m2test_d3_plan`: content and metadata fingerprints equal the accepted values; PostgreSQL `pg_stat` counters unchanged; MongoDB 0 writes. `benchmark_documents` absent.
* Only `e1test_*` targets (9 per engine) and their `benchmark_metadata` entries were written.
* Incident `MANIFEST.sha256` and the pre-calibration snapshot `SHA256SUMS` verify; `results/m2/`, M1/M2 data, `config/`, `docker/` unchanged.
* Both containers restored to running after the last run.

## Limitations (from the approved design)

* WSL2 / Docker on one host, single client, 20,000-document datasets that fit in memory; warm cache.
* Client-side decoding differs (JSON text vs BSON) and is part of the client-observed latency.
* N_w/W were calibrated on 4 KiB/d3 only; measured durations ranged from 43.6 s to 154.1 s (no run under 30 s).
* Warm-up updates remain in the measured starting state (Q9 reload), identically for both engines.
