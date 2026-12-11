"""Immutable raw result folders: results/<experiment>/<kind>/<run_id>/ (same rules as E1).

kinds: raw (measured), smoke (timed smoke runs, never results). Files: run.json, latencies.csv.gz,
resources.csv.gz, diskstats.csv.gz, SHA256SUMS. Written to a temporary name, renamed when complete,
never overwritten, made read-only.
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
RESULTS_ROOT = ROOT / "results"
KINDS = ("raw", "smoke")


def run_id(experiment: str, kind: str, run: dict) -> str:
    stamp = time.strftime("%Y%m%dT%H%M%S")
    if experiment == "e2":
        n = run.get("count", 20_000)
        scale = "" if n == 20_000 else f"_n{n // 1000}k"
        tail = f"s{run['size_kb']}kb_d{run['depth']}{scale}_{run['strategy']}_r{run['rep']}"
    else:
        tail = f"s{run['size_kb']}kb_d{run['depth']}_b{run['batch']}_{run['index']}_{run['method']}_r{run['rep']}"
    return f"{stamp}_{experiment}_{kind}_{tail}"


def gz_csv(header, rows) -> bytes:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\n")
    w.writerow(header)
    w.writerows(rows)
    return gzip.compress(buf.getvalue().encode(), mtime=0)


def write_run(experiment: str, kind: str, rid: str, record: dict, files: dict[str, bytes],
              base: Path | None = None) -> Path:
    if kind not in KINDS or experiment not in ("e2", "e3"):
        raise ValueError(f"unknown experiment/kind {experiment!r}/{kind!r}")
    base = Path(base or RESULTS_ROOT) / experiment / kind
    final = base / rid
    if final.exists():
        raise FileExistsError(f"{final} already exists; raw results are never overwritten")
    tmp = base / f".{rid}.partial"
    tmp.mkdir(parents=True, exist_ok=False)
    payload = {"run.json": (json.dumps(record, indent=2, sort_keys=True, default=str) + "\n").encode(), **files}
    sums = []
    for name, data in payload.items():
        (tmp / name).write_bytes(data)
        sums.append(f"{hashlib.sha256(data).hexdigest()}  {name}")
    (tmp / "SHA256SUMS").write_text("\n".join(sums) + "\n")
    os.rename(tmp, final)
    for p in final.iterdir():
        p.chmod(0o444)
    return final
