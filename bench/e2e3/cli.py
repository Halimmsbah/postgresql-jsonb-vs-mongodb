"""python -m bench.e2e3 <command>

  plan e2|e3 --reps N [--counts FILE]          print the run list size (no I/O beyond reading FILE)
  wal-timing on|off [--attest-docker-desktop-closed]
                                               ALTER SYSTEM SET/RESET track_wal_io_timing + reload (D-20)
  smoke [--attest-docker-desktop-closed]       timed smoke runs: worst cases of D-23 (results/<exp>/smoke/)
  stage e2|e3 --reps N --estimate-s S [--counts FILE] [--baseline-rounds R] [--attest-docker-desktop-closed]
                                               full unattended stage with the stop conditions of D-24

Every database action goes through bench.e1.environment (identity checks, start/stop only) and
only e2_*/e3_* targets; see docs/e2e3/DECISIONS.md.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from . import design

ROOT = Path(__file__).resolve().parents[2]
SMOKE_E2 = [dict(size_kb=1, depth=5, count=200_000, pair="none", engine="postgres", strategy="P0"),
            dict(size_kb=16, depth=5, pair="none", engine="postgres", strategy="P0"),
            dict(size_kb=16, depth=5, pair="c", engine="postgres", strategy="PC"),
            dict(size_kb=16, depth=5, pair="none", engine="mongo", strategy="M0"),
            dict(size_kb=1, depth=1, pair="b", engine="mongo", strategy="MB")]
SMOKE_E3 = [dict(size_kb=16, depth=5, batch=100, index="a", method="pg_insert", engine="postgres"),
            dict(size_kb=1, depth=1, batch=1000, index="none", method="pg_copy", engine="postgres"),
            dict(size_kb=1, depth=1, batch=1000, index="none", method="mongo_insert_many", engine="mongo"),
            dict(size_kb=16, depth=5, batch=100, index="a", method="mongo_insert_many", engine="mongo")]


def load_counts(path: str | None) -> dict:
    if not path:
        return {}
    data = json.loads(Path(path).read_text())
    return {(c["size_kb"], c["depth"], c["batch"], c["index"]): int(c["n_docs"]) for c in data["cells"]}


MIN_FREE_BYTES = 5 * 1024 ** 3
DISK_PATHS = ("/", "/mnt/c")


def disk_free(paths=DISK_PATHS) -> dict:
    """Free bytes inside the WSL disk (/) and on the Windows drive holding its image (/mnt/c)."""
    import shutil
    out = {}
    for p in paths:
        try:
            out[p] = shutil.disk_usage(p).free
        except OSError:
            out[p] = None
    return out


def disk_stop(free: dict) -> str | None:
    low = {p: f for p, f in free.items() if f is not None and f < MIN_FREE_BYTES}
    if low:
        return "free disk space below 5 GB: " + ", ".join(f"{p} {f / 1024 ** 3:.1f} GB" for p, f in low.items())
    return None


def container_log_bytes() -> dict:
    """Size of each container's log as `docker logs` returns it (read-only; json-file has no rotation)."""
    import subprocess
    out = {}
    for c in ("dbresearch-postgres", "dbresearch-mongo"):
        try:
            r = subprocess.run(["docker", "logs", c], capture_output=True, timeout=120)
            out[c] = len(r.stdout) + len(r.stderr)
        except Exception as exc:
            out[c] = f"{type(exc).__name__}"
    return out


def stop_reason(experiment: str, run: dict, rec: dict, invalid: int, total: int, elapsed: float,
                estimate_s: float, free: dict | None = None, calibration: bool = False) -> str | None:
    """Stop conditions D-24 (+ D-30: free disk space)."""
    if rec.get("abort_reason", "").startswith("UncommittedCodeError"):
        return "uncommitted code"
    if free is not None and disk_stop(free):
        return disk_stop(free)
    if experiment == "e2" and rec.get("status") == "invalid_plan" and run["strategy"] not in design.BASELINES:
        return f"index-use assertion failed in an indexed cell ({rec.get('run_id')})"
    if calibration:
        return None if rec.get("status") != "aborted" else f"calibration run aborted ({rec.get('abort_reason')})"
    if invalid > 0.05 * total:
        return f"{invalid} invalid runs > 5 % of {total}"
    if elapsed > 1.5 * estimate_s:
        return f"elapsed {elapsed / 3600:.2f} h > 1.5 x estimate {estimate_s / 3600:.2f} h"
    return None


def run_stage(experiment: str, runs: list[dict], estimate_s: float, *, kind: str = "raw", attest: bool = False,
              baseline_rounds: int | None = None, log_dir: Path | None = None, execute=None,
              free_fn=disk_free, logs_fn=container_log_bytes, calibration: bool = False) -> dict:
    from .runs import execute_e2_run, execute_e3_run
    execute = execute or (execute_e2_run if experiment == "e2" else execute_e3_run)
    log_dir = Path(log_dir or ROOT / "results" / experiment / "stage_logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%dT%H%M%S")
    progress = log_dir / f"{stamp}_{kind}_progress.jsonl"
    t0 = time.time()
    invalid, completed, reason, statuses = 0, 0, None, {}
    logs_start, free_start = logs_fn(), free_fn()
    reason = disk_stop(free_start)
    for run in ([] if reason else runs):
        kw = {"attest": attest, "kind": kind}
        if experiment == "e2" and baseline_rounds:
            kw["baseline_rounds"] = baseline_rounds
        folder, rec = execute(run, **kw)
        completed += 1
        status = rec.get("status")
        statuses[status] = statuses.get(status, 0) + 1
        if status != "accepted":
            invalid += 1
        elapsed = time.time() - t0
        with open(progress, "a") as fh:
            fh.write(json.dumps({"order": run.get("order"), "run": run, "status": status, "folder": str(folder),
                                 "elapsed_s": round(elapsed, 1), "abort_reason": rec.get("abort_reason"),
                                 "failures": rec.get("failures"), "free_bytes": free_fn()}) + "\n")
        print(f"[{experiment}] {completed}/{len(runs)} {status} {Path(folder).name} ({elapsed / 60:.1f} min)",
              flush=True)
        free = free_fn()
        reason = stop_reason(experiment, run, rec, invalid, len(runs), elapsed, estimate_s, free,
                             calibration)
        if reason:
            break
    report = {"experiment": experiment, "kind": kind, "planned": len(runs), "completed": completed,
              "invalid": invalid, "statuses": statuses, "stopped": reason is not None, "stop_reason": reason,
              "elapsed_s": round(time.time() - t0, 1), "estimate_s": estimate_s, "progress_log": str(progress),
              "raw_folder": str(ROOT / "results" / experiment / kind),
              "disk_free_start": free_start, "disk_free_end": free_fn(),
              "container_log_bytes_start": logs_start, "container_log_bytes_end": logs_fn()}
    (log_dir / f"{stamp}_{kind}_report.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps(report, indent=2), flush=True)
    return report


def wal_timing(on: bool, attest: bool) -> dict:
    from bench.db.connections import PostgresSettings, connect_postgres, read_env_file
    from bench.e1.environment import ENV_FILE, Docker, docker_desktop_status, switch_to, verify_identity
    read_env_file(ENV_FILE)
    docker = Docker()
    identity = verify_identity(docker)
    docker_desktop_status(attest)
    switch_to("postgres", docker, identity)
    conn = connect_postgres(PostgresSettings.from_env())
    conn.autocommit = True
    conn.execute("ALTER SYSTEM SET track_wal_io_timing = on" if on else "ALTER SYSTEM RESET track_wal_io_timing")
    conn.execute("SELECT pg_reload_conf()")
    time.sleep(1)
    value = conn.execute("SHOW track_wal_io_timing").fetchone()[0]
    conn.close()
    return {"track_wal_io_timing": value, "container_log": docker.log}


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="python -m bench.e2e3")
    sub = p.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("plan")
    a.add_argument("experiment", choices=["e2", "e3"])
    a.add_argument("--reps", type=int, required=True)
    a.add_argument("--counts")
    a = sub.add_parser("wal-timing")
    a.add_argument("state", choices=["on", "off"])
    a.add_argument("--attest-docker-desktop-closed", action="store_true")
    a = sub.add_parser("smoke")
    a.add_argument("--attest-docker-desktop-closed", action="store_true")
    a.add_argument("--only", choices=["e2", "e3"])
    a.add_argument("--cases", help="comma-separated SMOKE_E2/SMOKE_E3 indices, e.g. e2:0,e2:3")
    a = sub.add_parser("stage")
    a.add_argument("experiment", choices=["e2", "e3"])
    a.add_argument("--reps", type=int, required=True)
    a.add_argument("--estimate-s", type=float, required=True)
    a.add_argument("--counts")
    a.add_argument("--baseline-rounds", type=int)
    a.add_argument("--scale-reps", type=int, help="repetitions of the 200k E2 cells (default: --reps)")
    a.add_argument("--kind", choices=["raw", "smoke"], default="raw")
    a.add_argument("--calibration", action="store_true",
                   help="smoke-kind E3 timing pass: stop only on aborted runs (validity of sub-second windows ignored)")
    a.add_argument("--attest-docker-desktop-closed", action="store_true")
    args = p.parse_args(argv)

    if args.cmd == "plan":
        runs = design.e2_plan(args.reps) if args.experiment == "e2" else design.e3_plan(args.reps, load_counts(args.counts))
        print(json.dumps({"runs": len(runs), "first": runs[:3]}, indent=2))
        return 0
    if args.cmd == "wal-timing":
        print(json.dumps(wal_timing(args.state == "on", args.attest_docker_desktop_closed), indent=2, default=str))
        return 0
    if args.cmd == "smoke":
        from .runs import execute_e2_run, execute_e3_run
        out = []
        pick = set((args.cases or "").split(",")) - {""}
        sel = lambda exp, i: not pick or f"{exp}:{i}" in pick  # noqa: E731
        if args.only in (None, "e2"):
            for r in [r for i, r in enumerate(SMOKE_E2) if sel("e2", i)]:
                t = time.time()
                folder, rec = execute_e2_run({**r, "rep": 1, "order": 0}, "smoke",
                                             attest=args.attest_docker_desktop_closed)
                out.append({"run": r, "status": rec["status"], "seconds": round(time.time() - t, 1),
                            "abort": rec.get("abort_reason"), "folder": str(folder)})
                print(json.dumps(out[-1]), flush=True)
        if args.only in (None, "e3"):
            for r in [r for i, r in enumerate(SMOKE_E3) if sel("e3", i)]:
                t = time.time()
                folder, rec = execute_e3_run({**r, "rep": 1, "order": 0, "n_docs": design.E3_DEFAULT_COUNT}, "smoke",
                                             attest=args.attest_docker_desktop_closed)
                out.append({"run": r, "status": rec["status"], "seconds": round(time.time() - t, 1),
                            "insert_s": rec.get("statistics", {}).get("insert_time_s"),
                            "abort": rec.get("abort_reason"), "folder": str(folder)})
                print(json.dumps(out[-1]), flush=True)
        return 0 if all(o["status"] == "accepted" for o in out) else 1
    if args.cmd == "stage":
        runs = (design.e2_plan(args.reps, scale_reps=args.scale_reps) if args.experiment == "e2"
                else design.e3_plan(args.reps, load_counts(args.counts)))
        report = run_stage(args.experiment, runs, args.estimate_s, attest=args.attest_docker_desktop_closed,
                           baseline_rounds=args.baseline_rounds, kind=args.kind,
                           calibration=args.calibration and args.kind == "smoke")
        return 2 if report["stopped"] else 0
    return 1


if __name__ == "__main__":
    sys.exit(main())
