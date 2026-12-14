# PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy

Benchmark code, paper sources and figures for three controlled experiments that compare PostgreSQL JSONB and MongoDB on identical generated documents.

[![PostgreSQL 19.0](https://img.shields.io/badge/PostgreSQL-19.0-336791)](https://www.postgresql.org/)
[![MongoDB 8.0.18](https://img.shields.io/badge/MongoDB-8.0.18-47A248)](https://www.mongodb.com/)
[![Python 3.12](https://img.shields.io/badge/Python-3.12-3776AB)](https://www.python.org/)
[![data: v1.0-paper release](https://img.shields.io/badge/data-v1.0--paper%20release-555555)](https://github.com/Halimmsbah/postgresql-jsonb-vs-mongodb/releases/tag/v1.0-paper)

All three experiments are complete: E1 (162 runs), E2 (182 runs) and E3 (320 accepted runs). The code state of the paper is tag [`v1.0-paper`](https://github.com/Halimmsbah/postgresql-jsonb-vs-mongodb/releases/tag/v1.0-paper) (commit `8b25b87`).

## Key findings

- **Primary-key reads.** In read-only and read-mostly workloads, PostgreSQL had higher throughput in every configuration and repetition (median ratios 1.24–1.47, narrowing as documents grew).
- **Update-heavy workload.** Five of nine configurations were inconclusive.
- **Secondary indexes.** With compound indexes, PostgreSQL had the lowest two-field query latency in every dataset; a single-field index raised that latency by a larger factor than in MongoDB.
- **Full scans.** Full scans favored PostgreSQL at 1 KiB and MongoDB at 16 KiB.
- **GIN.** The GIN index was 9 to 85 times larger than the compound B-tree index. No tested index visibly changed median update latency.
- **Bulk insertion.** Insertion favored MongoDB at 1 KiB with 1,000-document batches; many larger-size comparisons were inconclusive.

Differences depend on workload, percentile, index coverage and document size; neither system is generally superior.

## Figures

![Testbed and per-run procedure of E1, E2 and E3](docs/paper/figures/fig_method_procedure.png)

*Fig. 1. Testbed and per-run procedure of E1, E2 and E3; shaded steps contain the timed measurement.*

![E2 query latency per dataset and index configuration](docs/paper/figures/fig_e2_query_latency.png)

*Fig. 8. E2 query latency (median P50, log scale) per dataset and index configuration, for Q1 (top) and Q2 (bottom).*

![E3 insertion rate by method, document size and depth](docs/paper/figures/fig_e3_insertion_rate.png)

*Fig. 10. E3 insertion rate (documents/s, log scale) by method, document size and depth, for each batch size and index state.*

## Experiments

| Experiment | What it measures | Factors | Runs |
|---|---|---|---|
| E1: point reads and updates | Throughput and latency of primary-key reads and size-preserving updates | Size 1, 4, 16 KiB × depth 1, 3, 5 × workload C, B, A (read:update 100:0, 95:5, 50:50); 20,000 documents per dataset | 162, all accepted |
| E2: secondary indexes | Latency of equality queries Q1 (`category`) and Q2 (`category` + `region`); index size and build time; 5,000 updates with the index present | Six datasets: {1, 16 KiB} × {d1, d5} with 20,000 documents; 1 KiB × {d1, d5} with 200,000 documents; seven index configurations | 182, all accepted |
| E3: bulk insertion | Insertion rate of PostgreSQL multi-row `INSERT`, PostgreSQL `COPY` and MongoDB `insert_many` (unordered) | Batch 100 or 1,000 documents × nine size–depth combinations × index none or PG-1/MG-1; 36 cells | 324 planned; 320 accepted |

## Testbed

- Lenovo laptop, AMD Ryzen 5 5600H (12 logical CPUs), 16 GiB RAM; Windows 11 with Ubuntu 24.04.5 LTS in WSL2; Docker Engine 29.10.1 inside WSL2, no CPU or memory limits.
- PostgreSQL 19.0 (`postgres:19.0-bookworm`) and MongoDB 8.0.18 (`mongo:8.0.18`); only the engine under test was running during a run.
- Client: Python 3.12.3, one worker in a closed loop; psycopg 3.3.9; PyMongo 4.20.2.
- Durability: PostgreSQL `fsync`, `synchronous_commit` and `full_page_writes` on, each update committed individually; MongoDB write concern `{w: 1, j: true}`.

## Repository layout

```text
bench/
  generator/     deterministic document generator and dataset validation
  db/            loading, logical equivalence checks and storage inspection for both engines
  e1/            E1 runner: environment checks, calibration, schedules, measured runs, statistics
  e2e3/          E2 and E3 runner: run design, plan assertions, stages, result records
config/          generator settings and the E1 calibration and warm-up records used for the runs
docker/          Docker Compose file for the PostgreSQL and MongoDB containers
scripts/         figure scripts, E2/E3 report and verification scripts, paper build scripts
tests/           unit tests (run under a guard that blocks Docker, database and network access)
docs/paper/      paper sources (conference/sections), built paper and figures
results/         raw run records; ignored by git, published as a release asset (see Data)
```

## Reproduce

Run all commands from the repository root with the virtual environment active. Measured runs start and stop the containers themselves and expect Docker Desktop to be closed; each E2 and E3 stage runs for several hours.

1. Create the environment and the local credentials file (set the passwords in `.env`), then run the unit tests:

   ```bash
   python3 -m venv .venv && source .venv/bin/activate && python -m pip install -r requirements.txt
   ```

   ```bash
   cp .env.example .env
   ```

   ```bash
   python -m unittest discover -s tests -v
   ```

2. Create the containers:

   ```bash
   docker compose --env-file .env -f docker/compose.yaml up -d
   ```

3. Validate the generated datasets (seed from `config/generator.toml`):

   ```bash
   python -m bench.generator matrix --count 20000
   ```

4. E1: check the environment, create the seeded cell plan, then run every cell and repetition in plan order. The runs use the calibration recorded in `config/`.

   ```bash
   python -m bench.e1 check-env
   ```

   ```bash
   python -m bench.e1 plan --plan-seed 42
   ```

   ```bash
   python -m bench.e1 run-cell --size-kb 4 --depth 3 --count 20000 --workload C --rep 1 --warmup-mode reload
   ```

5. E2 and E3: turn on WAL I/O timing, run each stage, then turn it off. `--estimate-s` is your runtime estimate in seconds; a stage stops if it runs far beyond it.

   ```bash
   python -m bench.e2e3 wal-timing on
   ```

   ```bash
   python -m bench.e2e3 stage e2 --reps 5 --scale-reps 3 --estimate-s <seconds>
   ```

   ```bash
   python -m bench.e2e3 stage e3 --reps 3 --counts docs/e2e3/e3_counts.json --estimate-s <seconds>
   ```

   ```bash
   python -m bench.e2e3 wal-timing off
   ```

6. Figures, E2/E3 report tables and the paper:

   ```bash
   PYTHONPATH=. python scripts/e1_figures.py && PYTHONPATH=. python scripts/figures/e2e3_figures.py && PYTHONPATH=. python scripts/figures/diagrams.py
   ```

   ```bash
   python scripts/e2e3_report.py . <output-dir>
   ```

   ```bash
   python3 scripts/build_conference.py
   ```

## Data

The raw per-run records of experiments E1, E2 and E3 (`results/e1`, `results/e2`, `results/e3`) are not stored in the repository. They are attached to the [v1.0-paper release](https://github.com/Halimmsbah/postgresql-jsonb-vs-mongodb/releases/tag/v1.0-paper) as `archive_e1e2e3_20261212T1415.tar.gz`, together with `SHA256SUMS.txt`.

SHA-256: `3dfaf9898c41f20373de79d6554dbbf667f4bea4c51763359ae08fe03bcdf9ff`

To verify, download both assets into the same folder and run:

```bash
sha256sum -c SHA256SUMS.txt
```

The expected output is `archive_e1e2e3_20261212T1415.tar.gz: OK`.

## Citation

```bibtex
@misc{msbah2026jsonbmongodb,
  author       = {Abdelhalim Msbah Abdelhalim},
  title        = {{PostgreSQL JSONB} versus {MongoDB}: An Experimental Evaluation of the Impact of Document Size, Nesting Depth and Indexing Strategy},
  year         = {2026},
  howpublished = {\url{https://github.com/Halimmsbah/postgresql-jsonb-vs-mongodb}},
  note         = {Tag v1.0-paper}
}
```
