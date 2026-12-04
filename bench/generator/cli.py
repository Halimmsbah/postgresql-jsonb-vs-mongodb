"""Command-line interface.

    python -m bench.generator show     --size-kb 1 --depth 3 --id 0
    python -m bench.generator validate --size-kb 16 --depth 5 --count 200000
    python -m bench.generator matrix   --count 20000
    python -m bench.generator params   --size-kb 4 --depth 3 --count 20000
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from pathlib import Path

from .builder import field_path, make_doc
from .config import load_config, matrix_from_config
from .params import make_params
from .validate import validate

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "results" / "datasets"


def _cfg(args):
    return load_config(args.config, size_kb=args.size_kb, depth=args.depth,
                       count=args.count, seed=args.seed)


def _write_manifest(manifest: dict, out_dir: Path) -> Path:
    d = out_dir / manifest["dataset"]
    d.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    path = d / f"manifest_{stamp}.json"
    path.write_text(json.dumps(manifest, indent=2))
    return path


def _summary_line(m: dict) -> str:
    s, p = m["sizes_json_bytes"], m["performance"]
    ready = "experiment-ready" if m["experiment_ready"] else "not experiment-ready"
    return (f"{m['dataset']}: {'PASS' if m['all_checks_pass'] else 'FAIL'} ({ready}) | json {s['min']}-{s['max']} B "
            f"(target {s['target']}) | bson mean {m['sizes_bson_bytes']['mean']:.0f} B | "
            f"gen {p['generation_only']['docs_per_s']:.0f} docs/s | peak RSS {p['peak_rss_mb']} MB | "
            f"sha256 {m['dataset_sha256'][:12]}")


def cmd_show(args) -> int:
    cfg = _cfg(args)
    doc = make_doc(args.id, cfg)
    print(json.dumps(doc, indent=2) if not args.compact else json.dumps(doc, separators=(",", ":")))
    print(f"\n# paths: " + ", ".join(f"{f}={field_path(cfg.depth, f)}" for f in
                                     ("category", "region", "score", "status", "counter")), file=sys.stderr)
    return 0


def cmd_validate(args) -> int:
    cfg = _cfg(args)
    out = Path(args.out)
    sample = None
    if args.sample:
        (out / cfg.name).mkdir(parents=True, exist_ok=True)
        sample = out / cfg.name / "sample.jsonl"
    m = validate(cfg, sample_path=sample, sample_n=args.sample or 0, progress=True)
    path = _write_manifest(m, out)
    print(_summary_line(m))
    print(f"manifest: {path}")
    return 0 if m["all_checks_pass"] else 1


def cmd_matrix(args) -> int:
    sizes, depths = matrix_from_config(args.config)
    out = Path(args.out)
    rows, ok = [], True
    for size in sizes:
        for depth in depths:
            cfg = load_config(args.config, size_kb=size, depth=depth, count=args.count, seed=args.seed)
            m = validate(cfg)
            _write_manifest(m, out)
            print(_summary_line(m), flush=True)
            ok &= m["all_checks_pass"]
            sel = m["selectivity"]
            rows.append({
                "dataset": m["dataset"], "size_kb": size, "depth": depth, "count": cfg.count,
                "all_checks_pass": m["all_checks_pass"], "experiment_ready": m["experiment_ready"],
                "json_min": m["sizes_json_bytes"]["min"], "json_max": m["sizes_json_bytes"]["max"],
                "json_mean": round(m["sizes_json_bytes"]["mean"], 1),
                "bson_mean": round(m["sizes_bson_bytes"]["mean"], 1),
                "logical_json_bytes": m["logical_dataset_bytes"]["json"],
                "category_max_rel_dev": sel["category"]["max_rel_deviation"],
                "region_max_rel_dev": sel["region"]["max_rel_deviation"],
                "q1_mean_sel": sel["q1_params"]["mean"], "q2_mean_sel": sel["q2_params"]["mean"],
                "q3_mean_sel": sel["q3_params"]["mean"],
                "per_doc_zlib_ratio": m["compressibility_proxy"]["per_doc_zlib_ratio"],
                "gen_docs_per_s": m["performance"]["generation_only"]["docs_per_s"],
                "gen_mib_per_s": m["performance"]["generation_only"]["mib_per_s"],
                "peak_rss_mb": m["performance"]["peak_rss_mb"],
                "sha256": m["dataset_sha256"],
            })
    out.mkdir(parents=True, exist_ok=True)
    path = out / f"generator_matrix_n{args.count}_{time.strftime('%Y%m%d-%H%M%S')}.csv"
    with open(path, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(f"summary: {path}")
    return 0 if ok else 1


def cmd_params(args) -> int:
    cfg = _cfg(args)
    p = make_params(cfg)
    print(json.dumps({"target_q1": p.target_q1, "target_q2": p.target_q2, "target_q3": p.target_q3,
                      "q1": p.q1[:5], "q2": p.q2[:5], "q3": p.q3[:5], "note": "first 5 of each shown"},
                     indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="python -m bench.generator")
    ap.add_argument("--config", default=None, help="TOML config (default: config/generator.toml)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p, with_id=False):
        p.add_argument("--size-kb", type=int, default=None)
        p.add_argument("--depth", type=int, default=None)
        p.add_argument("--count", type=int, default=None)
        p.add_argument("--seed", type=int, default=None)
        p.add_argument("--out", default=str(OUT_DIR))
        if with_id:
            p.add_argument("--id", type=int, default=0)

    p = sub.add_parser("show", help="print one document")
    common(p, with_id=True)
    p.add_argument("--compact", action="store_true")
    p.set_defaults(func=cmd_show)

    p = sub.add_parser("validate", help="stream one dataset and write a manifest")
    common(p)
    p.add_argument("--sample", type=int, default=0, help="write the first N docs to sample.jsonl")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("matrix", help="validate every size x depth combination")
    p.add_argument("--count", type=int, default=20_000)
    p.add_argument("--seed", type=int, default=None)
    p.add_argument("--out", default=str(OUT_DIR))
    p.set_defaults(func=cmd_matrix)

    p = sub.add_parser("params", help="show query parameters")
    common(p)
    p.set_defaults(func=cmd_params)

    args = ap.parse_args(argv)
    return args.func(args)
