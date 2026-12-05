#!/usr/bin/env bash
# M3 E1 general verification for the DBResearch WSL distro.
#
# CLASSIFICATION: general verification only. It never starts, stops or switches a container,
# never connects to a database, never runs an integration test, a validation pilot, a
# calibration or a workload (A, B or C), and writes nothing except its own report folder
# results/e1/verification/<stamp>/ (git-ignored). Its steps:
#   1. repository state (git HEAD, branch, status; Python and driver versions);
#   2. unit tests under the fail-closed guard (tests/failclosed.py): no Docker, database, network
#      or repository writes; the integration classes are always skipped by this command;
#   3. read-only environment check `python -m bench.e1 check-env`: `docker info`,
#      `docker inspect` of the two DBResearch containers, `docker volume inspect` of their volumes,
#      tasklist.exe (Windows process list) and the memory check. No compose command.
#   4. read-only Q9 state `python -m bench.e1 show-q9`.
#
# The other procedures are separate, each needs its own explicit approval, and this script never
# runs them (docs/M3_E1_implementation.md, "Verification procedures"):
#   * M2 integration tests      BENCH_DB_TESTS=<engine> python -m unittest tests.test_db_integration -v
#   * E1 integration tests      BENCH_E1_TESTS=<engine> python -m unittest tests.test_e1_integration -v
#   * E1 functional validation  python -m bench.e1 validate-pilot ... --workload <W> --warmup-mode <MODE> --no-manage-containers
#   * measured experiments      python -m bench.e1 run | run-cell (blocked while Q9 is unresolved)
#
# Usage (repo root, .venv active):   bash scripts/e1_local_verify.sh
# If tasklist.exe interop is unavailable and you have confirmed Docker Desktop is closed:
#                                    E1_ATTEST_DOCKER_DESKTOP_CLOSED=1 bash scripts/e1_local_verify.sh
set -uo pipefail

cd "$(git rev-parse --show-toplevel)" || { echo "not inside the repository"; exit 2; }
STAMP=$(date +%Y%m%dT%H%M%S)
OUT="results/e1/verification/$STAMP"
mkdir -p "$OUT"
LOG="$OUT/verify.log"
exec > >(tee -a "$LOG") 2>&1
unset BENCH_DB_TESTS BENCH_E1_TESTS
ATTEST_FLAG=()
if [ "${E1_ATTEST_DOCKER_DESKTOP_CLOSED:-0}" = "1" ]; then
  ATTEST_FLAG=(--attest-docker-desktop-closed)
fi
declare -A RESULT

step() { echo; echo "=== $* ==="; }
record() { RESULT["$1"]=$2; echo "--> $1: $2"; }

step "repository state"
{
  echo "HEAD:   $(git rev-parse HEAD)"
  echo "branch: $(git rev-parse --abbrev-ref HEAD)"
  echo "status:"; git status --short
  echo "python: $(python --version 2>&1)"
  python -c "import psycopg, pymongo, numpy, psutil; print('psycopg', psycopg.__version__, '| pymongo', pymongo.version, '| numpy', numpy.__version__, '| psutil', psutil.__version__)"
} | tee "$OUT/repo_state.txt"

step "unit tests under the fail-closed guard (no Docker, no databases; integration classes skipped)"
python -m unittest discover -s tests -v > "$OUT/unit_tests.txt" 2>&1
rc=$?; tail -n 4 "$OUT/unit_tests.txt"; grep -E "skipped '" "$OUT/unit_tests.txt" | sed 's/^/  /'
record unit "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"

step "read-only environment check (identity, Docker Desktop, container states, memory; read-only)"
python -m bench.e1 check-env "${ATTEST_FLAG[@]}" > "$OUT/check_env.json" 2> "$OUT/check_env.err"
rc=$?; cat "$OUT/check_env.err"
record check_env "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"

step "read-only Q9 state"
python -m bench.e1 show-q9 > "$OUT/q9_state.json" 2>&1
rc=$?; cat "$OUT/q9_state.json"
record q9_state "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"

step "summary"
{
  for k in unit check_env q9_state; do
    printf '%-12s %s\n' "$k" "${RESULT[$k]:-NOT RUN}"
  done
} | tee "$OUT/summary.txt"
echo "no container state was changed; no database, integration test or workload was run"
echo "report folder: $OUT"
grep -qv " PASS$" "$OUT/summary.txt" && exit 1
exit 0
