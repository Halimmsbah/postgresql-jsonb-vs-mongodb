# M1 Step 1 Patch – Change Notes (generator 0.1.0 → 0.2.0)

Scope: generator only. Docker Compose, database configuration and benchmark methodology are unchanged.

| Review item | Change | Files |
|---|---|---|
| **B1** update-size invariance | Statuses changed to five 6-character values (`queued`, `active`, `review`, `closed`, `frozen`); config rejects unequal lengths. `counter` now starts as a random six-digit value in [100001, 999999] with last four digits ≠ 0000 (was 0). New `updates.py` defines the only supported updates (`set_status`, `set_counter`, `increment_counter`) and rejects anything else, including updates to query fields. | `config/generator.toml`, `config.py`, `domains.py` (new), `updates.py` (new), `builder.py` |
| **C1** distinct query parameters | Q1, Q2 and Q3 lists are drawn without repetition (100 distinct values each). | `params.py` |
| **C9** selectivity validation and minimum counts | Config enforces count ≥ 1,000, count ≤ score_max, region divides category, attainable parameter counts. Validation adds Q1–Q3 checks (distinct, no empty results, mean within ±10 %), an update-field domain check, `checks_not_applicable` with reasons, and `experiment_ready`. Matrix CSV gains an `experiment_ready` column. | `config.py`, `validate.py`, `cli.py` |
| **C10** tests | 22 → 39 tests: update-size invariance (all combinations, random sequences, domain, rejection), golden hashes for all 9 combinations, config constraints, edge counts, distinct parameters, applicability rules, manifest content, CLI smoke tests. Tests now use count ≥ 1,000 (new minimum). | `tests/test_generator.py` |
| Version | `__version__` 0.2.0; package exports `apply_update`, `SUPPORTED_UPDATES`. | `__init__.py` |
| Docs | Generator design and test report updated; this file added; local validation report marked as v0.1.0. | `docs/` |

## Consequences

* **All dataset hashes changed.** v0.1.0 hashes and the v0.1.0 local validation report are superseded.
* **Minimum dataset size is now 1,000 documents.** Experiment datasets should be multiples of 20,000
  (pilot 20,000; main 200,000) so that every check applies (`experiment_ready = true`).
* **Research scope unchanged.** Sizes, depths, field placement, query targets and the experiment matrix
  are the same. Only the update-field values and parameter sampling changed.

## To verify in M2 (not claimed now)

* JSONB `pg_column_size(doc)` is unchanged by supported updates (numeric digit-group argument).
* MongoDB document size (`$bsonSize`) is unchanged by supported updates.
