# M1 Test Report – Reference Environment (generator v0.2.0)

These are generator validation results, not database benchmark results. They were produced in Claude's
cloud workspace (Linux, 2 vCPU, Python 3.13.18, pymongo not installed). Throughput numbers are
indicative only; the local run on DBResearch is the one to record.

## Unit tests

`python3 -m unittest discover -s tests -v` → **39 tests, 38 passed, 1 skipped, 0 failed** (23.7 s).
Skipped: `test_matches_pymongo_if_installed` (pymongo absent here; runs on the local machine).

| Area | Tests |
|---|---|
| Reproducibility | same seed → same docs; random access = stream; same/different seed hashes; **golden SHA-256 for all 9 combinations**; query params deterministic |
| Size | every doc within ±2 % for all 9 combinations; ID not in body; ASCII only |
| **Update invariance (B1)** | every supported update × all 9 combinations keeps exact JSON and BSON size; 5,000-step random update sequence; counter wrap/skip over a full cycle; counter domain; invalid/unsupported updates rejected; initial status/counter valid |
| Depth | exact depth for all 9 combinations; depth definition (arrays) |
| Field paths | path strings; deep fields only at deepest level; field types |
| Selectivity | exact balance at 20,000; minimum dataset 1,000; non-multiple count (±1); values scattered; **distinct Q1/Q2/Q3 parameters (C1)**; Q1–Q3 checks and `experiment_ready` at 20,000 and 40,000; small datasets mark Q2/Q3/pair checks not applicable |
| **Config constraints (C9)** | count ≥ 1,000; count ≤ score_max; equal-length/distinct/non-empty statuses; region divides category; attainable parameter counts; TOML statuses |
| BSON | hand-computed sizes; cross-check with `bson.encode`, also after an update (local only) |
| Manifest | environment, version, update definitions, applicability fields, JSON-serializable |
| CLI | `show`, `params`, `validate`, `matrix` exit codes and outputs; invalid count fails |
| Independence / memory | no psycopg/pymongo/bson/pandas/numpy/docker imported; streaming 3,000 × 16 KB < 5 MB heap |

Golden hashes (1,000 documents, seed 42):

| Size | Depth 1 | Depth 3 | Depth 5 |
|---|---|---|---|
| 1 KB | `fb5b60bcde8d…` | `579b7912d1a0…` | `502faa82613e…` |
| 4 KB | `37d46c237ac3…` | `a1b282ce1f16…` | `7f88628021238…` |
| 16 KB | `5106774d456e…` | `9c5bb337ed5a…` | `457fc8961663…` |

Full values are in `tests/test_generator.py`.

## Pilot matrix (20,000 documents per combination)

`python3 -m bench.generator matrix --count 20000` → **all 9 combinations PASS and experiment-ready**.

| Size | Depth | JSON B (min = max) | BSON mean B | Q1 / Q2 / Q3 mean selectivity | zlib proxy | Gen docs/s |
|---|---|---|---|---|---|---|
| 1 KB | 1 | 1024 | 1032.7 | 0.1000 % / 0.0050 % / 0.0999 % | 0.533 | 37,161 |
| 1 KB | 3 | 1024 | 1056.0 | same | 0.528 | 19,343 |
| 1 KB | 5 | 1024 | 1079.2 | same | 0.503 | 18,545 |
| 4 KB | 1 | 4096 | 4104.7 | same | 0.425 | 24,515 |
| 4 KB | 3 | 4096 | 4128.0 | same | 0.427 | 19,694 |
| 4 KB | 5 | 4096 | 4151.2 | same | 0.425 | 16,012 |
| 16 KB | 1 | 16384 | 16392.7 | same | 0.367 | 19,626 |
| 16 KB | 3 | 16384 | 16416.0 | same | 0.368 | 12,349 |
| 16 KB | 5 | 16384 | 16439.2 | same | 0.368 | 9,677 |

Category, region and (category, region) pair counts: 0 % deviation in every combination. Every Q1/Q2/Q3
list has 100 distinct parameters and no empty results.

## Full-scale streaming check (16 KB, depth 5, 200,000 documents)

| Metric | Value |
|---|---|
| Checks | all PASS, experiment-ready |
| Category / region / pair counts | exactly 200 / 10,000 / 10 per value |
| Q1 / Q2 / Q3 | 0.1000 % / 0.0050 % / 0.0995–0.1005 % (mean deviation 0.02 %); 100 distinct each; 0 empty |
| Update-field domain failures | 0 |
| Peak RSS (whole process) | 34.5 MB |
| Generation only | 9,955 docs/s (155.5 MiB/s) |
| Dataset SHA-256 | `e6abd3a3cd8745d89d5fdf7ac7fece38c855740461d528592863bacdf20f40fc` |

The v0.1.0 hash (`d4b0354e…`) is superseded because status values and counter values changed.
