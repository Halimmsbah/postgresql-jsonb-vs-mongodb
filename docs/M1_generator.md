# M1 – Deterministic Streaming Document Generator

Version: **0.2.0** (Step 1 patch: B1, C1, C9, C10). No database code, no benchmarks.
Dependencies: Python 3.11+ standard library only (`pymongo` optional, used by one cross-check test).

## Definitions (approved)

| Term | Definition |
|---|---|
| Document size | Compact UTF-8 JSON bytes of the body (`separators=(",", ":")`), **document ID excluded**. 1 KB = 1024 B. Tolerance ±2 %. In practice every document is exact (text is ASCII, padding is cut to the byte). |
| BSON size | Reported separately (`bson_size.py`, encoder-equivalent calculation, cross-checked against `bson.encode`). Not claimed equal to JSON size or to stored size. |
| Stored size | Not measured in M1. PostgreSQL (TOAST) and WiredTiger sizes are measured in M2. |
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
| status | `status` | `l2.l3.status` | `l2.l3.l4.l5.status` | one of `queued`, `active`, `review`, `closed`, `frozen` (all 6 chars) |
| counter | `counter` | `l2.l3.counter` | `l2.l3.l4.l5.counter` | int in [100001, 999999], last four digits ≠ 0000 |

Padding (`text` fields) is split evenly across levels, so depth changes structure, not only paths.

## Supported updates (B1: update-size invariance)

Only `status` and `counter` are ever updated; query fields (`category`, `region`, `score`) never change,
so query selectivity is stable during update workloads. Defined in `bench/generator/updates.py`:

| Operation | Effect | Why the size cannot change |
|---|---|---|
| `set_status(v)` | `status = v`, v from the allowed set | all statuses have the same length (enforced in `config.py`) |
| `set_counter(v)` | `counter = v`, v in the counter domain | fixed six digits (JSON); int32 (BSON) |
| `increment_counter()` | next valid value; wraps 999999 → 100001, skips xx0000 | stays in the same domain |

Tests prove that every supported update, alone or in a 5,000-step random sequence, leaves the
compact JSON size (and the BSON size) exactly unchanged for all 9 size × depth combinations.

PostgreSQL note (to verify in M2, not claimed yet): excluding counter values ending in 0000 is intended
to keep the JSONB numeric representation at a constant size, because `numeric` does not store trailing
zero base-10000 digit groups. M2 must confirm with `pg_column_size` before and after updates.

## Selectivity design

* `category = s mod 1000`, `region = (s div 1000 + s mod 1000) mod 20`, where `s` is a seeded affine
  permutation of the document ID. Documents of one category are evenly spaced in ID order
  (exactly 1,000 IDs apart), not randomly placed; both databases must be loaded in ID order (M2).
* Exact balance: category and region whenever `count` is a multiple of 1,000; every (category, region)
  pair exactly once per 20,000 documents. Otherwise counts differ by at most 1.
* `score` is stratified over [0, 1,000,000): a range of width w holds w·count/1,000,000 documents ± 1.
* Query parameters (`params.py`): Q1 category (target 0.1 %), Q2 category+region (0.005 %), Q3 score
  range (0.1 %). **All parameters in each list are distinct** (C1), drawn deterministically from the seed;
  the same list is used for every database and repetition.

## Constraints and validation rules (C9)

Enforced when a configuration is created (`config.py`, raises `ValueError`):

| Rule | Reason |
|---|---|
| `count ≥ category_cardinality` (1,000) | every category exists; no empty Q1 results |
| `count ≤ score_max` | score stratification needs ≥ 1 score value per document |
| `region_cardinality` divides `category_cardinality` | exact region balance |
| statuses non-empty, distinct, ASCII, equal length | update-size invariance |
| `q1_count ≤` categories, `q2_count ≤` existing pairs, `q3_count ≤` distinct ranges | distinct parameters are possible |

Checked by `validate.py` for every document / parameter list:

| Check | Applies when |
|---|---|
| size, depth, field paths, update-field domains, category and region balance | always |
| Q1 parameters: distinct, no empty results, mean selectivity within ±10 % of target | always |
| (category, region) pairs exactly balanced | `count` is a multiple of 20,000 |
| Q2 parameters (same three conditions) | `count ≥ 20,000` |
| Q3 parameters (same three conditions) | `count × 0.001 ≥ 2` (i.e. `count ≥ 2,000`) |

Checks that do not apply are listed under `checks_not_applicable` with the reason.
`all_checks_pass` covers the applicable checks. **`experiment_ready`** is true only when all checks pass
and none were skipped. **Rule for experiments: use counts that are multiples of 20,000** (e.g. 20,000 for
the pilot, 200,000 for the main runs); such datasets are experiment-ready.

## Determinism

Each document is a pure function of (config, ID): `make_doc(i, cfg)`. Seeds come from BLAKE2b of
`seed:salt:id`; only `random.Random(int).random()` is used, whose sequence Python guarantees across
versions. Golden SHA-256 hashes for all 9 combinations (1,000 documents, seed 42) are checked in the tests.
Hashes from v0.1.0 are no longer valid (status values and counter changed).

## Commands

```bash
python3 -m unittest discover -s tests -v                      # 39 tests
python3 -m bench.generator show     --size-kb 1 --depth 3 --id 0 --count 1000
python3 -m bench.generator params   --size-kb 4 --depth 3 --count 20000
python3 -m bench.generator validate --size-kb 16 --depth 5 --count 200000
python3 -m bench.generator matrix   --count 20000             # all 9 combinations + CSV summary
```

Outputs (small files only): `results/datasets/<dataset>/manifest_<timestamp>.json` and
`results/datasets/generator_matrix_n<count>_<timestamp>.csv` (now with an `experiment_ready` column).
`validate --sample N` also writes the first N documents to `sample.jsonl` (keep N small).

## Notes for later milestones and the paper

1. **Data-to-cache ratio (C1 option a):** each manifest records `logical_dataset_bytes` (JSON and BSON).
   M2 adds stored sizes; the runner divides by the configured cache size for every configuration.
2. **Relational baseline (C10):** depth-1 documents map to columns, except `tags` (array of 3 strings).
   Decide in M2: `text[]` column or three columns. Pending confirmation against the submitted proposal.
3. **Text realism:** padding is cut from one shared 4 MiB Zipf-distributed corpus of pseudo-words.
   Per-document zlib proxy ratio ≈ 0.50–0.53 at 1 KB, ≈ 0.43 at 4 KB, ≈ 0.37 at 16 KB.
4. **Throughput** in the manifests is generation + JSON serialization only (not database performance).
