<!-- DRAFT paragraph for Section V (Discussion), to be placed later. Not merged. Sources: docs/e2e3/e1_update_clusters.md (scripts/e2e3_report.py, function e1), Section IV-F and Table II (E1), DECISIONS D-40/D-44. -->

**Time-clustered update latency in E1 and E2.** The latency elevation observed in E2 (Section IV-H6) has a counterpart in the E1 data. Applying the E2 criterion to E1 (a run's update P50 above 1.35 times the median of all E1 runs with updates for the same engine, 1.242 ms for PostgreSQL and 1.474 ms for MongoDB) marks 9 of the 108 E1 runs with updates.
- **The 16 KiB, depth-3, Workload A cell.** All six of its runs are marked: three per engine, with update P50 between 2.88 and 3.52 ms. They were contiguous in time (started between 06:01 and 06:17 on 6 December 2026). As in the E2 window, both engines were affected over a continuous period.
- **Three isolated PostgreSQL runs.** The remaining three marked runs are single PostgreSQL runs. Two of them are the slow repetitions shown in Table II: repetition 3 at 1 KiB, depth 1 (610.5 ops/s) and repetition 3 at 4 KiB, depth 1 (618.8 ops/s). The third is repetition 3 at 16 KiB, depth 1 (613.2 ops/s). In that cell, repetition 1 (609.5 ops/s) was similarly slow but is not marked, because its update P50 (1.372 ms) is below the threshold.

This whole-run criterion (9 of 108 runs) is narrower than the within-run episode analysis of Section IV-F (25 of 108 runs), which also counts elevation confined to part of the measured phase. Two further limits apply.
- **Time and cell confounded.** E1 ran the repetitions of a cell consecutively, so time and cell cannot be separated in the 16 KiB, depth-3 cluster.
- **No disk statistics.** E1 did not record host disk statistics, so the disk observations made for the E2 window cannot be checked for E1.

The pattern is reported as an observation; its cause was not established in either experiment.
