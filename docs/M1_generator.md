# M1 – Deterministic Streaming Document Generator

Status: implemented and tested (reference environment). No database code, no benchmarks.
Dependencies: Python 3.11+ standard library only (`pymongo` optional, used by one cross-check test).

## Definitions (approved)

| Term | Definition |
|---|---|
| Document size | Compact UTF-8 JSON bytes of the body (`separators=(",", ":")`), **document ID excluded**. 1 KB = 1024 B. Tolerance ±2 %. In practice every document is exact (text is ASCII, padding is cut to the byte). |
| BSON size | Reported separately (`bson_size.py`, exact encoder-equivalent calculation). Not claimed equal to JSON size or to stored size. |
| Stored size | Not measured in M1. PostgreSQL (TOAST, pglz) and WiredTiger (snappy) sizes are measured in M2. |
| Depth | Object nesting levels. Flat document = 1. Arrays of scalars add no depth. Validated for every document. |
| Document ID | Not in the body. PostgreSQL stores it as `id BIGINT PRIMARY KEY`, MongoDB as `_id` (adds 9 B as int32 BSON). |

## Document layout

```
level k < d : name, seq, active, tags[3], text, l{k+1}: { ... }
level d     : name, seq, active, tags[3], category, region, score, status, counter, text
```

Query and update fields exist **only at the deepest level**. Their path length grows with depth.
This is part of the nesting-depth factor and must be stated in the paper.

| Field | Depth 1 | Depth 3 | Depth 5 | Type / domain |
|---|---|---|---|---|
| category | `category` | `l2.l3.category` | `l2.l3.l4.l5.category` | string `c0000`–`c0999` (1,000 values) |
| region | `region` | `l2.l3.region` | `l2.l3.l4.l5.region` | string `r00`–`r19` (20 values) |
| score | `score` | `l2.l3.score` | `l2.l3.l4.l5.score` | int in [0, 1,000,000) |
| status | `status` | `l2.l3.status` | `l2.l3.l4.l5.status` | string, 5 values (update target) |
| counter | `counter` | `l2.l3.counter` | `l2.l3.l4.l5.counter` | int, starts at 0 (update target) |

Padding (`text` fields) is split evenly across levels, so depth changes structure, not only paths.

## Selectivity design

* `category = s mod 1000`, `region = (s div 1000 + s mod 1000) mod 20`, where `s` is a seeded
  affine permutation of the document ID (values are scattered, not in insert order).
* Exact balance: category and region whenever `count` is a multiple of 1,000; every
  (category, region) pair exactly once per 20,000 documents. Otherwise counts differ by at most 1.
* `score` is stratified over [0, 1,000,000) with a second permutation: a range of width w
  holds w·count/1,000,000 documents ± 1.
* Query parameters (`params.py`): Q1 category (target 0.1 %), Q2 category+region (0.005 %),
  Q3 score range (0.1 %). Same list for every database and repetition; empirical selectivity
  is reported in each manifest.

## Determinism

Each document is a pure function of (config, ID): `make_doc(i, cfg)`. Seeds come from BLAKE2b of
`seed:salt:id`; only `random.Random(int).random()` is used, whose sequence Python guarantees across
versions. A golden SHA-256 test (4 KB, depth 3, 200 docs, seed 42) proves identical output on any machine.

## Commands

```bash
python3 -m unittest discover -s tests -v                      # 22 tests
python3 -m bench.generator show     --size-kb 1 --depth 3 --id 0
python3 -m bench.generator params   --size-kb 4 --depth 3 --count 20000
python3 -m bench.generator validate --size-kb 16 --depth 5 --count 200000
python3 -m bench.generator matrix   --count 20000             # all 9 combinations + CSV summary
```

Outputs (small files only): `results/datasets/<dataset>/manifest_<timestamp>.json` and
`results/datasets/generator_matrix_n<count>_<timestamp>.csv`. `validate --sample N` also writes the
first N documents to `sample.jsonl` (keep N small, e.g. 1000).

## Notes for later milestones and the paper

1. **Data-to-cache ratio (C1, option a):** each manifest records `logical_dataset_bytes` (JSON and BSON).
   M2 adds stored sizes; the runner divides by the configured cache size for every configuration.
2. **Relational baseline (C10):** depth-1 documents map to columns, except `tags` (array of 3 strings).
   Decide in M2: `text[]` column or three columns. Pending confirmation that the submitted proposal
   includes this baseline.
3. **Text realism:** padding is cut from one shared 4 MiB Zipf-distributed corpus of pseudo-words.
   Per-document zlib proxy ratio ≈ 0.50–0.53 at 1 KB, ≈ 0.42 at 4 KB and ≈ 0.37 at 16 KB (smaller
   documents compress less, as with natural text). Cross-document repetition is possible but
   unlikely within one page/block; mention as a synthetic-data limitation.
4. **Throughput** in the manifests is generation + JSON serialization only; it bounds how fast M2
   loaders can feed the databases.
