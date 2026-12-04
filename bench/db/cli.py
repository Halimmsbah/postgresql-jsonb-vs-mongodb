"""M2 command-line interface:  python -m bench.db <command> ...

    load      stream a generated dataset into one database (refuses to overwrite; --reset is explicit)
    status    read-only: target existence, count, load metadata, index inventory
    validate  ids + content + domains + Q1-Q3 equivalence against the generator -> JSON report
    queries   Q1-Q3 equivalence only -> JSON report
    storage   logical vs physical storage metrics -> JSON report
    compare   compare two validation reports (e.g. PostgreSQL vs MongoDB); no database needed

Credentials are read from the environment / .env and never printed. No command
measures or reports timing (M3).
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

from bench.generator.config import load_config

from .base import DEFAULT_DOCUMENTS, DatasetExistsError, UnsafeResetError
from .connections import DEFAULT_ENV_FILE, ConfigError, MongoSettings, PostgresSettings, read_env_file

ROOT = Path(__file__).resolve().parents[2]
OUT_DIR = ROOT / "results" / "m2"


def open_store(db: str, target: str, env_file: str | None):
    read_env_file(env_file or DEFAULT_ENV_FILE)
    if db == "postgres":
        from .postgres import PostgresStore
        return PostgresStore(PostgresSettings.from_env(), target=target)
    if db == "mongo":
        from .mongo import MongoStore
        return MongoStore(MongoSettings.from_env(), target=target)
    raise ValueError(f"unknown database {db!r}")


def _cfg(args):
    return load_config(args.config, size_kb=args.size_kb, depth=args.depth, count=args.count, seed=args.seed)


def _write(report: dict, out: str, engine: str, kind: str, dataset: str) -> Path:
    d = Path(out)
    d.mkdir(parents=True, exist_ok=True)
    path = d / f"{engine}_{dataset}_{kind}_{time.strftime('%Y%m%d-%H%M%S')}.json"
    path.write_text(json.dumps(report, indent=2, default=str))
    return path


def cmd_load(args) -> int:
    from .loader import load_dataset
    cfg = _cfg(args)
    last = [0]

    def progress(done, total):
        if done - last[0] >= max(total // 10, 1) or done == total:
            print(f"  {done:,}/{total:,} documents", file=sys.stderr, flush=True)
            last[0] = done

    with open_store(args.db, args.target, args.env_file) as store:
        meta = load_dataset(store, cfg, batch_size=args.batch_size, reset=args.reset,
                            allow_large=args.allow_large, progress=progress)
    print(f"{args.db}:{args.target} loaded {meta['loaded']:,} documents of {cfg.name} "
          f"(status {meta['status']}, batch size {meta['batch_size']})")
    return 0


def cmd_status(args) -> int:
    with open_store(args.db, args.target, args.env_file) as store:
        info, state = store.info(), store.state()
        out = {"engine": info.engine, "server_version": info.server_version, "target": store.target,
               "exists": state.exists, "count": state.count, "load_metadata": state.metadata,
               "indexes": store.index_inventory() if state.exists else []}
    print(json.dumps(out, indent=2, default=str))
    return 0


def cmd_validate(args) -> int:
    from .equivalence import validate_store
    cfg = _cfg(args)
    with open_store(args.db, args.target, args.env_file) as store:
        report = validate_store(store, cfg, batch_size=args.batch_size, query_limit=args.query_limit,
                                include_boundaries=not args.no_boundaries, allow_updated=args.allow_updated,
                                queries=not args.skip_queries)
    path = _write(report, args.out, report["engine"], "validation", cfg.name)
    print(f"{report['engine']}:{report['target']} {cfg.name}: {'PASS' if report['passed'] else 'FAIL'} "
          f"{report['passed_parts']}")
    q = report["queries"]
    if q:
        print(f"  queries: {q['matched']}/{q['executed']} executed queries matched the generator "
              f"(forms: {', '.join(q['forms'])})")
    print(f"  full logical checksum: {report['content']['checksums']['full_actual']}")
    print(f"report: {path}")
    return 0 if report["passed"] else 1


def cmd_queries(args) -> int:
    from .equivalence import check_queries
    cfg = _cfg(args)
    with open_store(args.db, args.target, args.env_file) as store:
        engine = store.engine
        q = check_queries(store, cfg, args.query_limit, not args.no_boundaries)
    report = {"report_type": "m2_queries", "engine": engine, "target": args.target, "dataset": cfg.name, **q}
    path = _write(report, args.out, engine, "queries", cfg.name)
    print(f"{engine}: {q['matched']}/{q['executed']} queries matched the generator -> "
          f"{'PASS' if q['passed'] else 'FAIL'}")
    print(f"report: {path}")
    return 0 if q["passed"] else 1


def cmd_storage(args) -> int:
    from .storage import inspect
    cfg = _cfg(args)
    with open_store(args.db, args.target, args.env_file) as store:
        report = inspect(store, cfg, flush=not args.no_fsync)
    path = _write(report, args.out, report["engine"], "storage", cfg.name)
    print(json.dumps({k: report[k] for k in report if k in (
        "engine", "logical", "jsonb_column", "value_storage_classes", "relation_bytes", "toast",
        "bson_logical", "collection", "wiredtiger", "ratios")}, indent=2, default=str))
    print(f"report: {path}")
    return 0


def cmd_compare(args) -> int:
    from .equivalence import compare_reports
    a = json.loads(Path(args.a).read_text())
    b = json.loads(Path(args.b).read_text())
    result = compare_reports(a, b)
    path = _write(result, args.out, "compare", "comparison", (a.get("dataset") or {}).get("name", "unknown"))
    print(f"{' vs '.join(map(str, result['engines']))}: {'EQUIVALENT' if result['equivalent'] else 'NOT EQUIVALENT'}")
    for r in result["reasons"]:
        print(f"  - {r}")
    print(f"report: {path}")
    return 0 if result["equivalent"] else 1


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="python -m bench.db", description=__doc__.split("\n\n")[0])
    ap.add_argument("--env-file", default=None, help="env file with credentials (default: ./.env); never printed")
    ap.add_argument("--config", default=None, help="generator TOML (default: config/generator.toml)")
    ap.add_argument("--out", default=str(OUT_DIR), help="report directory (default: results/m2)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def db(p):
        p.add_argument("--db", required=True, choices=["postgres", "mongo"])
        p.add_argument("--target", default=DEFAULT_DOCUMENTS, help="table/collection (default benchmark_documents)")

    def dataset(p):
        p.add_argument("--size-kb", type=int, required=True)
        p.add_argument("--depth", type=int, required=True)
        p.add_argument("--count", type=int, required=True)
        p.add_argument("--seed", type=int, default=None, help="default: seed from config (42)")

    p = sub.add_parser("load", help="load a dataset into one database")
    db(p); dataset(p)
    p.add_argument("--batch-size", type=int, default=1000)
    p.add_argument("--reset", action="store_true", help="drop ONLY this target (and its metadata) first")
    p.add_argument("--allow-large", action="store_true", help="permit datasets above 1 GiB logical JSON")
    p.set_defaults(func=cmd_load)

    p = sub.add_parser("status", help="read-only status of a target")
    db(p)
    p.set_defaults(func=cmd_status)

    p = sub.add_parser("validate", help="full equivalence validation against the generator")
    db(p); dataset(p)
    p.add_argument("--batch-size", type=int, default=1000)
    p.add_argument("--query-limit", type=int, default=None, help="use only the first N params per query kind")
    p.add_argument("--no-boundaries", action="store_true", help="skip the extra Q3 digit-boundary ranges")
    p.add_argument("--allow-updated", action="store_true", help="ignore status/counter values in content checks")
    p.add_argument("--skip-queries", action="store_true")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("queries", help="Q1-Q3 equivalence only")
    db(p); dataset(p)
    p.add_argument("--query-limit", type=int, default=None)
    p.add_argument("--no-boundaries", action="store_true")
    p.set_defaults(func=cmd_queries)

    p = sub.add_parser("storage", help="logical and physical storage metrics")
    db(p); dataset(p)
    p.add_argument("--no-fsync", action="store_true", help="MongoDB: do not run fsync before reading stats")
    p.set_defaults(func=cmd_storage)

    p = sub.add_parser("compare", help="compare two validation reports")
    p.add_argument("--a", required=True, help="first validation report (JSON)")
    p.add_argument("--b", required=True, help="second validation report (JSON)")
    p.set_defaults(func=cmd_compare)
    return ap


def main(argv=None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (DatasetExistsError, UnsafeResetError, ConfigError, ConnectionError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
