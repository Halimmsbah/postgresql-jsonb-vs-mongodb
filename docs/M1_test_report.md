# M1 Test Report – Reference Environment

These are generator validation results, not benchmark results. They were produced in Claude's cloud
workspace (Linux, 2 vCPU, Python 3.13.18, pymongo not installed). Throughput numbers are therefore
indicative only; re-run locally and record your own numbers before using them anywhere.

## Unit tests

`python3 -m unittest discover -s tests -v` → **22 tests, 21 passed, 1 skipped, 0 failed** (5.1 s).
Skipped: `test_matches_pymongo_if_installed` (pymongo absent here; it will run on your machine).

| Area | Tests |
|---|---|
| Reproducibility | same seed → same docs; random access = stream; same/different seed hashes; golden SHA-256; query params deterministic |
| Size | every doc within ±2 % for all 9 combinations; ID not in body; ASCII only |
| Depth | exact depth for all 9 combinations; depth definition (arrays) |
| Field paths | path strings; deep fields only at deepest level; field types |
| Selectivity | exact balance at 20,000; small dataset (1,000); non-multiple count (±1); values scattered; Q1–Q3 empirical selectivity within 10 % of target, no empty results |
| BSON | hand-computed sizes; cross-check with `bson.encode` (local only) |
| Independence / memory | no psycopg/pymongo/bson/pandas/numpy/docker imported; streaming 3,000 × 16 KB stays < 5 MB heap |

Golden hash (4 KB, depth 3, 200 docs, seed 42):
`f5f9f3908babfbe5716547da6dd16b740021a269ca65fe5b3d86e25c9828756c`

## Matrix validation (20,000 documents per combination)

All 9 combinations: **PASS** (size, depth, paths, category/region/pair balance).

| Size | Depth | JSON B (min=max) | BSON mean B | zlib proxy | Gen docs/s | Gen MiB/s |
|---|---|---|---|---|---|---|
| 1 KB | 1 | 1024 | 1037.7 | 0.530 | 38,505 | 37.6 |
| 1 KB | 3 | 1024 | 1061.0 | 0.526 | 28,608 | 27.9 |
| 1 KB | 5 | 1024 | 1084.2 | 0.502 | 25,455 | 24.9 |
| 4 KB | 1 | 4096 | 4109.7 | 0.423 | 30,596 | 119.5 |
| 4 KB | 3 | 4096 | 4133.0 | 0.427 | 24,941 | 97.4 |
| 4 KB | 5 | 4096 | 4156.2 | 0.425 | 20,978 | 81.9 |
| 16 KB | 1 | 16384 | 16397.7 | 0.367 | 18,958 | 296.2 |
| 16 KB | 3 | 16384 | 16421.0 | 0.368 | 15,889 | 248.3 |
| 16 KB | 5 | 16384 | 16444.2 | 0.368 | 11,188 | 174.8 |

## Full-scale streaming test (16 KB, depth 5, 200,000 documents)

| Metric | Value |
|---|---|
| Checks | all PASS |
| Logical dataset | 3,276,800,000 B JSON (3.05 GiB); 3,288,833,699 B BSON |
| Peak RSS (whole process) | **34.5 MB** (18.9 MB at start) |
| Validation pass | 25.1 s (7,967 docs/s) |
| Generation only | 8,505 docs/s (132.9 MiB/s) |
| Category / region / pair balance | exactly 200 / 10,000 / 10 per value (0 % deviation) |
| Q1 / Q2 / Q3 mean selectivity | 0.1000 % / 0.0050 % / 0.1000 % (Q3 range 0.0995–0.1005 %) |
| Dataset SHA-256 | `d4b0354ef8c7…` (full value in manifest) |

Observation for C1: at 16 KB the logical dataset (3.05 GiB) already exceeds a 3 GB container before
indexes and storage overhead, which confirms that the cache-ratio limitation must be reported.
