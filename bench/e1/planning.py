"""Calibration formula, calibration file, repetition order and the randomized cell plan.

Calibration (approved Q3): for each workload separately, on the reference configuration
(4 KiB, depth 3, 20,000 documents) both engines run a provisional calibration. With the
slower engine's observed throughput r (operations / measured-loop wall second):

    N_w = round_up_20( ceil(60 s * r * 1.10) )
    W   = round_up_20( max(1000, ceil(N_w / 10)) )

The same N_w and W are then used for both engines and all configurations of that
workload. Calibration numbers are not experimental results. Measured runs refuse to
start until config/e1_calibration.json is explicitly approved.

Warm-up mode (Q9; resolved as reload on 2026-12-06): every calibration entry records the --warmup-mode it was run
with. Approval requires an approved Q9 resolution (bench.e1.q9) and every workload calibrated
in the resolved mode; the approval records that mode. approved_counts() refuses a run whose
mode differs. Calibration approval alone therefore never authorizes a measured run.

Engine order (approved Q4): three repetitions, counterbalanced alternating order
rep 1 PostgreSQL -> MongoDB, rep 2 MongoDB -> PostgreSQL, rep 3 PostgreSQL -> MongoDB.
(This is a three-repetition alternating order, not a four-run ABBA design.)
"""
from __future__ import annotations

import hashlib
import json
import math
import random
import time
from pathlib import Path

from .q9 import check_mode, resolution_state
from .schedule import BLOCK, WORKLOADS, round_up, warmup_count

ROOT = Path(__file__).resolve().parents[2]
CALIBRATION_FILE = ROOT / "config" / "e1_calibration.json"
REFERENCE = {"size_kb": 4, "depth": 3, "count": 20_000}
TARGET_SECONDS = 60
MARGIN = 1.10
MIN_DURATION_S = 30
SIZES = (1, 4, 16)
DEPTHS = (1, 3, 5)
REPETITIONS = (1, 2, 3)
ENGINE_ORDER = {1: ("postgres", "mongo"), 2: ("mongo", "postgres"), 3: ("postgres", "mongo")}
ENGINES = ("postgres", "mongo")


def engine_order(rep: int) -> tuple[str, str]:
    if rep not in ENGINE_ORDER:
        raise ValueError(f"repetition must be one of {sorted(ENGINE_ORDER)}")
    return ENGINE_ORDER[rep]


def calibrated_counts(rates: dict[str, float]) -> dict:
    """N_w and W from both engines' provisional throughputs (ops/s)."""
    if set(rates) != set(ENGINES):
        raise ValueError(f"rates for both engines are required: {ENGINES}")
    if any(not (isinstance(r, (int, float)) and r > 0) for r in rates.values()):
        raise ValueError("rates must be positive numbers")
    slower = min(rates, key=lambda e: rates[e])
    n_w = round_up(math.ceil(round(TARGET_SECONDS * rates[slower] * MARGIN, 6)), BLOCK)  # round() strips float noise
    return {"slower_engine": slower, "slower_rate_ops_s": rates[slower], "N_w": n_w, "W": warmup_count(n_w),
            "formula": f"N_w = round_up_{BLOCK}(ceil({TARGET_SECONDS} * slower_rate * {MARGIN})); "
                       f"W = round_up_{BLOCK}(max(1000, ceil(N_w / 10)))"}


def _file_digest(data: dict) -> str:
    body = {k: v for k, v in data.items() if k not in ("approval", "sha256")}
    return hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest()


def load_calibration(path: Path | None = None) -> dict:
    path = Path(path or CALIBRATION_FILE)
    if not path.exists():
        return {"version": 1, "reference": dict(REFERENCE), "workloads": {}, "approval": None}
    return json.loads(path.read_text())


def save_calibration(data: dict, path: Path | None = None) -> Path:
    path = Path(path or CALIBRATION_FILE)
    data = dict(data)
    data["sha256"] = _file_digest(data)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, sort_keys=True) + "\n")
    return path


def record_calibration(workload: str, provisional: dict, rates: dict[str, float], run_ids: dict[str, str],
                       path: Path | None = None, *, warmup_mode: str) -> dict:
    """Store a workload's calibration result and the warm-up mode it was measured with.
    Any change invalidates a previous approval."""
    if workload not in WORKLOADS:
        raise ValueError(f"unknown workload {workload!r}")
    check_mode(warmup_mode)
    data = load_calibration(path)
    data["workloads"][workload] = {**calibrated_counts(rates), "warmup_mode": warmup_mode, "rates_ops_s": rates,
                                   "provisional": provisional, "calibration_runs": run_ids,
                                   "recorded_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                                   "note": "calibration only - not an experimental result"}
    data["approval"] = None
    save_calibration(data, path)
    return data["workloads"][workload]


def approve_calibration(approved_by: str, path: Path | None = None, q9_path: Path | None = None) -> dict:
    """Approve all three workloads. Requires an approved Q9 resolution and every workload
    calibrated in the resolved warm-up mode."""
    data = load_calibration(path)
    missing = [w for w in WORKLOADS if w not in data["workloads"]]
    if missing:
        raise ValueError(f"cannot approve: workloads without calibration: {missing}")
    if not approved_by.strip():
        raise ValueError("approved_by must name the approver")
    mode = resolution_state(q9_path)["mode"]          # raises Q9Unresolved (PermissionError)
    wrong = {w: data["workloads"][w].get("warmup_mode") for w in WORKLOADS
             if data["workloads"][w].get("warmup_mode") != mode}
    if wrong:
        raise PermissionError(f"cannot approve: Q9 is resolved as {mode!r}, but these workloads were calibrated "
                              f"with another or no warm-up mode: {wrong}; recalibrate them with --warmup-mode {mode}")
    data["approval"] = {"approved_by": approved_by.strip(), "approved_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
                        "warmup_mode": mode, "content_sha256": _file_digest(data)}
    save_calibration(data, path)
    return data


def approved_counts(workload: str, warmup_mode: str, path: Path | None = None, q9_path: Path | None = None) -> dict:
    """N_w and W for a measured run. Refuses unless Q9 is resolved as ``warmup_mode`` (bench.e1.q9)
    and the calibration is approved, unmodified, and was approved and measured in that mode."""
    check_mode(warmup_mode)
    q9 = resolution_state(q9_path)                    # raises Q9Unresolved (PermissionError)
    if q9["mode"] != warmup_mode:
        raise PermissionError(f"Q9 is resolved as {q9['mode']!r}; a measured run with --warmup-mode "
                              f"{warmup_mode} is not allowed")
    data = load_calibration(path)
    appr = data.get("approval")
    if not appr:
        raise PermissionError("calibration is not approved; run 'python -m bench.e1 approve-calibration'")
    if appr.get("content_sha256") != _file_digest(data):
        raise PermissionError("calibration file changed after approval; re-approve it")
    if workload not in data["workloads"]:
        raise ValueError(f"no calibration for workload {workload!r}")
    w = data["workloads"][workload]
    if appr.get("warmup_mode") != warmup_mode or w.get("warmup_mode") != warmup_mode:
        raise PermissionError(f"calibration was not approved for --warmup-mode {warmup_mode} "
                              f"(approval: {appr.get('warmup_mode')!r}, workload {workload}: {w.get('warmup_mode')!r})")
    return {"N_w": w["N_w"], "W": w["W"], "warmup_mode": warmup_mode, "calibration_sha256": appr["content_sha256"],
            "approved_by": appr["approved_by"], "approved_at": appr["approved_at"],
            "q9_resolution": {k: q9[k] for k in ("mode", "approved_by", "approved_at", "decision_record", "sha256")}}


def cell_plan(seed: int, sizes=SIZES, depths=DEPTHS, workloads=tuple(WORKLOADS)) -> dict:
    """Randomized (recorded-seed) order of configuration x workload cells; each cell runs
    repetitions 1..3 in order, each repetition both engines in ENGINE_ORDER."""
    cells = [{"size_kb": s, "depth": d, "workload": w} for s in sizes for d in depths for w in workloads]
    seed_int = int.from_bytes(hashlib.blake2b(f"e1-plan\x1f{seed}".encode(), digest_size=8).digest(), "big")
    rng = random.Random(seed_int)
    for j in range(len(cells) - 1, 0, -1):
        k = min(int(rng.random() * (j + 1)), j)
        cells[j], cells[k] = cells[k], cells[j]
    runs = []
    for pos, cell in enumerate(cells):
        for rep in REPETITIONS:
            for slot, engine in enumerate(engine_order(rep)):
                runs.append({"order": len(runs) + 1, "cell_position": pos + 1, **cell, "rep": rep,
                             "engine": engine, "engine_slot": slot + 1})
    return {"seed": seed, "cells": cells, "runs": runs,
            "engine_order": {str(k): list(v) for k, v in ENGINE_ORDER.items()},
            "description": "cells in seeded random order; within a cell rep 1 PG->Mongo, rep 2 Mongo->PG, "
                           "rep 3 PG->Mongo (three-repetition counterbalanced alternating order)"}
