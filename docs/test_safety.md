# Test safety: the fail-closed unit-test guard

Introduced after the 2026-12-05 incident (`incidents/20261205T2127Z_e1_gate_mutation/`): during a
mutation check, a unit test whose only protection was an application-level gate reached the real
Docker engine and both databases. Unit tests must never depend on application gates for safety.

## What is protected

Every unit-test module imports `tests/failclosed.py` before any application import. That installs
`tests/failclosed_site/failclosed_core.py` in the test process. The guard works at the external
boundaries, independently of every Q9, calibration or environment gate in `bench/`:

| Boundary | Guard |
|---|---|
| Processes | `subprocess.Popen` refuses `docker`, `docker-compose`, `tasklist.exe`, anything under `/mnt/`, database clients, `curl`/`ssh`/`sudo`, `shell=True` and every executable not on the allowlist (`git`, `uname`). Python and `bash` children must carry the guard environment from `failclosed.child_env()`. `os.system`, `os.exec*`, `os.spawn*` and `os.posix_spawn` outside `Popen` are refused. |
| Docker | `bench.e1.environment.Docker` refuses the real `subprocess.run` runner. Injected runners (FakeRun) keep working. |
| Databases | `psycopg.connect`, `psycopg.Connection.connect`, `psycopg.AsyncConnection.connect` and `pymongo.MongoClient` are refused. `mock.patch` of these keeps working. |
| Network | Socket connections to any TCP address are refused, as are connections to Docker, PostgreSQL and MongoDB Unix sockets. |
| Files | Writes, renames, deletions and mode changes inside the repository are refused (except `__pycache__`). `RESULTS_DIR`, `CALIBRATION_FILE`, `Q9_FILE`, `ENV_FILE` and `DEFAULT_ENV_FILE` are redirected into a temporary root. |
| Credentials | Reading the repository `.env` is refused. `POSTGRES_*`, `MONGO_*`, `PG*`, `DOCKER_*` and `BENCH_DB_TESTS`/`BENCH_E1_TESTS` are removed. Database ports are forced to `127.0.0.1:1`. |
| Children | `child_env()` passes no credentials and no Docker access. It sets an unreachable `DOCKER_HOST` and installs the guard in the child via `sitecustomize`; if that fails, the child exits 72. `PATH` starts with fail-fast `docker`/`tasklist.exe`/`psql`/`mongosh` shims (exit 97). Multiprocessing `spawn` children get the same environment. |

A refused action raises `FailClosed`. It is a `BaseException`, so `except Exception` in application
code cannot swallow it. Every refused action is also recorded. If an attempt was not made inside
`failclosed.expect_block()`, the process exits with status 70 and lists it, even if some code caught
the exception. The test process also fingerprints the repository at start and at exit:

- content hashes of every file except `.git`, `.venv` and `__pycache__`;
- `.env` by metadata only, never read;
- git HEAD and status.

Any change forces exit 71. Every run ends with a summary line on stderr:

    failclosed[parent pid …]: blocked attempts N (expected N, acknowledged 1, unexpected 0); repository files checked M: unchanged

`tests/test_failclosed.py` proves each of these properties.

## Integration tests

`tests/test_db_integration.py` and `tests/test_e1_integration.py` do not import the guard. The first
statement of their `setUpClass` skips the class whenever the guard is installed, whatever
`BENCH_DB_TESTS` / `BENCH_E1_TESTS` say. Unit-test discovery therefore never contacts Docker or a
database, and those variables cannot bypass the guard.

They run only through their separate procedure, one engine at a time, and only with explicit
approval for that run:

    BENCH_DB_TESTS=<engine> python -m unittest tests.test_db_integration -v
    BENCH_E1_TESTS=<engine> python -m unittest tests.test_e1_integration -v

Never run them together with unit-test modules in one command. That combination skips them.

## Writing tests

- Import `failclosed` first (`tests/test_failclosed.py` checks this for every unit-test module).
- Start Python or shell children only with `env=failclosed.child_env({...})`.
- Use temporary directories for every output (`results_base`, `--results-dir`, `--out`, calibration
  paths). Writing to the repository fails the test.
- Inject fakes (FakeRun, FakeStore, mocked connections). If a test must show that something is
  refused, wrap it in `failclosed.expect_block()`.

## Mutation checks

`scripts/mutation_check.py` mutates the gates (M1–M10) in an isolated temporary copy. The copy holds
no `.env`, no `docker/`, no `results/` and no `.git`. The check runs the unit suite there and verifies
that the real working tree is unchanged. Without `--run` it only lists the mutations. It must never
be run without explicit approval for that run, and never against a live environment.
