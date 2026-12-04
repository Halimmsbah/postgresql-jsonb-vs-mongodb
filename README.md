# PostgreSQL JSONB vs MongoDB

An experimental evaluation of the impact of document size, nesting depth, indexing strategy, and workload mix on PostgreSQL JSONB and MongoDB.

## Research Questions

- RQ1: How do document size and nesting depth affect insert, read, and update performance?
- RQ2: How do indexing strategies affect query performance and storage cost?
- RQ3: How do different read/update workload mixes affect performance?

## Project Status

| Milestone | Status |
|---|---|
| M1 - Document generator and validation | Complete |
| M2 - Database loading and benchmark runner | Not started |
| M3 - Indexing experiments | Not started |
| M4 - Workload experiments and analysis | Not started |

**No database benchmark results have been collected yet.** Generator validation is not a database performance benchmark.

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

Run the 20,000-document pilot:

    python -m bench.generator matrix --count 20000

Run the largest streaming validation:

    python -m bench.generator validate --size-kb 16 --depth 5 --count 200000

See `docs/M1_generator.md` and `docs/M1_test_report.md` for details.

## Reproducibility

The generator uses deterministic document construction and records validation manifests, selectivity, sizes, and hashes.

Generated datasets and local credentials must not be committed to the repository.
