"""E1 command-line interface:  python -m bench.e1 <command>

  check-env            read-only: Docker identity, Docker Desktop status, container states, memory
  plan                 write the randomized cell order (seeded) to results/e1/plans/ (no database)
  validate-pilot       small NON-performance validation run(s) -> results/e1/validation/
  calibrate            provisional runs on 4 KiB / depth 3 for one workload, both engines -> config/e1_calibration.json
  show-calibration     print the calibration file and its approval state
  approve-calibration  record explicit approval (requires an approved Q9 resolution; same warm-up mode)
  show-q9              read-only: Q9 resolution state; measured runs are blocked while Q9 is unresolved
  approve-q9-resolution  record an approved, documented Q9 resolution (never overwrites)
  run                  one measured run (engine, configuration, workload, repetition) -> results/e1/raw/
  run-cell             both engines for one repetition in the approved order -> results/e1/raw/
  status               list result folders, their status and checksum state
  archive              D6: copy complete result folders, with checksum verification, to another filesystem

Measured runs (run, run-cell) are blocked unless Q9 is resolved (resolved 2026-12-06: reload,
docs/decisions/M3_E1_Q9_resolution.md). They need an approved Q9 resolution, --warmup-mode
equal to the resolved mode, and a calibration approved in that mode;
N_w and W come only from that file and cannot be given on the command line. Calibration approval
alone never authorizes a measured run. --warmup-mode is required on every database command and
has no default. Container management (compose stop/start of the two DBResearch
services) is on for run/calibrate/validate-pilot; --no-manage-containers only verifies.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from bench.db.connections import ConfigError
from bench.generator import load_config

from .environment import Docker, EnvironmentAbort, confirm_exclusive, docker_desktop_status, memory_precheck, verify_identity
from .planning import (
    ENGINES, REFERENCE, approve_calibration, approved_counts, calibrated_counts, cell_plan, engine_order,
    load_calibration, record_calibration,
)
from . import q9
from .archive import archive
from .results import KINDS, RESULTS_DIR, list_runs
from .schedule import WORKLOADS, check_count, warmup_count


def _summary(folder, rec) -> str:
    st = rec.get("statistics") or {}
    thr = st.get("throughput_ops_s")
    tail = f", {st.get('operations')} ops in {st.get('wall_time_s', 0):.1f} s" if st else ""
    reason = rec.get("abort_reason") or "; ".join(rec.get("failures", []) + rec.get("warnings", []))
    rate = "" if thr is None else f" ({thr:.1f} ops/s - not a reportable result outside approved measured runs)"
    return f"{rec['engine']:8s} {rec['status']:9s}{tail}{rate}{'  ' + reason if reason else ''}\n  -> {folder}"


def _common(p, dataset=True):
    if dataset:
        p.add_argument("--size-kb", type=int, required=True, choices=[1, 4, 16])
        p.add_argument("--depth", type=int, required=True, choices=[1, 3, 5])
        p.add_argument("--count", type=int, required=True)
    p.add_argument("--seed", type=int, default=None, help="dataset/schedule seed (default: config/generator.toml)")
    p.add_argument("--warmup-mode", choices=list(q9.WARMUP_MODES), required=True,
                   help="warm-up state handling, required, no default: restore | reload. "
                        "Measured runs accept only the approved Q9 resolution (show-q9; "
                        "docs/decisions/M3_E1_Q9_resolution.md)")
    p.add_argument("--no-manage-containers", action="store_true",
                   help="do not start/stop containers; only verify that exactly the selected engine runs")
    p.add_argument("--attest-docker-desktop-closed", action="store_true",
                   help="operator attestation, used only if tasklist.exe is unavailable (recorded as 'attested')")


def _kw(a):
    return {"warmup_mode": a.warmup_mode, "manage_containers": not a.no_manage_containers,
            "attest_docker_desktop_closed": a.attest_docker_desktop_closed, "env_file": a.env_file,
            "results_base": Path(a.results_dir)}


def cmd_check_env(a) -> int:
    d = Docker()
    ident = verify_identity(d)
    out = {"identity": ident, "docker_desktop": docker_desktop_status(a.attest_docker_desktop_closed),
           "memory": memory_precheck(), "note": "read-only check; no container was started or stopped"}
    if a.engine:
        out["exclusive"] = confirm_exclusive(a.engine, d)
    print(json.dumps(out, indent=2, default=str))
    return 0


def cmd_plan(a) -> int:
    plan = cell_plan(a.plan_seed)
    out = Path(a.results_dir) / "plans" / f"plan_seed{a.plan_seed}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists():
        raise FileExistsError(f"{out} exists; plans are never overwritten")
    out.write_text(json.dumps(plan, indent=2) + "\n")
    print(f"{len(plan['cells'])} cells, {len(plan['runs'])} runs -> {out}")
    return 0


def cmd_validate_pilot(a) -> int:
    from .orchestrate import execute_run
    check_count(a.n)
    w = warmup_count(a.n)
    cfg = load_config(size_kb=a.size_kb, depth=a.depth, count=a.count, seed=a.seed)
    engines = [a.engine] if a.engine else list(engine_order(a.rep))
    rc = 0
    for engine in engines:
        folder, rec = execute_run(engine=engine, cfg=cfg, workload=a.workload, rep=a.rep, n_measured=a.n,
                                  n_warmup=w, kind="validation",
                                  extra={"purpose": "non-performance validation pilot"}, **_kw(a))
        print(_summary(folder, rec))
        rc |= rec["status"] in ("rejected", "aborted")
    print("validation pilot only - these timings are not experimental results")
    return int(rc)


def cmd_calibrate(a) -> int:
    from .orchestrate import execute_run
    check_count(a.provisional_n)
    w = warmup_count(a.provisional_n)
    cfg = load_config(**REFERENCE, seed=a.seed)
    rates, ids = {}, {}
    for engine in engine_order(1):
        folder, rec = execute_run(engine=engine, cfg=cfg, workload=a.workload, rep=1, n_measured=a.provisional_n,
                                  n_warmup=w, kind="calibration",
                                  extra={"purpose": "calibration - not an experimental result"}, **_kw(a))
        print(_summary(folder, rec))
        if rec["status"] in ("rejected", "aborted"):
            print("calibration not recorded: a calibration run was rejected/aborted", file=sys.stderr)
            return 1
        rates[engine], ids[engine] = rec["statistics"]["throughput_ops_s"], rec["run_id"]
    entry = record_calibration(a.workload, {"n": a.provisional_n, "w": w, "warmup_mode": a.warmup_mode}, rates, ids,
                               warmup_mode=a.warmup_mode)
    print(json.dumps(entry, indent=2))
    print("calibration recorded (NOT approved). Review, then: python -m bench.e1 approve-calibration --by <name>")
    return 0


def cmd_show_calibration(a) -> int:
    print(json.dumps(load_calibration(), indent=2))
    return 0


def cmd_approve(a) -> int:
    data = approve_calibration(a.by)
    print(json.dumps({w: {k: v[k] for k in ("N_w", "W", "slower_engine")} for w, v in data["workloads"].items()},
                     indent=2))
    print(f"approved by {data['approval']['approved_by']} at {data['approval']['approved_at']}")
    return 0


def _measured_counts(workload, warmup_mode):
    """Q9 gate + approved calibration for this mode (raises PermissionError otherwise)."""
    c = approved_counts(workload, warmup_mode)
    return c["N_w"], c["W"], {"calibration_sha256": c["calibration_sha256"], "approved_by": c["approved_by"],
                              "warmup_mode": c["warmup_mode"], "q9_resolution": c["q9_resolution"]}


def cmd_run(a) -> int:
    from .orchestrate import execute_run
    n, w, info = _measured_counts(a.workload, a.warmup_mode)
    cfg = load_config(size_kb=a.size_kb, depth=a.depth, count=a.count, seed=a.seed)
    folder, rec = execute_run(engine=a.engine, cfg=cfg, workload=a.workload, rep=a.rep, n_measured=n, n_warmup=w,
                              kind="raw", extra={"calibration": info}, **_kw(a))
    print(_summary(folder, rec))
    return int(rec["status"] in ("rejected", "aborted"))


def cmd_run_cell(a) -> int:
    from .orchestrate import run_cell
    n, w, info = _measured_counts(a.workload, a.warmup_mode)
    cfg = load_config(size_kb=a.size_kb, depth=a.depth, count=a.count, seed=a.seed)
    rc = 0
    for folder, rec in run_cell(cfg=cfg, workload=a.workload, rep=a.rep, n_measured=n, n_warmup=w, kind="raw",
                                extra={"calibration": info}, **_kw(a)):
        print(_summary(folder, rec))
        rc |= rec["status"] in ("rejected", "aborted")
    return int(rc)


def cmd_show_q9(a) -> int:
    print(json.dumps(q9.status(), indent=2))
    return 0


def cmd_approve_q9(a) -> int:
    data = q9.record_resolution(a.mode, a.by, a.decision_record)
    print(json.dumps(data, indent=2))
    print(f"Q9 resolution recorded: {data['mode']} (approved by {data['approved_by']}). Calibration must be "
          f"run and approved with --warmup-mode {data['mode']} before any measured run.")
    return 0


def cmd_status(a) -> int:
    for r in list_runs(Path(a.results_dir)):
        print(f"{r['kind']:12s} {str(r['status']):9s} checksums={'ok' if r['checksums_ok'] else 'BAD'}  {r['run_id']}")
    return 0


def cmd_archive(a) -> int:
    out = archive(a.to, kind=a.kind, base=Path(a.results_dir))
    print(f"archive {out['kind']}: {out['source']} -> {out['destination']}")
    for rid in out["archived"]:
        print(f"  archived          {rid}")
    for rid in out["already_archived"]:
        print(f"  already archived  {rid}")
    for f in out["failed"]:
        print(f"  FAILED            {f['run_id']}: {f['reason']}")
    print(f"{len(out['archived'])} archived, {len(out['already_archived'])} already archived, "
          f"{len(out['failed'])} failed; the source was not modified")
    return 1 if out["failed"] else 0


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m bench.e1", description="M3 experiment E1 (workloads C/B/A)")
    ap.add_argument("--env-file", default=None, help="credentials file (default ./.env); never printed")
    ap.add_argument("--results-dir", default=str(RESULTS_DIR))
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("check-env", help="read-only environment and Docker identity check")
    p.add_argument("--engine", choices=list(ENGINES), help="also require that only this engine is running")
    p.add_argument("--attest-docker-desktop-closed", action="store_true")
    p.set_defaults(func=cmd_check_env)

    p = sub.add_parser("plan", help="seeded random order of the 27 cells (no database)")
    p.add_argument("--plan-seed", type=int, required=True)
    p.set_defaults(func=cmd_plan)

    p = sub.add_parser("validate-pilot", help="small non-performance validation run")
    _common(p)
    p.add_argument("--workload", required=True, choices=list(WORKLOADS))
    p.add_argument("--rep", type=int, default=1, choices=[1, 2, 3])
    p.add_argument("--n", type=int, required=True, help="measured operations (multiple of 20)")
    p.add_argument("--engine", choices=list(ENGINES), help="one engine only (default: both, in the rep's order)")
    p.set_defaults(func=cmd_validate_pilot)

    p = sub.add_parser("calibrate", help="provisional runs on the reference configuration (4 KiB, depth 3, 20,000)")
    _common(p, dataset=False)
    p.add_argument("--workload", required=True, choices=list(WORKLOADS))
    p.add_argument("--provisional-n", type=int, required=True)
    p.set_defaults(func=cmd_calibrate)

    p = sub.add_parser("show-calibration")
    p.set_defaults(func=cmd_show_calibration)
    p = sub.add_parser("approve-calibration")
    p.add_argument("--by", required=True, help="name of the approving researcher")
    p.set_defaults(func=cmd_approve)

    for name, func in (("run", cmd_run), ("run-cell", cmd_run_cell)):
        p = sub.add_parser(name, help="measured run(s) with the approved calibration")
        _common(p)
        p.add_argument("--workload", required=True, choices=list(WORKLOADS))
        p.add_argument("--rep", type=int, required=True, choices=[1, 2, 3])
        if name == "run":
            p.add_argument("--engine", required=True, choices=list(ENGINES))
        p.set_defaults(func=func)

    p = sub.add_parser("show-q9", help="read-only: Q9 resolution state and whether measured runs are blocked")
    p.set_defaults(func=cmd_show_q9)
    p = sub.add_parser("approve-q9-resolution",
                       help="record an approved Q9 resolution (required before any measured run); never overwrites")
    p.add_argument("--mode", required=True, choices=list(q9.WARMUP_MODES))
    p.add_argument("--by", required=True, help="name of the approving researcher")
    p.add_argument("--decision-record", required=True,
                   help="repository-relative path under docs/decisions/ containing the line 'Q9 resolution: <mode>'")
    p.set_defaults(func=cmd_approve_q9)

    p = sub.add_parser("status")
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("archive", help="D6: copy complete result folders to a directory on another filesystem")
    p.add_argument("--to", required=True, help="existing absolute directory outside the WSL disk, e.g. /mnt/d/archive")
    p.add_argument("--kind", default="raw", choices=list(KINDS))
    p.set_defaults(func=cmd_archive)
    return ap


def main(argv=None) -> int:
    a = build_parser().parse_args(argv)
    try:
        return a.func(a)
    except (EnvironmentAbort, PermissionError, ValueError, FileExistsError, ConfigError, ConnectionError) as exc:
        print(f"error: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
