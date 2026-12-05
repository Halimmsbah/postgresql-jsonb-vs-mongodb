"""One E1 run (one engine, one repetition) following the approved protocol, and helpers for
cells and calibration. Every step outside the timed loops; nothing here measures time
except bench.e1.runner.

Protocol of execute_run():
 1. Environment: Docker identity (read-only), Docker Desktop closed (verified or attested),
    container switch (stop the other engine, start this one, readiness) when manage_containers,
    otherwise require exactly this engine running; memory >= 1 GiB.
 2. Reset + reload the e1test_ target with the M2 loader (MongoDB loads with {w:1, j:true}).
 3. Validation: load metadata, id set, full logical content == generator (M2 checks).
 4. Stabilization: PostgreSQL VACUUM (ANALYZE) + CHECKPOINT; MongoDB fsync.
 5. Monitor (1 Hz, separate process) starts.
 6. Warm-up: W operations of the separate warm-up schedule (own BLAKE2b phase salt, same
    workload mix and read/update ratio as the measured schedule), on the measured session.
 7. Warm-up state handling. The mode is always given explicitly. Q9 is resolved as reload
    (docs/decisions/M3_E1_Q9_resolution.md); measured runs accept only the resolved mode.
      reload:  the reset is steps 2-4 above (reload, validation, stabilization) BEFORE the
               warm-up. After the warm-up nothing is reset: no reload, VACUUM, CHECKPOINT,
               fsync or reconnect. The measured phase starts immediately on the same session,
               from the deterministic post-warm-up state (generator + warm-up updates).
      restore: (not used for measured runs) untimed set_status/set_counter back to the
               generator values for the fields warm-up changed, then full content check.
    Physical-state diagnostics are recorded after load, after warm-up (= start of the measured
    phase in reload mode: one snapshot, no extra work between the phases) and after the
    measured phase.
 8. Measured phase: N operations of the measured schedule.
 9. Monitor stops. Post-run checks (untimed): zero errors, every update matched exactly one
    document, sampled reads, final logical state == replay of the warm-up AND measured
    schedules (reload) or of the measured schedule (restore), no open transaction.
10. Validity (swap, memory, client CPU), duration flag (< 30 s), statistics, raw folder.
Status: accepted | flagged (warnings only) | rejected (failed check) | aborted (stopped before
the measured phase ended). Rejected and aborted runs are written, never discarded.
"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

from bench.db.connections import MongoSettings, PostgresSettings, read_env_file
from bench.db.equivalence import check_ids, check_metadata, compare_content
from bench.db.loader import load_dataset
from bench.generator import load_config
from bench.generator.config import GeneratorConfig

from . import __version__
from .environment import (
    ENV_FILE, Docker, EnvironmentAbort, confirm_exclusive, docker_desktop_status, environment_record,
    memory_precheck, switch_to, verify_identity,
)
from .monitor import HEADER as RESOURCE_HEADER, Monitor, evaluate
from .planning import MIN_DURATION_S, approved_counts, engine_order
from .q9 import WARMUP_MODES, check_mode  # noqa: F401  (WARMUP_MODES re-exported)
from .results import run_id as make_run_id, write_run
from .runner import run_phase
from .schedule import Op, Schedule, check_count
from .sessions import MongoE1Session, PgE1Session
from .stats import phase_statistics
from .targets import check_e1_target, e1_target
from .verify import check_final_state, check_sampled_reads, check_updates, replay, restore_plan, state_digest

LOAD_BATCH = 1000


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def open_store(engine: str, target: str):
    if engine == "postgres":
        from bench.db.postgres import PostgresStore
        return PostgresStore(PostgresSettings.from_env(), target=target)
    from bench.db.mongo import MongoStore
    from pymongo.write_concern import WriteConcern
    return MongoStore(MongoSettings.from_env(), target=target, write_concern=WriteConcern(w=1, j=True))


def open_session(engine: str, target: str):
    if engine == "postgres":
        return PgE1Session(PostgresSettings.from_env(), target)
    return MongoE1Session(MongoSettings.from_env(), target)


def reload_and_validate(store, cfg: GeneratorConfig) -> dict:
    meta = load_dataset(store, cfg, batch_size=LOAD_BATCH, reset=True)
    problems = check_metadata(store.read_metadata(), cfg)
    ids = check_ids(store, cfg)
    content = compare_content(store, cfg, batch_size=LOAD_BATCH)
    ok = not problems and ids["passed"] and content["passed"]
    out = {"load": {k: meta.get(k) for k in ("status", "loaded", "batch_size", "method", "write_concern")},
           "metadata_problems": problems, "ids": {k: ids[k] for k in ("count", "min", "max", "passed")},
           "content_passed": content["passed"], "logical_checksum": content["checksums"]["full_actual"],
           "expected_checksum": content["checksums"]["full_expected"], "passed": ok}
    if not ok:
        raise RuntimeError(f"dataset validation failed before measurement: {out}")
    return out


def restore_after_warmup(session, store, cfg, warm_ops) -> dict:
    state = replay(cfg, [warm_ops])
    plan = restore_plan(cfg, state)
    bad = []
    for doc_id, op_name, value in plan:
        req = session.prepare(Op(-1, "update", doc_id, op_name, value), cfg)
        if session.update(req) != 1:
            bad.append(doc_id)
    content = compare_content(store, cfg, batch_size=LOAD_BATCH)
    ok = not bad and content["passed"]
    out = {"mode": "restore", "touched_documents": len(state), "restore_updates": len(plan),
           "restore_failed_ids": bad[:20], "content_equals_generator": content["passed"],
           "logical_checksum": content["checksums"]["full_actual"], "passed": ok}
    if not ok:
        raise RuntimeError(f"warm-up restoration failed: {out}")
    return out


DIAGNOSTIC_POINTS = ("diagnostics_after_load", "diagnostics_after_warmup", "diagnostics_before", "diagnostics_after")


def _get(d, *keys):
    for k in keys:
        if not isinstance(d, dict) or k not in d:
            return None
        d = d[k]
    return d


def _pg_autovacuum(b, a, window) -> dict:
    """Autovacuum activity between two pg_stat snapshots b and a around an epoch window."""
    av_b, av_a = _get(b, "table_stats", "autovacuum_count"), _get(a, "table_stats", "autovacuum_count")
    last = _get(a, "table_stats", "last_autovacuum_epoch")
    in_window = bool(window and last is not None and window[0] <= last <= window[1])
    running = [x for x in (_get(b, "vacuum_in_progress"), _get(a, "vacuum_in_progress")) if isinstance(x, list)]
    delta = (av_a - av_b) if isinstance(av_a, int) and isinstance(av_b, int) else None
    return {"count_delta": delta, "last_autovacuum_in_window": in_window, "running_at_start_or_end": any(running),
            "overlapped": bool((delta or 0) > 0 or in_window or any(running))}


def physical_summary(engine: str, record: dict, window, warmup_window=None) -> dict:
    """Compact physical-state trajectory (no timing). Points: after load+stabilize, after
    warm-up, at the start of the measured phase, after the measured phase. PostgreSQL: dead
    tuples, HOT updates, sizes (TOAST separately) and autovacuum activity during the warm-up
    and during the measured phase. MongoDB: WiredTiger checkpoints (during warm-up and
    measurement), history-store and cache figures, collection storage sizes.
    Counters are diagnostics, not performance results."""
    pts = {p.replace("diagnostics_", ""): record.get(p) for p in DIAGNOSTIC_POINTS}
    out = {"engine": engine, "measured_window_epoch": list(window) if window else None,
           "warmup_window_epoch": list(warmup_window) if warmup_window else None, "points": {}}
    if engine == "postgres":
        for name, d in pts.items():
            out["points"][name] = {
                "n_dead_tup": _get(d, "table_stats", "n_dead_tup"),
                "n_tup_upd": _get(d, "table_stats", "n_tup_upd"),
                "n_tup_hot_upd": _get(d, "table_stats", "n_tup_hot_upd"),
                "autovacuum_count": _get(d, "table_stats", "autovacuum_count"),
                "autoanalyze_count": _get(d, "table_stats", "autoanalyze_count"),
                "total_bytes": _get(d, "sizes", "total_bytes"),
                "toast_total_bytes": _get(d, "sizes", "toast_total_bytes"),
                "heap_main_bytes": _get(d, "sizes", "heap_main_bytes"),
                "indexes_bytes": _get(d, "sizes", "indexes_bytes"),
                "vacuum_in_progress": _get(d, "vacuum_in_progress"),
            }
        m = _pg_autovacuum(pts.get("before"), pts.get("after"), window)
        w = _pg_autovacuum(pts.get("after_load"), pts.get("after_warmup"), warmup_window)
        out["autovacuum"] = {
            "count_delta_during_measurement": m["count_delta"],
            "last_autovacuum_in_measured_window": m["last_autovacuum_in_window"],
            "running_at_start_or_end": m["running_at_start_or_end"],
            "overlapped_measurement": m["overlapped"],
            "count_delta_during_warmup": w["count_delta"],
            "last_autovacuum_in_warmup_window": w["last_autovacuum_in_window"],
            "running_at_warmup_start_or_end": w["running_at_start_or_end"],
            "overlapped_warmup": w["overlapped"],
            "note": "pg_stat counters may lag ~1 s; an autovacuum that started and ended between two "
                    "snapshots is seen through the count delta",
        }
    else:
        for name, d in pts.items():
            cache = _get(d, "cache") or {}
            out["points"][name] = {
                "wiredtiger_checkpoints": _get(d, "wiredtiger_checkpoints"),
                "storageSize": _get(d, "collection", "storageSize"),
                "freeStorageSize": _get(d, "collection", "freeStorageSize"),
                "size": _get(d, "collection", "size"),
                "totalIndexSize": _get(d, "collection", "totalIndexSize"),
                "cache_bytes": cache.get("bytes currently in the cache"),
                "cache_dirty_bytes": cache.get("tracked dirty bytes in the cache"),
                "history_store": {k: v for k, v in cache.items() if "history store" in k},
            }
        def delta(x, y):
            cx, cy = _get(pts.get(x), "wiredtiger_checkpoints"), _get(pts.get(y), "wiredtiger_checkpoints")
            return (cy - cx) if isinstance(cx, int) and isinstance(cy, int) else None
        out["checkpoints_during_measurement"] = delta("before", "after")
        out["checkpoints_during_warmup"] = delta("after_load", "after_warmup")
    return out


def execute_run(*, engine: str, cfg: GeneratorConfig, workload: str, rep: int, n_measured: int, n_warmup: int,
                kind: str, warmup_mode: str, manage_containers: bool = True,
                attest_docker_desktop_closed: bool = False, env_file: str | None = None,
                results_base: Path | None = None, extra: dict | None = None, docker: Docker | None = None) -> tuple[Path, dict]:
    if engine not in ("postgres", "mongo"):
        raise ValueError("engine must be postgres or mongo")
    check_mode(warmup_mode)                     # explicit restore | reload; never a default (Q9)
    check_count(n_measured)
    check_count(n_warmup)
    engine_order(rep)
    if kind == "raw":
        # Q9 execution gate, before any environment, Docker or database action and before any
        # result folder: a measured run needs an approved Q9 resolution for this mode and a
        # calibration approved in that mode, and must use exactly the approved counts.
        counts = approved_counts(workload, warmup_mode)
        if (counts["N_w"], counts["W"]) != (n_measured, n_warmup):
            raise PermissionError(f"measured runs must use the approved counts N={counts['N_w']}, W={counts['W']}; "
                                  f"got N={n_measured}, W={n_warmup}")
    read_env_file(env_file or ENV_FILE)
    target = check_e1_target(e1_target(cfg.size_kb, cfg.depth))
    rid = make_run_id(kind, cfg.size_kb, cfg.depth, workload, rep, engine)
    record = {"run_id": rid, "kind": kind, "e1_version": __version__, "status": "aborted", "engine": engine,
              "workload": workload, "rep": rep, "engine_order_for_rep": list(engine_order(rep)),
              "dataset": {"name": cfg.name, "size_kb": cfg.size_kb, "depth": cfg.depth, "count": cfg.count,
                          "seed": cfg.seed}, "target": target, "n_measured": n_measured, "n_warmup": n_warmup,
              "warmup_mode": warmup_mode, "started_at": _now(), "steps": [], "extra": extra or {}}
    step = lambda name, **kw: record["steps"].append({"at": _now(), "step": name, **kw})  # noqa: E731
    phases, rows = [], []
    store = session = monitor = None
    measured_window = None
    try:
        record["environment"] = environment_record()
        docker = docker or Docker()
        identity = verify_identity(docker)
        record["docker_identity"] = identity
        record["docker_desktop"] = docker_desktop_status(attest_docker_desktop_closed)
        if manage_containers:
            record["containers"] = switch_to(engine, docker, identity)
        else:
            record["containers"] = {"managed": False, **confirm_exclusive(engine, docker)}
        record["memory_precheck"] = memory_precheck()
        step("environment verified")

        store = open_store(engine, target)
        record["dataset_validation"] = reload_and_validate(store, cfg)
        step("dataset reloaded and validated")
        session = open_session(engine, target)
        record["engine_settings"] = session.settings()
        record["stabilization"] = [session.stabilize()]
        record["diagnostics_after_load"] = session.diagnostics()
        step("stabilized")

        sched_w = Schedule(cfg.seed, workload, "warmup", cfg.count, cfg.statuses)
        sched_m = Schedule(cfg.seed, workload, "measure", cfg.count, cfg.statuses)
        warm_ops, meas_ops = sched_w.ops(n_warmup), sched_m.ops(n_measured)
        record["schedules"] = {"warmup": {**sched_w.describe(), "n": n_warmup, "sha256": sched_w.digest(n_warmup)},
                               "measure": {**sched_m.describe(), "n": n_measured, "sha256": sched_m.digest(n_measured)}}

        mon_path = Path(tempfile.mkdtemp(prefix="e1mon_")) / "resources.csv"
        container_id = identity["services"][engine]["id"]
        monitor = Monitor(mon_path, container_id).start()
        record["monitor"] = {"interval_s": 1.0, "container_cgroup_found": monitor.cgroup_found}

        warm = run_phase(session, warm_ops, cfg, "warmup")
        phases.append((warm, warm_ops))
        if warm.error:
            raise RuntimeError(f"warm-up error: {warm.error}")
        warm_updates = sum(1 for op in warm_ops if op.kind == "update")
        record["warmup_checks"] = {"operations": len(warm_ops), "reads": len(warm_ops) - warm_updates,
                                   "updates": check_updates(warm)}
        record["diagnostics_after_warmup"] = session.diagnostics()
        if warmup_mode == "reload":
            # Q9 = reload: the reset happened before the warm-up (steps 2-4). Nothing is reset
            # here; the measured phase follows on the same session from the deterministic
            # post-warm-up state. One diagnostics snapshot serves as both points.
            expected = replay(cfg, [warm_ops])
            record["warmup_state"] = {
                "mode": "reload", "reset_before_warmup": True, "reset_between_warmup_and_measurement": False,
                "same_session": True, "expected_touched_documents": len(expected),
                "expected_state_sha256": state_digest(expected),
                "note": "reload, validation and stabilization before the warm-up; no reload, VACUUM, "
                        "CHECKPOINT, fsync or reconnect between warm-up and measurement"}
            record["diagnostics_before"] = record["diagnostics_after_warmup"]
        else:
            if workload != "C":
                record["warmup_state"] = restore_after_warmup(session, store, cfg, warm_ops)
            else:
                record["warmup_state"] = {"mode": warmup_mode, "note": "read-only warm-up; no state change"}
            record["diagnostics_before"] = session.diagnostics()
        step("warm-up done")

        meas = run_phase(session, meas_ops, cfg, "measure")
        phases.append((meas, meas_ops))
        measured_window = (meas.epoch_start, meas.epoch_end)
        rows = monitor.stop()
        record["monitor"]["exitcode"] = monitor.exitcode
        monitor = None
        step("measured phase done", error=meas.error)
        record["diagnostics_after"] = session.diagnostics()
        record["physical_summary"] = physical_summary(engine, record, measured_window,
                                                      (warm.epoch_start, warm.epoch_end))

        checks = {"phase_error": meas.error,
                  "updates": check_updates(meas),
                  "sampled_reads": check_sampled_reads(meas, meas_ops, cfg, engine),
                  "transaction_idle": session.transaction_idle()}
        # expected final state: the warm-up updates persist in reload mode (no reset after the
        # warm-up); in restore mode the warm-up was undone before the measured phase
        replayed = [warm_ops, meas_ops] if warmup_mode == "reload" else [meas_ops]
        checks["final_state"] = check_final_state(store, cfg, replay(cfg, replayed))
        checks["final_state"]["replayed_phases"] = ["warmup", "measure"] if warmup_mode == "reload" else ["measure"]
        record["post_checks"] = checks
        record["validity"] = evaluate(rows, *measured_window)
        record["statistics"] = phase_statistics(meas, meas_ops)
        duration = record["statistics"]["wall_time_s"]
        warnings = list(record["validity"]["warnings"])
        if duration < MIN_DURATION_S:
            warnings.append(f"insufficient duration: {duration:.1f} s < {MIN_DURATION_S} s")
        if not record["monitor"]["container_cgroup_found"]:
            warnings.append("database container cgroup not found; container CPU/memory not sampled")
        if record["docker_desktop"]["status"] == "attested":
            warnings.append("Docker Desktop closure attested by operator, not verified")
        failures = []
        if meas.error:
            failures.append(f"measured phase error: {meas.error}")
        for key in ("updates", "sampled_reads", "final_state"):
            if not checks[key]["passed"]:
                failures.append(f"post-run check failed: {key}")
        if not checks["transaction_idle"]:
            failures.append("a transaction was left open")
        failures += record["validity"]["invalid_reasons"]
        if record["monitor"]["exitcode"] not in (0, None):
            failures.append(f"resource monitor exited with code {record['monitor']['exitcode']}")
        record["failures"], record["warnings"] = failures, warnings
        record["status"] = "rejected" if failures else ("flagged" if warnings else "accepted")
    except Exception as exc:
        record["abort_reason"] = f"{type(exc).__name__}: {str(exc)[:500]}"
        step("aborted", reason=record["abort_reason"])
    finally:
        if monitor is not None:
            rows = monitor.stop()
        if docker is not None:
            record["container_log"] = list(docker.log)
        for obj in (session, store):
            if obj is not None:
                obj.close()
    record["finished_at"] = _now()
    folder = write_run(kind, rid, record, phases, rows, RESOURCE_HEADER, base=results_base)
    return folder, record


def run_cell(*, cfg: GeneratorConfig, workload: str, rep: int, n_measured: int, n_warmup: int, kind: str,
             **kw) -> list[tuple[Path, dict]]:
    """Both engines for one repetition, in the approved order for that repetition."""
    out = []
    extra = dict(kw.pop("extra", None) or {})
    for slot, engine in enumerate(engine_order(rep), start=1):
        folder, rec = execute_run(engine=engine, cfg=cfg, workload=workload, rep=rep, n_measured=n_measured,
                                  n_warmup=n_warmup, kind=kind, extra={**extra, "engine_slot": slot}, **kw)
        out.append((folder, rec))
        if rec["status"] == "aborted":
            break
    return out


def reference_config(seed: int | None = None) -> GeneratorConfig:
    return load_config(size_kb=4, depth=3, count=20_000, seed=seed)
