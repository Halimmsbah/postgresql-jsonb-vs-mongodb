#!/usr/bin/env bash
# M3 E1 local verification for the DBResearch WSL distro.
#
# CLASSIFICATION: NOT READ-ONLY, and NOT a benchmark. It:
#   * stops/starts the two DBResearch Compose services (dbresearch-postgres, dbresearch-mongo);
#   * runs the M2 and E1 opt-in integration tests, which create, load, update and drop test data;
#   * runs one tiny E1 validation pilot per engine (1 KiB, depth 1, 1,000 documents, N=200),
#     which executes the E1 runner and writes test data and result files.
# No timing it prints is a result. Full list of every write: docs/M3_E1_implementation.md,
# section "Verification script: classification and writes".
#
# Database objects it may reset or write (nothing else):
#   PostgreSQL / MongoDB  e1test_s1kb_d1           reset (drop + reload), updated, left in place
#                         m2test_<8 hex>[_r|_u|_s|_x]  created by M2 integration tests, dropped at the end
#                         benchmark_metadata       only the rows/documents keyed by the two names above
#   PostgreSQL only       CHECKPOINT (instance-wide flush); VACUUM (ANALYZE) on e1test_s1kb_d1
#   MongoDB only          fsync (instance-wide flush)
# Read only: benchmark_documents and m2test_d3_plan (count + load metadata, before/after).
# m2test_d3_plan can never be reset (bench.db.base.PROTECTED_NAMES and bench.e1.targets).
#
# Docker: only `docker info`, `docker inspect dbresearch-postgres|dbresearch-mongo`,
# `docker volume inspect dbresearch_postgres_data|dbresearch_mongo_data` and
# `docker compose --env-file .env -f docker/compose.yaml -p dbresearch start|stop postgres|mongo`
# (allowlisted in bench.e1.environment.Docker.compose). `compose start` only starts existing
# containers; it never creates containers or volumes. No down, rm, kill, prune, volume or image
# commands. Docker Desktop is never contacted; tasklist.exe only reads the Windows process list.
#
# Order of gates: unit tests (no database) -> read-only environment check (identity, Docker
# Desktop, memory) -> exit 1 here if it fails, before any container action or database
# connection -> record original container states -> per engine: identity-checked switch, then tests.
# The original running states are restored on every exit after they were recorded
# (normal end, failure, Ctrl-C, SIGTERM/SIGHUP). Not possible after SIGKILL or a WSL shutdown.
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
export BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED=0
if [ "${E1_ATTEST_DOCKER_DESKTOP_CLOSED:-0}" = "1" ]; then
  ATTEST_FLAG=(--attest-docker-desktop-closed)
  export BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED=1
fi
declare -A RESULT

step() { echo; echo "=== $* ==="; }
record() { RESULT["$1"]=$2; echo "--> $1: $2"; }

py_ctl() {  # identity-checked compose start/stop via bench.e1.environment (allowlisted verbs only)
python - "$@" <<'EOF'
import json, os, sys
from bench.db.connections import read_env_file
from bench.e1.environment import Docker, docker_desktop_status, switch_to, verify_identity, wait_ready
read_env_file()
cmd = sys.argv[1]
d = Docker()
ident = verify_identity(d)                      # raises (exit != 0) before any compose action
if cmd == "states":
    print(json.dumps({s: v["running"] for s, v in ident["services"].items()}))
elif cmd == "switch":
    docker_desktop_status(os.environ.get("BENCH_E1_ATTEST_DOCKER_DESKTOP_CLOSED") == "1")
    print(json.dumps(switch_to(sys.argv[2], d, ident), default=str))
elif cmd == "restore":
    want = json.loads(sys.argv[2])
    for svc in ("postgres", "mongo"):              # stop first, then start
        if ident["services"][svc]["running"] and not want[svc]:
            d.compose("stop", svc)
    for svc in ("postgres", "mongo"):
        if want[svc] and not ident["services"][svc]["running"]:
            d.compose("start", svc)
            wait_ready(svc)
    final = {s: v["running"] for s, v in verify_identity(d)["services"].items()}
    print(json.dumps({"wanted": want, "final": final, "actions": d.log}, default=str))
    sys.exit(0 if final == want else 3)
EOF
}

step "repository state"
{
  echo "HEAD:   $(git rev-parse HEAD)"
  echo "branch: $(git rev-parse --abbrev-ref HEAD)"
  echo "status:"; git status --short
  echo "python: $(python --version 2>&1)"
  python -c "import psycopg, pymongo, numpy, psutil; print('psycopg', psycopg.__version__, '| pymongo', pymongo.version, '| numpy', numpy.__version__, '| psutil', psutil.__version__)"
} | tee "$OUT/repo_state.txt"

step "unit tests (no databases, no Docker)"
python -m unittest discover -s tests -v > "$OUT/unit_tests.txt" 2>&1
rc=$?; tail -n 4 "$OUT/unit_tests.txt"; grep -E "skipped '" "$OUT/unit_tests.txt" | sed 's/^/  /'
record unit "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"

step "read-only environment check (identity, Docker Desktop, memory)"
python -m bench.e1 check-env "${ATTEST_FLAG[@]}" > "$OUT/check_env.json" 2> "$OUT/check_env.err"
rc=$?; cat "$OUT/check_env.err"
record check_env "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"
if [ $rc -ne 0 ]; then
  echo "environment not positively identified: stopping before any container action or database connection"
  exit 1
fi

ORIGINAL=$(py_ctl states) || { echo "could not read container states: stopping before any change"; exit 1; }
echo "$ORIGINAL" > "$OUT/original_states.json"
echo "original container states: $ORIGINAL"

RESTORED=0
restore_states() {
  [ "$RESTORED" = 1 ] && return 0
  RESTORED=1
  step "restore original container states $ORIGINAL"
  if py_ctl restore "$ORIGINAL" > "$OUT/restore.json"; then
    cat "$OUT/restore.json"; record restore PASS
  else
    cat "$OUT/restore.json" 2>/dev/null
    record restore FAIL
    echo "!!! could not restore the original container states; wanted: $ORIGINAL"
    echo "!!! nothing was deleted; the containers keep their data volumes"
  fi
}
on_exit() { rc=$?; restore_states; [ "${RESULT[restore]:-}" = PASS ] || rc=1; exit $rc; }
trap on_exit EXIT
trap 'echo "interrupted"; exit 130' INT TERM HUP

for ENGINE in postgres mongo; do
  step "switch to $ENGINE (identity-checked compose stop/start only)"
  if ! py_ctl switch "$ENGINE" > "$OUT/switch_$ENGINE.json"; then
    cat "$OUT/switch_$ENGINE.json"; record "switch_$ENGINE" FAIL
    echo "switch failed: no database test for $ENGINE"; continue
  fi
  cat "$OUT/switch_$ENGINE.json"; record "switch_$ENGINE" PASS

  step "M2 integration tests ($ENGINE): m2test_<random> objects, dropped at the end"
  BENCH_DB_TESTS=$ENGINE python -m unittest tests.test_db_integration -v > "$OUT/m2_integration_$ENGINE.txt" 2>&1
  rc=$?; tail -n 4 "$OUT/m2_integration_$ENGINE.txt"
  record "m2_integration_$ENGINE" "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"

  step "E1 integration tests ($ENGINE): e1test_s1kb_d1 only; environment gate first"
  BENCH_E1_TESTS=$ENGINE python -m unittest tests.test_e1_integration -v > "$OUT/e1_integration_$ENGINE.txt" 2>&1
  rc=$?; tail -n 4 "$OUT/e1_integration_$ENGINE.txt"
  record "e1_integration_$ENGINE" "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"

  step "E1 validation pilot via CLI ($ENGINE, restore mode, e1test_s1kb_d1; not a performance result)"
  python -m bench.e1 validate-pilot --engine "$ENGINE" --size-kb 1 --depth 1 --count 1000 --workload A \
      --n 200 --warmup-mode restore --no-manage-containers "${ATTEST_FLAG[@]}" > "$OUT/pilot_$ENGINE.txt" 2>&1
  rc=$?; cat "$OUT/pilot_$ENGINE.txt"
  record "pilot_$ENGINE" "$([ $rc -eq 0 ] && echo PASS || echo FAIL)"
done

restore_states

step "summary"
FAIL=0
{
  for k in unit check_env switch_postgres m2_integration_postgres e1_integration_postgres pilot_postgres \
           switch_mongo m2_integration_mongo e1_integration_mongo pilot_mongo restore; do
    printf '%-26s %s\n' "$k" "${RESULT[$k]:-NOT RUN}"
  done
} | tee "$OUT/summary.txt"
grep -qv " PASS$" "$OUT/summary.txt" && FAIL=1
echo "report folder: $OUT"
exit $FAIL
