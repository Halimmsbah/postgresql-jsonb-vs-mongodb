# M1 - Local Validation Report

**Date:** 2026-12-04
**Milestone:** M1 - Document Generator and Validation
**Generator version:** 0.2.0 (Step 1 patch)
**Status:** PASS on DBResearch WSL environment

## 1. Environment

- OS: Ubuntu 24.04 LTS on WSL2 (DBResearch)
- Python: 3.12.3
- CPU threads visible to WSL: 12
- RAM visible to WSL: approximately 6.7 GiB
- Docker Engine: 29.10.1
- PostgreSQL: 19.0
- MongoDB: 8.0.18
- Python dependencies: see requirements.txt

## 2. Unit Tests

Command: `python -m unittest discover -s tests -v`

- Tests run: 39
- Passed: 39
- Failed: 0
- Skipped: 0
- PyMongo BSON encoder cross-check: passed
- Result: PASS

## 3. Pilot Matrix

Command: `python -m bench.generator matrix --count 20000`

All nine configurations passed and were marked experiment-ready.

| Document size | Depth | Generation throughput (docs/s) |
|---|---:|---:|
| 1 KiB | 1 | 40,116 |
| 1 KiB | 3 | 28,895 |
| 1 KiB | 5 | 22,553 |
| 4 KiB | 1 | 34,180 |
| 4 KiB | 3 | 25,209 |
| 4 KiB | 5 | 18,998 |
| 16 KiB | 1 | 22,450 |
| 16 KiB | 3 | 17,858 |
| 16 KiB | 5 | 15,385 |

- All JSON sizes matched their exact targets.
- Peak RSS: approximately 32.6 MB.
- Selectivity and field-distribution checks passed.
- CSV: `results/datasets/generator_matrix_n20000_20261204-174930.csv`

These are generator measurements, not database benchmark results.

## 4. Largest Streaming Validation

Command: `python -m bench.generator validate --size-kb 16 --depth 5 --count 200000`

- Dataset: `s16kb_d5_n200000_seed42`
- Documents: 200,000
- JSON document size: exactly 16,384 bytes
- Mean BSON document size: 16,439 bytes
- Generation throughput: approximately 14,706 docs/s
- Peak RSS: 32.9 MB (33,664 kbytes)
- Elapsed time: 28.50 seconds
- Swap used: 0
- Exit status: 0
- Result: PASS (experiment-ready)

SHA-256 prefix: `e6abd3a3cd87`

Manifest: `results/datasets/s16kb_d5_n200000_seed42/manifest_20261204-175033.json`

## 5. Interpretation and Limitations

- Generator v0.2.0 passed all 39 local unit tests.
- All nine 20,000-document pilot configurations passed.
- The largest 200,000-document streaming validation passed.
- Generation throughput is not database insertion throughput.
- JSON and BSON sizes are logical serialization measurements, not physical database storage measurements.
- Peak RSS refers to generator process memory, not database memory usage.
- No PostgreSQL or MongoDB performance benchmark has been executed yet.
- No database throughput, query latency, index size, or storage comparison is claimed.

## 6. M1 Conclusion

M1 is complete on the local DBResearch development environment.

The generator and its validation checks are ready to support M2: database loading, cross-database equivalence checks, and benchmark-runner implementation. Database performance results must only be reported after the experiments have actually been run.
