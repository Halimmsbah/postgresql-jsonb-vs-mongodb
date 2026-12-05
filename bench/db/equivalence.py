"""Cross-database equivalence, checked against the generator (single source of truth).

Each database is validated independently against ``iter_docs(cfg)``. If
PostgreSQL == generator and MongoDB == generator, then PostgreSQL == MongoDB,
so the two engines never need to run at the same time (sequential operation on
the 6.7 GiB WSL VM). ``compare_reports`` then compares two saved reports.

Content comparison uses a type-strict canonical form: JSONB reorders object
keys and Python treats 1 == True == 1.0, so neither raw strings nor plain ``==``
are used. Nothing in this module measures time.
"""
from __future__ import annotations

import hashlib
import json
import time

from bench.generator import dumps, field_path, iter_docs
from bench.generator.config import GeneratorConfig
from bench.generator.updates import update_fields_valid
from bench.generator.validate import deep_fields_only_at_deepest, max_depth

from . import __version__ as M2_VERSION  # single source: reports carry the package version
from .loader import dataset_meta
from .queries import build_specs, digest_ids, expected_ids

MAX_LISTED = 20
UPDATE_FIELDS = ("status", "counter")


# ----------------------------------------------------------------- canonical form
def canonical(v):
    """Type-tagged, key-sorted representation (bool, int, float, str, null, list, object)."""
    if isinstance(v, bool):
        return ["b", v]
    if isinstance(v, int):
        return ["i", int(v)]          # bson Int64 is an int subclass -> same tag
    if isinstance(v, float):
        return ["f", repr(v)]
    if isinstance(v, str):
        return ["s", v]
    if v is None:
        return ["n"]
    if isinstance(v, (list, tuple)):
        return ["l", [canonical(x) for x in v]]
    if isinstance(v, dict):
        return ["d", [[k, canonical(v[k])] for k in sorted(v)]]
    raise TypeError(f"unsupported value type {type(v).__name__}")


def canonical_json(v) -> str:
    return json.dumps(canonical(v), separators=(",", ":"), ensure_ascii=True)


def without_update_fields(body: dict, depth: int) -> dict:
    """Deep copy of body with status/counter removed (for datasets that have been updated)."""
    out = json.loads(json.dumps(body))
    node = out
    for key in field_path(depth, "status").split(".")[:-1]:
        node = node[key]
    for f in UPDATE_FIELDS:
        node.pop(f, None)
    return out


class _Checksum:
    def __init__(self) -> None:
        self.h = hashlib.sha256()

    def add(self, doc_id: int, text: str) -> None:
        self.h.update(f"{doc_id}\t{text}\n".encode())

    def hexdigest(self) -> str:
        return self.h.hexdigest()


# ------------------------------------------------------------------ validation
def check_metadata(metadata: dict | None, cfg: GeneratorConfig) -> list[str]:
    problems = []
    if metadata is None:
        return ["no load metadata found"]
    if metadata.get("status") != "complete":
        problems.append(f"load status is {metadata.get('status')!r}, expected 'complete'")
    ds = metadata.get("dataset", {})
    for k, v in dataset_meta(cfg).items():
        if ds.get(k) != v:
            problems.append(f"metadata dataset.{k}={ds.get(k)!r} but requested {v!r}")
    return problems


def compare_content(store, cfg: GeneratorConfig, batch_size: int = 1000, allow_updated: bool = False) -> dict:
    """Stream the stored documents and the generator side by side, in id order."""
    stored = store.iter_documents(batch_size=batch_size)
    expected = iter_docs(cfg)
    full_exp, full_act, stable_exp, stable_act = _Checksum(), _Checksum(), _Checksum(), _Checksum()
    mismatches, domain_fail, shape_fail, size_fail = [], [], [], []
    compared = 0
    missing, extra = [], []
    exp_item = next(expected, None)
    act_item = next(stored, None)
    while exp_item is not None or act_item is not None:
        if act_item is None or (exp_item is not None and exp_item[0] < act_item[0]):
            missing.append(exp_item[0])
            exp_item = next(expected, None)
            continue
        if exp_item is None or act_item[0] < exp_item[0]:
            extra.append(act_item[0])
            act_item = next(stored, None)
            continue
        i, exp = exp_item
        _, act = act_item
        compared += 1
        ce, ca = canonical_json(exp), canonical_json(act)
        full_exp.add(i, ce)
        full_act.add(i, ca)
        se, sa = canonical_json(without_update_fields(exp, cfg.depth)), canonical_json(without_update_fields(act, cfg.depth))
        stable_exp.add(i, se)
        stable_act.add(i, sa)
        if (sa != se) if allow_updated else (ca != ce):
            mismatches.append(i)
        if not update_fields_valid(act, cfg):
            domain_fail.append(i)
        if max_depth(act) != cfg.depth or not deep_fields_only_at_deepest(act, cfg.depth):
            shape_fail.append(i)
        if len(dumps(act).encode("utf-8")) != cfg.target_bytes:
            size_fail.append(i)
        exp_item = next(expected, None)
        act_item = next(stored, None)
    ok = not (mismatches or domain_fail or shape_fail or size_fail or missing or extra)
    return {
        "compared": compared,
        "missing_ids": {"count": len(missing), "first": missing[:MAX_LISTED]},
        "unexpected_ids": {"count": len(extra), "first": extra[:MAX_LISTED]},
        "content_mismatches": {"count": len(mismatches), "first": mismatches[:MAX_LISTED],
                               "mode": "excluding status/counter" if allow_updated else "exact"},
        "update_domain_failures": {"count": len(domain_fail), "first": domain_fail[:MAX_LISTED]},
        "field_path_or_depth_failures": {"count": len(shape_fail), "first": shape_fail[:MAX_LISTED]},
        "logical_json_size_failures": {"count": len(size_fail), "first": size_fail[:MAX_LISTED]},
        "checksums": {
            "full_expected": full_exp.hexdigest(), "full_actual": full_act.hexdigest(),
            "stable_expected": stable_exp.hexdigest(), "stable_actual": stable_act.hexdigest(),
            "definition": "SHA-256 over 'id<TAB>canonical_json(body)' lines in id order; "
                          "'stable' excludes status/counter",
        },
        "passed": ok,
    }


def check_ids(store, cfg: GeneratorConfig) -> dict:
    s = store.id_summary()
    problems = []
    if s["count"] != cfg.count:
        problems.append(f"count {s['count']} != {cfg.count}")
    if s["min"] != 0 or s["max"] != cfg.count - 1:
        problems.append(f"id range [{s['min']}, {s['max']}] != [0, {cfg.count - 1}]")
    if s["distinct"] != s["count"]:
        problems.append("duplicate ids")
    if "int64_ids" in s and s["int64_ids"] != s["count"]:
        problems.append(f"{s['count'] - s['int64_ids']} _id values are not BSON int64")
    return {**s, "problems": problems, "passed": not problems}


def check_indexes(store) -> dict:
    inv = store.index_inventory()
    if store.engine == "postgres":
        ok = len(inv) == 1 and inv[0]["name"] == f"{store.target}_pkey"
    else:
        ok = [i["name"] for i in inv] == ["_id_"]
    return {"inventory": inv, "primary_key_only": ok, "passed": ok}


def check_queries(store, cfg: GeneratorConfig, limit: int | None = None, include_boundaries: bool = True) -> dict:
    specs = build_specs(cfg, include_boundaries=include_boundaries, limit=limit)
    truth = expected_ids(cfg, specs)
    forms = ["path", "containment"] if store.engine == "postgres" else [None]
    per_key, mismatches = {}, []
    totals = {"specs": len(specs), "executed": 0, "matched": 0}
    for spec in specs:
        exp = truth[spec.key]
        entry = {"expected_count": len(exp), "expected_digest": digest_ids(exp), "digest": None,
                 "form_digests": {}}
        for form in forms:
            if spec.kind == "q3" and form == "containment":
                continue
            got = store.query_ids(spec, cfg.depth, form)
            d = digest_ids(got)
            entry["form_digests"][form or "default"] = d
            if entry["digest"] is None:
                entry["digest"] = d  # primary form (path / default): compared across engines
            totals["executed"] += 1
            if got == exp:
                totals["matched"] += 1
            else:
                mismatches.append({"key": spec.key, "form": form or "default", "expected": len(exp),
                                   "got": len(got), "missing": sorted(set(exp) - set(got))[:MAX_LISTED],
                                   "unexpected": sorted(set(got) - set(exp))[:MAX_LISTED]})
        per_key[spec.key] = entry
    suite = hashlib.sha256("".join(f"{k}={v['digest']};" for k, v in sorted(per_key.items())).encode()).hexdigest()
    by_kind = {}
    for spec in specs:
        g = by_kind.setdefault(f"{spec.group}:{spec.kind}", {"specs": 0, "empty_expected": 0})
        g["specs"] += 1
        g["empty_expected"] += int(not truth[spec.key])
    return {"forms": [f or "default" for f in forms], **totals, "by_group": by_kind,
            "mismatches": mismatches[:MAX_LISTED], "mismatch_count": len(mismatches),
            "per_query": per_key, "suite_digest": suite, "passed": not mismatches}


def validate_store(store, cfg: GeneratorConfig, batch_size: int = 1000, query_limit: int | None = None,
                   include_boundaries: bool = True, allow_updated: bool = False, queries: bool = True) -> dict:
    info = store.info()
    metadata = store.read_metadata()
    meta_problems = check_metadata(metadata, cfg)
    ids = check_ids(store, cfg)
    content = compare_content(store, cfg, batch_size=batch_size, allow_updated=allow_updated)
    indexes = check_indexes(store)
    qres = check_queries(store, cfg, query_limit, include_boundaries) if queries else None
    parts = {"metadata": not meta_problems, "ids": ids["passed"], "content": content["passed"],
             "indexes": indexes["passed"], "queries": qres["passed"] if qres else None}
    return {
        "report_type": "m2_validation",
        "m2_version": M2_VERSION,
        "engine": info.engine,
        "server_version": info.server_version,
        "target": store.target,
        "dataset": dataset_meta(cfg),
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S%z"),
        "load_metadata": metadata,
        "metadata_problems": meta_problems,
        "ids": ids,
        "content": content,
        "indexes": indexes,
        "queries": qres,
        "passed_parts": parts,
        "passed": all(v for v in parts.values() if v is not None),
        "note": "No timing is measured in M2.",
    }


# ------------------------------------------------------------------ cross-engine
def compare_reports(a: dict, b: dict) -> dict:
    """Compare two validation reports (e.g. PostgreSQL and MongoDB) for equivalence."""
    reasons = []
    if a.get("report_type") != "m2_validation" or b.get("report_type") != "m2_validation":
        reasons.append("both inputs must be m2_validation reports")
        return {"equivalent": False, "reasons": reasons}
    if a["dataset"] != b["dataset"]:
        reasons.append(f"different datasets: {a['dataset']} vs {b['dataset']}")
    for r in (a, b):
        if not r["passed"]:
            reasons.append(f"{r['engine']} validation did not pass: {r['passed_parts']}")
    ca, cb = a["content"]["checksums"], b["content"]["checksums"]
    for k in ("full_actual", "stable_actual"):
        if ca[k] != cb[k]:
            reasons.append(f"logical checksum {k} differs")
    if ca["full_expected"] != cb["full_expected"]:
        reasons.append("expected (generator) checksums differ: reports were made with different generator output")
    qa, qb = a.get("queries"), b.get("queries")
    if not qa or not qb:
        reasons.append("query equivalence missing from at least one report")
    else:
        if set(qa["per_query"]) != set(qb["per_query"]):
            reasons.append("different query sets")
        else:
            diff = [k for k in qa["per_query"] if qa["per_query"][k]["digest"] != qb["per_query"][k]["digest"]]
            if diff:
                reasons.append(f"{len(diff)} query result digests differ, e.g. {diff[:5]}")
        if qa["suite_digest"] != qb["suite_digest"]:
            reasons.append("query suite digests differ")
    return {
        "report_type": "m2_comparison",
        "engines": [a.get("engine"), b.get("engine")],
        "dataset": a.get("dataset"),
        "counts": [a["ids"]["count"], b["ids"]["count"]],
        "full_checksum": ca.get("full_actual"),
        "query_suite_digest": qa.get("suite_digest") if qa else None,
        "equivalent": not reasons,
        "reasons": reasons,
        "scope": "logical equivalence of stored data and Q1-Q3 results; says nothing about performance",
    }
