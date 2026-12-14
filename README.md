# PostgreSQL JSONB vs MongoDB

An experimental evaluation of the impact of document size, nesting depth, indexing strategy, and workload mix on PostgreSQL JSONB and MongoDB.

## Research Questions

- RQ1: How do document size and nesting depth affect insert, read, and update performance?
- RQ2: How do indexing strategies affect query performance and storage cost?
- RQ3: How do different read/update workload mixes affect performance?

## Project Status

| Milestone | Status |
|---|---|
| M1 - Document generator and validation | Complete (generator v0.2.0) |
| M2 - Database loading, equivalence and storage inspection | Implemented (`bench/db` v0.1.3). v0.1.3 integration-validated on PostgreSQL 19.0 (10/10) and MongoDB 8.0.18 (9/9) — see `docs/M2_implementation.md` for what is and is not verified |
| M3 - Benchmark runner and experiments (E1 workloads, E2 index/query, E3 bulk insert) | In progress — specification v1.3 and E1 decision record approved; no calibration, no measured runs |
| M4 - Workload experiments and analysis | Not started |

**No database performance results have been collected yet.** M1 generator validation and the M2
equivalence and storage reports are correctness checks, not performance benchmarks.

The milestone names above predate the M3 specification. M3 is defined by `docs/M3_spec_v1.3.md`
and includes the workload experiment E1.

## Environment

- Ubuntu 24.04 on WSL2
- Docker Engine
- PostgreSQL 19.0
- MongoDB 8.0.18
- Python 3.12+

See `results/environment.md` for environment details.

## Setup

Create a virtual environment and install dependencies:

    python3 -m venv .venv
    source .venv/bin/activate
    python -m pip install -r requirements.txt

Create your local environment file:

    cp .env.example .env

Edit `.env` with local credentials.

Validate Docker Compose:

    docker compose --env-file .env -f docker/compose.yaml config --quiet

## M1 - Generator

Run tests:

    python -m unittest discover -s tests -v

Unit tests run under a fail-closed guard that blocks Docker, database, network and repository
writes (see `docs/test_safety.md`); integration tests are always skipped by that command.

Run the 20,000-document pilot:

    python -m bench.generator matrix --count 20000

Run the largest streaming validation:

    python -m bench.generator validate --size-kb 16 --depth 5 --count 200000

See `docs/M1_generator.md` and `docs/M1_test_report.md` for details.

## M2 - Database layer

Loading, logical equivalence against the generator, and storage inspection for both engines
(`python -m bench.db …`). M2 measures no time. See `docs/M2_design.md` and
`docs/M2_implementation.md`. Database integration tests are opt-in (`BENCH_DB_TESTS=postgres|mongo`)
and use only `m2test_*` objects. The table/collection `m2test_d3_plan` is retained as M2 validation
evidence and must not be reset or dropped.

## M3 - Benchmark runner

Specification: `docs/M3_spec_v1.3.md`. E1 decisions: `docs/decisions/M3_E1_decisions_Q1-Q10.md`.
Q9 (warm-up state handling) is resolved as `reload` (`docs/decisions/M3_E1_Q9_resolution.md`);
no calibration or measured run has been approved.

## Reproducibility

The generator uses deterministic document construction and records validation manifests, selectivity, sizes, and hashes.

Generated datasets and local credentials must not be committed to the repository.

## Data

The raw per-run records of experiments E1, E2 and E3 (`results/e1`, `results/e2`, `results/e3`) are not stored in the repository. They are attached to the [v1.0-paper release](https://github.com/Halimmsbah/postgresql-jsonb-vs-mongodb/releases/tag/v1.0-paper) as `archive_e1e2e3_20261212T1415.tar.gz`, together with `SHA256SUMS.txt`.

SHA-256: `3dfaf9898c41f20373de79d6554dbbf667f4bea4c51763359ae08fe03bcdf9ff`

To verify, download both assets into the same folder and run:

```bash
sha256sum -c SHA256SUMS.txt
```

The expected output is `archive_e1e2e3_20261212T1415.tar.gz: OK`.
