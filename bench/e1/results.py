"""Immutable raw result folders under results/e1/.

results/e1/raw/<run_id>/            measured runs        (status accepted | flagged | rejected | aborted)
results/e1/calibration/<run_id>/    calibration runs     (never experimental results)
results/e1/validation/<run_id>/     small non-performance validation pilots

Each folder: run.json, latencies.csv.gz (every warm-up and measured operation),
resources.csv.gz (1 Hz samples), SHA256SUMS. A folder is written to a temporary name and
renamed when complete; an existing folder is never overwritten; files are made read-only.
"""
from __future__ import annotations

import csv
import gzip
import hashlib
import io
import json
import os
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
RESULTS_DIR = ROOT / "results" / "e1"
KINDS = ("raw", "calibration", "validation")


def run_id(kind: str, size_kb: int, depth: int, workload: str, rep: int, engine: str) -> str:
    return f"{time.strftime('%Y%m%dT%H%M%S')}_{kind}_s{size_kb}kb_d{depth}_{workload}_r{rep}_{engine}"


def latency_rows(phase_results):
    for pr, ops in phase_results:
        for i in range(pr.n_completed):
            op = ops[i]
            yield (pr.phase, i, op.kind, op.update_op or "", op.doc_id,
                   "" if op.value is None else op.value, int(pr.latency_ns[i]),
                   "" if op.kind == "read" else int(pr.matched[i]))


def _gz_csv(header, rows) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return gzip.compress(buf.getvalue().encode(), mtime=0)


def write_run(kind: str, rid: str, record: dict, phase_results, resource_rows, resource_header,
              base: Path | None = None) -> Path:
    if kind not in KINDS:
        raise ValueError(f"unknown result kind {kind!r}")
    base = Path(base or RESULTS_DIR)
    final = base / kind / rid
    if final.exists():
        raise FileExistsError(f"{final} already exists; raw results are never overwritten")
    tmp = base / kind / f".{rid}.partial"
    tmp.mkdir(parents=True, exist_ok=False)
    files = {
        "run.json": (json.dumps(record, indent=2, sort_keys=True, default=str) + "\n").encode(),
        "latencies.csv.gz": _gz_csv(["phase", "op_index", "kind", "update_op", "doc_id", "value",
                                     "latency_ns", "matched"], latency_rows(phase_results)),
        "resources.csv.gz": _gz_csv(resource_header, resource_rows),
    }
    sums = []
    for name, data in files.items():
        (tmp / name).write_bytes(data)
        sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (tmp / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    os.rename(tmp, final)
    for p in final.iterdir():
        p.chmod(0o444)
    return final


def verify_checksums(folder: Path) -> bool:
    folder = Path(folder)
    for line in (folder / "SHA256SUMS").read_text().splitlines():
        digest, name = line.split("  ", 1)
        if hashlib.sha256((folder / name).read_bytes()).hexdigest() != digest:
            return False
    return True


def list_runs(base: Path | None = None) -> list[dict]:
    base = Path(base or RESULTS_DIR)
    out = []
    for kind in KINDS:
        for folder in sorted((base / kind).glob("[!.]*")) if (base / kind).exists() else []:
            try:
                rec = json.loads((folder / "run.json").read_text())
            except Exception:
                rec = {}
            out.append({"kind": kind, "run_id": folder.name, "status": rec.get("status"),
                        "engine": rec.get("engine"), "workload": rec.get("workload"),
                        "checksums_ok": verify_checksums(folder) if (folder / "SHA256SUMS").exists() else False})
    return out
