# Parking lot (not done now)

Ideas and extras deferred so that E2/E3 finish within the two-day budget. Nothing here is executed in this round.

- Q3 score-range queries and the `jsonb_ops` GIN operator class (spec v1.3 §6).
- 4 KiB datasets and depth 3 in E2.
- GIN index as a second E3 index condition (GIN insert cost).
- Concurrent clients, larger-than-memory datasets, cold-cache runs, equalized cache sizes.
- TOAST storage-mode ablations (`EXTERNAL`/`MAIN`, `lz4` vs `pglz`) and serialization-cost isolation.
- Re-running E1 with the new instrumentation (plans, WAL/opLatencies, disk stats).
- Paper title: the approved E1-only title ("…for Primary-Key Document Access…") will not fit once E2 is reported; revisit in the Step 5 revision pass.
- **Pre-submission:** create the public GitHub repository and the Zenodo DOI; replace "[repository URL to be added]" in the Data and Code Availability section.
- Updates that modify indexed fields (category/region) in E2, to measure index-key maintenance in both engines.
- Test the client-side hypothesis for the depth-5 Q1 P99 (D-41/D-45): e.g. repeat a 200k d5 indexed cell with Python `gc` disabled or frozen during the timed loop, and compare the slow-query pattern.
- Analyze the E2 PostgreSQL buffer counters (`pg_statio_user_tables` block reads/hits, recorded for every E2 run, counters `statio`; D-27): cache regime at 200k × 1 KiB and 16 KiB versus `shared_buffers`. Recorded but not analyzed in the paper (VI-E, user decision 2026-12-12).
