"""One E2 or E3 run (one engine, one repetition), following the E1 environment and safety protocol.

E2 run (docs/e2e3/DECISIONS.md D-04..D-14):
  environment (identity, Docker Desktop closed, container switch, memory) -> reload + validate the
  e2_ target (M2 loader, Mongo {w:1, j:true}) -> stabilize -> storage after load -> build the strategy's
  index (timed) + ANALYZE -> storage after build -> plans for every query parameter, index-use
  assertion (a failure stops the run before any measurement) -> monitors start -> query warm-up ->
  measured queries (Q1 and Q2, rounds over the 100 parameters) -> counters -> update warm-up (500) ->
  measured updates (5,000 E1 update operations) -> counters -> monitors stop -> post checks (query id
  sets on the first round vs generator ground truth, every update matched one document, final state
  == replay) -> statistics -> raw folder.
E3 run (D-15..D-17, D-21):
  environment -> fresh empty e3_ target (+ the pair-a index when index = a, build timed separately)
  -> stabilize -> counters -> monitors -> batches generated outside the timer, each write call timed
  (serialization inside) -> counters -> monitors stop -> count, id set and full content validation ->
  storage -> statistics -> raw folder.
"""
from __future__ import annotations

import tempfile
import time
from pathlib import Path

import numpy as np

from bench.db.base import batched
from bench.db.connections import MongoSettings, PostgresSettings, read_env_file
from bench.db.equivalence import check_ids, compare_content
from bench.db.queries import build_specs, expected_ids
from bench.e1.environment import (
    ENV_FILE, Docker, confirm_exclusive, docker_desktop_status, environment_record, memory_precheck, switch_to,
    verify_identity,
)
from bench.e1.monitor import HEADER as RESOURCE_HEADER, Monitor, evaluate
from bench.e1.orchestrate import reload_and_validate
from bench.e1.runner import run_phase
from bench.e1.schedule import Schedule
from bench.e1.stats import latency_summary, phase_statistics
from bench.e1.verify import check_final_state, check_updates, replay
from bench.generator import iter_docs, load_config

from . import __version__, design
from .diskstats import HEADER as DISK_HEADER, DiskSampler, summarize
from .results import gz_csv, run_id as make_run_id, write_run
from .sessions import MongoSession, PgSession, numeric_delta


class PlanAssertionError(RuntimeError):
    """The intended index was not used (or a baseline used a secondary index); the run is invalid."""


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S%z")


def open_store(engine: str, tgt: str):
    if engine == "postgres":
        from bench.db.postgres import PostgresStore
        return PostgresStore(PostgresSettings.from_env(), target=tgt)
    from bench.db.mongo import MongoStore
    from pymongo.write_concern import WriteConcern
    return MongoStore(MongoSettings.from_env(), target=tgt, write_concern=WriteConcern(w=1, j=True))


def open_session(engine: str, tgt: str, experiment: str):
    if engine == "postgres":
        return PgSession(PostgresSettings.from_env(), tgt, experiment)
    return MongoSession(MongoSettings.from_env(), tgt, experiment)


CODE_PATHS = ("bench", "tests", "scripts", ".gitignore")


def code_state() -> dict:
    """Commit of the code that produced the run; raw runs refuse uncommitted code (user rule, 2026-12-11)."""
    import subprocess
    root = Path(__file__).resolve().parents[2]
    commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
    dirty = subprocess.run(["git", "status", "--porcelain", "--", *CODE_PATHS], cwd=root, capture_output=True,
                           text=True).stdout.strip()
    return {"commit": commit or None, "code_dirty": bool(dirty), "dirty_paths": dirty.splitlines()[:20]}


class UncommittedCodeError(RuntimeError):
    pass


def prelude(record: dict, engine: str, docker: Docker, manage_containers: bool, attest: bool) -> dict:
    record["code"] = code_state()
    if record.get("kind") == "raw" and (record["code"]["code_dirty"] or not record["code"]["commit"]):
        raise UncommittedCodeError(f"raw runs need committed code: {record['code']['dirty_paths'][:5]}")
    record["environment"] = environment_record()
    identity = verify_identity(docker)
    record["docker_identity"] = identity
    record["docker_desktop"] = docker_desktop_status(attest)
    if manage_containers:
        record["containers"] = switch_to(engine, docker, identity)
    else:
        record["containers"] = {"managed": False, **confirm_exclusive(engine, docker)}
    record["memory_precheck"] = memory_precheck()
    return identity


def update_ops(cfg, phase: str, n: int):
    """The first n update operations of the E1 workload-A schedule for this phase (E1 update mix)."""
    sched = Schedule(cfg.seed, "A", phase, cfg.count, cfg.statuses)
    ops, i = [], 0
    while len(ops) < n:
        batch = sched.ops(2 * (n - len(ops)) + 20, start=i)
        i += len(batch)
        ops += [op for op in batch if op.kind == "update"]
    return ops[:n]


def _meminfo() -> tuple[int, int]:
    """(MemAvailable bytes, pswpout pages) from /proc."""
    avail = next(int(l.split()[1]) * 1024 for l in open("/proc/meminfo") if l.startswith("MemAvailable:"))
    pswpout = next(int(l.split()[1]) for l in open("/proc/vmstat") if l.startswith("pswpout "))
    return avail, pswpout


def settle(max_s: float = 60.0, interval: float = 5.0, mem_tol: int = 50 * 1024 ** 2, sample=_meminfo,
           sleep=time.sleep, clock=time.monotonic) -> dict:
    """D-38: wait until MemAvailable is stable (< 50 MiB change) and pswpout is unchanged over two consecutive
    intervals, for at most max_s; then continue regardless. Returns what happened."""
    t0 = clock()
    samples = [sample()]
    stable = 0
    while clock() - t0 < max_s:
        sleep(interval)
        samples.append(sample())
        (a0, s0), (a1, s1) = samples[-2], samples[-1]
        stable = stable + 1 if (abs(a1 - a0) < mem_tol and s1 == s0) else 0
        if stable >= 2:
            break
    return {"settled": stable >= 2, "waited_s": round(clock() - t0, 1), "samples": len(samples),
            "mem_available_bytes": samples[-1][0], "pswpout_delta": samples[-1][1] - samples[0][1]}


def time_queries(session, requests, keep_ids: set[int] | None = None, clock=time.perf_counter_ns):
    """Timed loop: one driver call per query; ids of the selected queries are kept for checking."""
    n = len(requests)
    lat = np.zeros(n, dtype=np.int64)
    rows_n = np.zeros(n, dtype=np.int32)
    ids = {}
    run = session.run_query
    error = None
    done = 0
    t_start = clock()
    e0 = time.time()
    try:
        for i in range(n):
            t0 = clock()
            rows = run(requests[i])
            t1 = clock()
            lat[i] = t1 - t0
            rows_n[i] = len(rows)
            if keep_ids is not None and i in keep_ids:
                ids[i] = session.result_ids(rows)
            done = i + 1
    except Exception as exc:
        error = f"{type(exc).__name__}: {str(exc)[:300]} (at query {done})"
    return {"latency_ns": lat[:done], "rows": rows_n[:done], "ids": ids, "wall_ns": clock() - t_start,
            "epoch": (e0, time.time()), "error": error, "completed": done}


def _monitors(identity: dict, engine: str, prefix: str):
    tmp = Path(tempfile.mkdtemp(prefix=prefix))
    mon = Monitor(tmp / "resources.csv", identity["services"][engine]["id"]).start()
    disk = DiskSampler(tmp / "diskstats.csv").start()
    return mon, disk


# ================================================================================== E2
def execute_e2_run(run: dict, kind: str = "raw", *, docker: Docker | None = None, manage_containers: bool = True,
                   attest: bool = False, results_base: Path | None = None, baseline_rounds: int | None = None,
                   env_file: str | None = None) -> tuple[Path, dict]:
    engine, strategy, size, depth, rep = run["engine"], run["strategy"], run["size_kb"], run["depth"], run["rep"]
    if design.STRATEGIES.get(strategy) != engine:
        raise ValueError(f"strategy {strategy} does not belong to {engine}")
    read_env_file(env_file or ENV_FILE)
    count = int(run.get("count", design.E2_COUNT))
    cfg = load_config(size_kb=size, depth=depth, count=count, seed=design.SEED)
    tgt = design.target("e2", size, depth, count)
    rid = make_run_id("e2", kind, run)
    baseline = strategy in design.BASELINES
    rounds = baseline_rounds if (baseline and baseline_rounds) else (
        design.BASELINE_ROUNDS if baseline else design.INDEXED_ROUNDS)
    record = {"run_id": rid, "experiment": "e2", "kind": kind, "version": __version__, "status": "aborted",
              "run": dict(run), "engine": engine, "strategy": strategy, "target": tgt,
              "dataset": {"name": cfg.name, "size_kb": size, "depth": depth, "count": cfg.count, "seed": cfg.seed},
              "query_rounds": rounds, "started_at": _now(), "steps": []}
    step = lambda name, **kw: record["steps"].append({"at": _now(), "step": name, **kw})  # noqa: E731
    files: dict[str, bytes] = {}
    store = session = mon = disk = None
    res_rows, disk_rows, lat_rows = [], [], []
    docker = docker or Docker()
    try:
        identity = prelude(record, engine, docker, manage_containers, attest)
        step("environment verified")
        store = open_store(engine, tgt)
        record["dataset_validation"] = reload_and_validate(store, cfg)
        step("dataset reloaded and validated")
        session = open_session(engine, tgt, "e2")
        record["engine_settings"] = session.settings()
        record["dropped_indexes"] = session.drop_secondary_indexes()
        record["stabilization"] = session.stabilize()
        record["storage_after_load"] = session.storage()
        record["index_build"] = session.build_index(strategy, depth)
        record["storage_after_index"] = session.storage()
        record["secondary_indexes"] = session.secondary_indexes()
        step("index built", build_s=record["index_build"].get("build_s"))

        specs = [s for s in build_specs(cfg, include_boundaries=False) if s.kind in design.QUERY_KINDS]
        form = design.pg_form(strategy) if engine == "postgres" else "default"
        reqs = {s.key: session.query_request(s, depth, form) for s in specs}
        record["query_examples"] = {}
        for k in design.QUERY_KINDS:
            ex = reqs[next(s for s in specs if s.kind == k).key]
            record["query_examples"][k] = (
                {"sql": ex[0], "params": list(ex[1])} if engine == "postgres"
                else {"find": tgt, "filter": ex, "sort": {"_id": 1}})
        plan_rows, bad = [], []
        for s in specs:
            summ = session.explain(reqs[s.key])
            ok = design.index_used(engine, strategy, summ, tgt)
            plan_rows.append({"key": s.key, "ok": ok, **summ})
            if not ok:
                bad.append(s.key)
        generic = {}
        if engine == "postgres":
            for k in design.QUERY_KINDS:
                first = next(s for s in specs if s.kind == k)
                g = session.explain_generic(reqs[first.key])
                generic[k] = {**g, "ok": design.index_used(engine, strategy, g, tgt)}
                if not generic[k]["ok"]:
                    bad.append(f"generic:{k}")
        record["plans"] = {"form": form, "checked": len(plan_rows), "failed": bad[:20], "n_failed": len(bad),
                           "generic_plans": generic,
                           "node_types": sorted({t for p in plan_rows for t in p.get("node_types", p.get("stages", []))}),
                           "indexes_seen": sorted({i for p in plan_rows for i in p["indexes"]})}
        files["plans.json.gz"] = __import__("gzip").compress(
            __import__("json").dumps(plan_rows).encode(), mtime=0)
        if bad:
            raise PlanAssertionError(f"index-use assertion failed for {len(bad)} plan(s): {bad[:5]}")
        step("plans verified")

        truth = expected_ids(cfg, specs)
        mon, disk = _monitors(identity, engine, "e2mon_")
        if baseline:
            warm_specs = [s for k in design.QUERY_KINDS for s in specs if s.kind == k][:0]
            for k in design.QUERY_KINDS:
                warm_specs += [s for s in specs if s.kind == k][:design.BASELINE_WARMUP_QUERIES]
        else:
            warm_specs = specs * design.WARMUP_ROUNDS
        warm = time_queries(session, [reqs[s.key] for s in warm_specs])
        if warm["error"]:
            raise RuntimeError(f"query warm-up error: {warm['error']}")
        meas_specs = [s for _ in range(rounds) for k in design.QUERY_KINDS for s in specs if s.kind == k]
        first_round = set(range(len(specs)))
        c0 = session.counters()
        q = time_queries(session, [reqs[s.key] for s in meas_specs], keep_ids=first_round)
        c1 = session.counters()
        step("queries done", error=q["error"])
        uw, um = update_ops(cfg, "warmup", design.UPDATE_WARMUP), update_ops(cfg, "measure", design.UPDATE_MEASURED)
        wphase = run_phase(session, uw, cfg, "update_warmup")
        if wphase.error:
            raise RuntimeError(f"update warm-up error: {wphase.error}")
        c2 = session.counters()
        uphase = run_phase(session, um, cfg, "update_measure")
        c3 = session.counters()
        res_rows, disk_rows = mon.stop(), disk.stop()
        record["monitor"] = {"exitcode": mon.exitcode, "disk_exitcode": disk.exitcode,
                             "container_cgroup_found": mon.cgroup_found}
        mon = disk = None
        step("updates done", error=uphase.error)

        record["counters"] = {"queries": numeric_delta(c0, c1), "updates": numeric_delta(c2, c3),
                              "snapshots": {"before_queries": c0, "after_updates": c3}}
        if engine == "postgres":
            record["prepared_statements"] = session.prepared_statements()
        window = (q["epoch"][0], uphase.epoch_end)
        record["validity"] = evaluate(res_rows, *window)
        record["disk"] = {"queries": summarize(disk_rows, *q["epoch"]),
                          "updates": summarize(disk_rows, uphase.epoch_start, uphase.epoch_end)}

        wrong = [meas_specs[i].key for i, got in q["ids"].items() if got != truth[meas_specs[i].key]]
        checks = {"query_error": q["error"], "query_ids_checked": len(q["ids"]), "query_ids_wrong": wrong[:20],
                  "update_error": uphase.error, "updates": check_updates(uphase),
                  "transaction_idle": session.transaction_idle()}
        checks["final_state"] = check_final_state(store, cfg, replay(cfg, [uw, um]))
        record["post_checks"] = checks
        kinds = np.array([s.kind for s in meas_specs[: q["completed"]]])
        record["statistics"] = {
            "queries": {k: {**latency_summary(q["latency_ns"][kinds == k]),
                            "rows_mean": float(q["rows"][kinds == k].mean()) if (kinds == k).any() else None}
                        for k in design.QUERY_KINDS},
            "query_wall_s": q["wall_ns"] / 1e9,
            "updates": phase_statistics(uphase, um)}
        lat_rows = [("query", i, meas_specs[i].kind, meas_specs[i].key, int(q["rows"][i]), int(q["latency_ns"][i]))
                    for i in range(q["completed"])]
        lat_rows += [("update", i, um[i].update_op, um[i].doc_id, int(uphase.matched[i]), int(uphase.latency_ns[i]))
                     for i in range(uphase.n_completed)]
        failures = []
        if q["error"] or uphase.error:
            failures.append("phase error")
        if wrong:
            failures.append(f"{len(wrong)} query result(s) differ from the generator ground truth")
        if not checks["updates"]["passed"]:
            failures.append("update match check failed")
        if not checks["final_state"]["passed"]:
            failures.append("final state check failed")
        if not checks["transaction_idle"]:
            failures.append("transaction left open")
        failures += record["validity"]["invalid_reasons"]
        record["failures"], record["warnings"] = failures, list(record["validity"]["warnings"])
        record["status"] = "rejected" if failures else "accepted"
    except PlanAssertionError as exc:
        record["status"] = "invalid_plan"
        record["abort_reason"] = str(exc)[:500]
        step("plan assertion failed")
    except Exception as exc:
        record["abort_reason"] = f"{type(exc).__name__}: {str(exc)[:500]}"
        step("aborted", reason=record["abort_reason"])
    finally:
        for m in (mon, disk):
            if m is not None:
                try:
                    m.stop()
                except Exception:
                    pass
        record["container_log"] = list(docker.log)
        for obj in (session, store):
            if obj is not None:
                obj.close()
    record["finished_at"] = _now()
    files["latencies.csv.gz"] = gz_csv(["phase", "index", "kind", "key_or_doc", "rows_or_matched", "latency_ns"],
                                       lat_rows)
    files["resources.csv.gz"] = gz_csv(RESOURCE_HEADER, res_rows)
    files["diskstats.csv.gz"] = gz_csv(DISK_HEADER, disk_rows)
    folder = write_run("e2", kind, rid, record, files, base=results_base)
    return folder, record


# ================================================================================== E3
def execute_e3_run(run: dict, kind: str = "raw", *, docker: Docker | None = None, manage_containers: bool = True,
                   attest: bool = False, results_base: Path | None = None,
                   env_file: str | None = None, settle_wait: bool = False) -> tuple[Path, dict]:
    engine, method, size, depth, rep = run["engine"], run["method"], run["size_kb"], run["depth"], run["rep"]
    batch, index, n_docs = int(run["batch"]), run["index"], int(run["n_docs"])
    if design.E3_METHODS.get(method) != engine:
        raise ValueError(f"method {method} does not belong to {engine}")
    if n_docs % batch:
        raise ValueError("n_docs must be a multiple of the batch size")
    read_env_file(env_file or ENV_FILE)
    cfg = load_config(size_kb=size, depth=depth, count=n_docs, seed=design.SEED)
    tgt = design.target("e3", size, depth)
    strategy = design.e3_strategy(engine, index)
    rid = make_run_id("e3", kind, run)
    record = {"run_id": rid, "experiment": "e3", "kind": kind, "version": __version__, "status": "aborted",
              "run": dict(run), "engine": engine, "method": method, "strategy": strategy, "target": tgt,
              "dataset": {"name": cfg.name, "size_kb": size, "depth": depth, "count": n_docs, "seed": cfg.seed,
                          "logical_bytes": n_docs * cfg.target_bytes},
              "started_at": _now(), "steps": []}
    step = lambda name, **kw: record["steps"].append({"at": _now(), "step": name, **kw})  # noqa: E731
    store = session = mon = disk = None
    res_rows, disk_rows = [], []
    batch_ns = np.zeros(n_docs // batch, dtype=np.int64)
    docker = docker or Docker()
    try:
        identity = prelude(record, engine, docker, manage_containers, attest)
        step("environment verified")
        store = open_store(engine, tgt)
        store.prepare(reset=True)
        store.write_metadata({"status": "e3 insert", "experiment": "e3", "run_id": rid, "method": method,
                              "batch": batch, "index": index, "dataset": record["dataset"], "started_at": _now()})
        session = open_session(engine, tgt, "e3")
        record["engine_settings"] = session.settings()
        record["index_build"] = session.build_index(strategy, depth)
        record["secondary_indexes"] = session.secondary_indexes()
        record["stabilization"] = session.stabilize()
        if settle_wait:
            record["settle"] = settle()
        step("empty target ready")
        sql = session.insert_sql(batch) if method == "pg_insert" else None
        c0 = session.counters()
        mon, disk = _monitors(identity, engine, "e3mon_")
        clock = time.perf_counter_ns
        e0 = time.time()
        first = last = None
        written = 0
        for b, rows in enumerate(batched(iter_docs(cfg), batch)):        # generation outside the timer
            payload = session.mongo_docs(rows) if method == "mongo_insert_many" else rows
            t0 = clock()
            if method == "pg_copy":
                n = session.copy_batch(payload)
            elif method == "pg_insert":
                n = session.insert_batch(payload, sql)
            else:
                n = session.insert_many(payload)
            t1 = clock()
            if n != len(rows):
                raise RuntimeError(f"batch {b}: wrote {n} of {len(rows)}")
            batch_ns[b] = t1 - t0
            first = t0 if first is None else first
            last = t1
            written += n
        e1 = time.time()
        c1 = session.counters()
        res_rows, disk_rows = mon.stop(), disk.stop()
        record["monitor"] = {"exitcode": mon.exitcode, "disk_exitcode": disk.exitcode,
                             "container_cgroup_found": mon.cgroup_found}
        mon = disk = None
        step("insert done", written=written)
        record["counters"] = {"insert": numeric_delta(c0, c1), "snapshots": {"before": c0, "after": c1}}
        record["validity"] = evaluate(res_rows, e0, e1)
        record["disk"] = summarize(disk_rows, e0, e1)
        ids = check_ids(store, cfg)
        content = compare_content(store, cfg, batch_size=1000)
        record["validation"] = {"count": ids["count"], "ids_passed": ids["passed"], "content_passed": content["passed"],
                                "logical_checksum": content["checksums"]["full_actual"]}
        record["storage_after_insert"] = session.storage()
        insert_s = int(batch_ns.sum()) / 1e9
        record["statistics"] = {
            "documents": written, "batches": len(batch_ns), "insert_time_s": insert_s,
            "wall_time_s": (last - first) / 1e9 if first is not None else None,
            "docs_per_s": written / insert_s if insert_s else None,
            "mb_per_s": record["dataset"]["logical_bytes"] / 1e6 / insert_s if insert_s else None,
            "batch_latency": latency_summary(batch_ns),
            "definition": "insert time = sum of timed write calls (serialization inside, generation outside)"}
        failures = []
        if not (ids["passed"] and content["passed"]):
            failures.append("post-insert validation failed")
        if insert_s < design.E3_MIN_WINDOW_S:
            record.setdefault("warnings", []).append(f"insert window {insert_s:.1f} s < {design.E3_MIN_WINDOW_S} s")
        failures += record["validity"]["invalid_reasons"]
        record["failures"] = failures
        record["warnings"] = record.get("warnings", []) + list(record["validity"]["warnings"])
        record["status"] = "rejected" if failures else "accepted"
        store.write_metadata({"status": "complete", "experiment": "e3", "run_id": rid, "finished_at": _now()})
        session.close()
        session = None
        store.drop_target()                        # D-29: bound disk use (WSL2 disk image lives on C:)
        record["target_dropped"] = True
    except Exception as exc:
        record["abort_reason"] = f"{type(exc).__name__}: {str(exc)[:500]}"
        step("aborted", reason=record["abort_reason"])
    finally:
        for m in (mon, disk):
            if m is not None:
                try:
                    m.stop()
                except Exception:
                    pass
        record["container_log"] = list(docker.log)
        for obj in (session, store):
            if obj is not None:
                obj.close()
    record["finished_at"] = _now()
    files = {"batches.csv.gz": gz_csv(["batch", "latency_ns"], [(i, int(x)) for i, x in enumerate(batch_ns)]),
             "resources.csv.gz": gz_csv(RESOURCE_HEADER, res_rows),
             "diskstats.csv.gz": gz_csv(DISK_HEADER, disk_rows)}
    folder = write_run("e3", kind, rid, record, files, base=results_base)
    return folder, record
