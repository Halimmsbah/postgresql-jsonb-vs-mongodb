"""Streaming validation of a generated dataset.

One pass over the stream computes everything; nothing is stored except
small counters. Output is a manifest (dict) suitable for JSON export.

Compression ratios here are zlib PROXIES of text compressibility only. They are
not the compression PostgreSQL (pglz/lz4) or WiredTiger (snappy) will achieve;
those are measured inside the databases in M2.
"""
from __future__ import annotations

import bisect
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import time
import zlib
from collections import Counter
from pathlib import Path

from . import __version__
from .bson_size import document_size
from .builder import DEEP_FIELDS, deep_path, dumps, field_path, get_path, make_doc
from .domains import COUNTER_MAX, COUNTER_MIN
from .config import GeneratorConfig
from .params import make_params
from .updates import SUPPORTED_UPDATES, update_fields_valid

QUERY_SELECTIVITY_TOLERANCE = 0.10  # mean empirical selectivity within +/-10 % of target


def max_depth(obj) -> int:
    """Object-nesting depth: a flat dict is 1; arrays of scalars add nothing."""
    if isinstance(obj, dict):
        return 1 + max((max_depth(v) for v in obj.values()), default=0)
    if isinstance(obj, list):
        return max((max_depth(v) for v in obj), default=0)
    return 0


def deep_fields_only_at_deepest(doc: dict, depth: int) -> bool:
    node = doc
    for key in deep_path(depth):
        if any(f in node for f in DEEP_FIELDS):
            return False
        node = node[key]
    return all(f in node for f in DEEP_FIELDS)


def peak_rss_mb() -> float:
    kb = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss  # KiB on Linux
    return kb / 1024.0


def _git_commit() -> str | None:
    try:
        out = subprocess.run(["git", "rev-parse", "--short", "HEAD"], capture_output=True,
                             text=True, timeout=5, cwd=Path(__file__).resolve().parents[2])
        return out.stdout.strip() or None
    except Exception:
        return None


def _balance(counts: list[int], expected: float) -> dict:
    lo, hi = min(counts), max(counts)
    worst = max(abs(lo - expected), abs(hi - expected))
    rel = worst / expected if expected else 0.0
    # Integer counts cannot match a fractional expectation exactly: allow +/- 1 document.
    ok = rel <= 0.10 or worst <= 1.0
    return {"expected_per_value": expected, "min": lo, "max": hi,
            "max_rel_deviation": round(rel, 4), "pass": ok}


def generation_throughput(cfg: GeneratorConfig, n: int = 5000) -> dict:
    """Generation + serialization only (what a loader will pay), no validation."""
    n = min(n, cfg.count)
    make_doc(0, cfg)  # build vocabulary/corpus caches before timing
    t0 = time.perf_counter()
    total = 0
    for i in range(n):
        total += len(dumps(make_doc(i, cfg)))
    dt = time.perf_counter() - t0
    return {"docs": n, "seconds": round(dt, 3), "docs_per_s": round(n / dt, 1),
            "mib_per_s": round(total / dt / 2**20, 2)}


def validate(cfg: GeneratorConfig, sample_path: str | Path | None = None,
             sample_n: int = 1000, progress: bool = False) -> dict:
    rss_start = peak_rss_mb()
    params = make_params(cfg)
    q3_los = sorted(lo for lo, _ in params.q3)
    q3_width = params.q3[0][1] - params.q3[0][0] if params.q3 else 0
    q3_hits = Counter()

    tol = cfg.size_tolerance * cfg.target_bytes
    cat_counts = [0] * cfg.category_cardinality
    reg_counts = [0] * cfg.region_cardinality
    pair_counts: Counter = Counter()

    sizes_min = sizes_max = None
    sizes_sum = 0
    bson_min = bson_max = None
    bson_sum = 0
    size_fail = depth_fail = path_fail = update_fail = 0
    sha = hashlib.sha256()

    zstep = max(1, cfg.count // 2000)
    z_raw = z_doc = 0
    block = bytearray()
    z_block_raw = z_block = 0

    paths = {f: field_path(cfg.depth, f) for f in DEEP_FIELDS}
    sample_fh = open(sample_path, "w") if sample_path else None

    make_doc(0, cfg)  # warm caches
    t0 = time.perf_counter()
    for i in range(cfg.count):
        doc = make_doc(i, cfg)
        js = dumps(doc)
        n = len(js)  # ASCII -> bytes
        sizes_sum += n
        sizes_min = n if sizes_min is None else min(sizes_min, n)
        sizes_max = n if sizes_max is None else max(sizes_max, n)
        if abs(n - cfg.target_bytes) > tol:
            size_fail += 1
        b = document_size(doc)
        bson_sum += b
        bson_min = b if bson_min is None else min(bson_min, b)
        bson_max = b if bson_max is None else max(bson_max, b)

        if max_depth(doc) != cfg.depth:
            depth_fail += 1
        if not deep_fields_only_at_deepest(doc, cfg.depth):
            path_fail += 1
        if not update_fields_valid(doc, cfg):
            update_fail += 1

        cat = int(get_path(doc, paths["category"])[1:])
        reg = int(get_path(doc, paths["region"])[1:])
        score = get_path(doc, paths["score"])
        cat_counts[cat] += 1
        reg_counts[reg] += 1
        pair_counts[(cat, reg)] += 1
        if q3_los:
            j0 = bisect.bisect_right(q3_los, score - q3_width)
            j1 = bisect.bisect_right(q3_los, score)
            for j in range(j0, j1):
                q3_hits[j] += 1

        sha.update(f"{i}\t{js}\n".encode())

        if i % zstep == 0:
            raw = js.encode()
            z_raw += len(raw)
            z_doc += len(zlib.compress(raw, 6))
            block += raw
            if len(block) >= 32 * 1024:
                z_block_raw += len(block)
                z_block += len(zlib.compress(bytes(block), 6))
                block.clear()
        if sample_fh and i < sample_n:
            sample_fh.write(json.dumps({"id": i, "doc": doc}, separators=(",", ":")) + "\n")
        if progress and i and i % 50_000 == 0:
            print(f"  {i:,}/{cfg.count:,} docs", file=sys.stderr, flush=True)
    elapsed = time.perf_counter() - t0
    if sample_fh:
        sample_fh.close()

    count = cfg.count
    # Empirical selectivity of the query parameter lists.
    q1_sel = [cat_counts[int(c[1:])] / count for c in params.q1]
    q2_sel = [pair_counts[(int(c[1:]), int(r[1:]))] / count for c, r in params.q2]
    q3_sel = [q3_hits[j] / count for j in range(len(q3_los))]

    def sel_summary(vals, target, distinct, configured):
        if not vals:
            return None
        mean = sum(vals) / len(vals)
        return {"target": target, "mean": mean, "min": min(vals), "max": max(vals),
                "empty_results": sum(1 for v in vals if v == 0),
                "distinct_params": distinct, "configured_params": configured,
                "mean_rel_deviation": round(abs(mean - target) / target, 4)}

    def sel_pass(summary) -> bool:
        return (summary is not None and summary["empty_results"] == 0
                and summary["distinct_params"] == summary["configured_params"]
                and summary["mean_rel_deviation"] <= QUERY_SELECTIVITY_TOLERANCE)

    c_card, r_card = cfg.category_cardinality, cfg.region_cardinality
    q1 = sel_summary(q1_sel, params.target_q1, len(set(params.q1)), cfg.q1_count)
    q2 = sel_summary(q2_sel, params.target_q2, len(set(params.q2)), cfg.q2_count)
    q3 = sel_summary(q3_sel, params.target_q3, len(set(params.q3)), cfg.q3_count)

    full_pairs = count % (c_card * r_card) == 0
    pair_expected = count / (c_card * r_card)
    pairs_list = [pair_counts[(c, r)] for c in range(c_card) for r in range(r_card)]

    checks = {
        "size_within_tolerance": size_fail == 0,
        "depth_exact": depth_fail == 0,
        "deep_fields_only_at_deepest_level": path_fail == 0,
        "update_fields_in_fixed_width_domain": update_fail == 0,
        "category_balanced": _balance(cat_counts, count / c_card)["pass"],
        "region_balanced": _balance(reg_counts, count / r_card)["pass"],
        "q1_params_selectivity": sel_pass(q1),
    }
    # Applicability rules (C9). Q1 always applies because count >= category_cardinality
    # is enforced in config. Q2 and Q3 targets are only attainable above a minimum count.
    not_applicable = {}
    if full_pairs:
        checks["category_region_pairs_balanced"] = _balance(pairs_list, pair_expected)["pass"]
    else:
        not_applicable["category_region_pairs_balanced"] = (
            f"count is not a multiple of category x region ({c_card * r_card})")
    if count >= c_card * r_card:
        checks["q2_params_selectivity"] = sel_pass(q2)
    else:
        not_applicable["q2_params_selectivity"] = (
            f"count < category x region ({c_card * r_card}); Q2 target selectivity is unattainable")
    if count * params.target_q3 >= 2:
        checks["q3_params_selectivity"] = sel_pass(q3)
    else:
        not_applicable["q3_params_selectivity"] = (
            "count x q3_selectivity < 2; a score range is not guaranteed to be non-empty")
    all_pass = all(checks.values())
    experiment_ready = all_pass and not not_applicable

    return {
        "dataset": cfg.name,
        "generator_version": __version__,
        "config": {k: (list(v) if isinstance(v, tuple) else v) for k, v in cfg.__dict__.items()},
        "definitions": {
            "size": "compact UTF-8 JSON bytes of the body, document ID excluded; 1 KB = 1024 B",
            "depth": "object nesting levels; flat document = 1; arrays of scalars add no depth",
            "field_paths": {f: p for f, p in paths.items()},
            "supported_updates": list(SUPPORTED_UPDATES),
            "update_domains": {"status": list(cfg.statuses),
                               "counter": f"int in [{COUNTER_MIN}, {COUNTER_MAX}], last four digits != 0000"},
            "experiment_ready": ("all checks pass and every check is applicable; requires count to be "
                                 f"a multiple of category x region ({c_card * r_card})"),
        },
        "sizes_json_bytes": {"target": cfg.target_bytes, "tolerance_bytes": tol, "min": sizes_min,
                             "max": sizes_max, "mean": sizes_sum / count, "out_of_tolerance": size_fail},
        "sizes_bson_bytes": {"min": bson_min, "max": bson_max, "mean": bson_sum / count,
                             "note": "BSON body without _id; integer _id adds 9 B (int32) or 13 B (int64)"},
        "logical_dataset_bytes": {"json": sizes_sum, "bson": bson_sum},
        "depth": {"expected": cfg.depth, "failures": depth_fail},
        "field_paths": {"failures": path_fail},
        "update_fields": {"failures": update_fail},
        "selectivity": {
            "category": _balance(cat_counts, count / cfg.category_cardinality),
            "region": _balance(reg_counts, count / cfg.region_cardinality),
            "category_region_pairs": (_balance(pairs_list, pair_expected) if full_pairs else
                                      {"note": "count is not a multiple of C*R; pair balance not exact",
                                       "distinct_pairs_present": len(pair_counts)}),
            "q1_params": q1,
            "q2_params": q2,
            "q3_params": q3,
        },
        "compressibility_proxy": {
            "per_doc_zlib_ratio": round(z_doc / z_raw, 4) if z_raw else None,
            "block32k_zlib_ratio": round(z_block / z_block_raw, 4) if z_block_raw else None,
            "sampled_every": zstep,
            "note": "zlib proxy only; real database compression is measured in M2",
        },
        "dataset_sha256": sha.hexdigest(),
        "performance": {
            "validation_pass_seconds": round(elapsed, 2),
            "validation_pass_docs_per_s": round(count / elapsed, 1),
            "generation_only": generation_throughput(cfg),
            "peak_rss_mb": round(peak_rss_mb(), 1),
            "rss_at_start_mb": round(rss_start, 1),
            "note": "peak_rss_mb is the process high-water mark (includes interpreter and caches)",
        },
        "environment": {"python": sys.version.split()[0], "platform": platform.platform(),
                        "cpu_count": os.cpu_count(), "git_commit": _git_commit()},
        "checks": checks,
        "checks_not_applicable": not_applicable,
        "all_checks_pass": all_pass,
        "experiment_ready": experiment_ready,
    }
