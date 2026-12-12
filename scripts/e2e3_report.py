"""Final E2/E3 report tables (read-only over results/). Usage: python e2e3_report.py <repo> <outdir>"""
import collections
import glob
import json
import statistics as S
import sys
from pathlib import Path

ROOT = Path(sys.argv[1])
OUT = Path(sys.argv[2])
WINDOW = range(29, 80)          # E2 plan orders 29-79 (D-40/D-44)
med = lambda xs: S.median(xs) if xs else None  # noqa: E731


def fmt(x, d=3):
    if x is None:
        return "–"
    return f"{x:,.{d}f}" if isinstance(x, float) else f"{x:,}"


# ============================================================ E3 counts and sensitivity
def e3():
    logs = sorted(glob.glob(str(ROOT / "results/e3/stage_logs/*_raw_progress.jsonl"))) + \
        sorted(glob.glob(str(ROOT / "results/e3/stage_logs/*_raw_continuation_progress.jsonl")))
    rows = [json.loads(l) for f in logs for l in open(f) if l.strip()]
    attempts = collections.defaultdict(list)
    for r in rows:
        attempts[r["order"]].append(r)
    plan_n = 324
    status_counts = collections.Counter(r["status"] for r in rows)
    retried = {o for o, a in attempts.items() if any(x["run"].get("retry") for x in a)}
    retry_ok = {o for o in retried if any(x["run"].get("retry") and x["status"] == "accepted" for x in attempts[o])}
    accepted_orders = {o for o, a in attempts.items() if any(x["status"] == "accepted" for x in a)}
    missing = sorted(set(range(1, plan_n + 1)) - accepted_orders)
    recs = {}
    for r in rows:
        recs[r["folder"]] = json.load(open(Path(r["folder"]) / "run.json"))
    cell = collections.defaultdict(lambda: collections.defaultdict(list))
    for r in rows:
        u = r["run"]
        k = (u["size_kb"], u["depth"], u["batch"], u["index"], u["n_docs"])
        dps = recs[r["folder"]].get("statistics", {}).get("docs_per_s")
        cell[(k, u["method"])][r["status"]].append((u["rep"], dps, r))
    lines = ["# E3 final counts and rejected-run sensitivity (supplementary; not used in results)\n",
             f"Progress logs: {', '.join(Path(f).name for f in logs)}\n",
             "## Counts\n",
             f"- Planned (cell × method × repetition): {plan_n}",
             f"- Attempts: {len(rows)} ({dict(status_counts)})",
             f"- Plan orders with an accepted run: {len(accepted_orders)}",
             f"- Retried (one retry each): {len(retried)}; accepted on retry: {len(retry_ok)}; "
             f"still invalid after retry: {len(retried) - len(retry_ok)}",
             f"- Plan orders without an accepted run: {len(missing)} {missing}\n",
             "## Cells with n < 3 accepted repetitions\n",
             "| size | depth | batch | index | n_docs | method | n | missing reps |", "|---|---|---|---|---|---|---|---|"]
    for (k, m), d in sorted(cell.items()):
        reps = {rep for rep, _, _ in d.get("accepted", [])}
        if len(reps) < 3:
            lines.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {k[4]:,} | {m} | {len(reps)} | {sorted({1, 2, 3} - reps)} |")
    lines += ["\n## Rejected runs vs accepted runs of the same cell and method\n",
              "Ratio = rejected docs/s ÷ median docs/s of the accepted runs of the same cell and method.\n",
              "| order | rep | retry | size | depth | batch | index | method | swap-out | rejected docs/s | accepted median docs/s (n) | ratio |",
              "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    ratios = []
    for (k, m), d in sorted(cell.items()):
        acc = [x for _, x, _ in d.get("accepted", []) if x]
        for rep, dps, r in d.get("rejected", []):
            am = med(acc)
            ratio = dps / am if (dps and am) else None
            if ratio:
                ratios.append(ratio)
            reason = (r.get("failures") or [""])[0]
            swap = reason.split("out ")[-1].rstrip(")") if "swap" in reason else reason[:40]
            lines.append(f"| {r['order']} | {rep} | {'yes' if r['run'].get('retry') else ''} | {k[0]} | {k[1]} | {k[2]} | "
                         f"{k[3]} | {m} | {swap} | {fmt(dps, 0)} | {fmt(am, 0)} ({len(acc)}) | {fmt(ratio, 2)} |")
    if ratios:
        lines.append(f"\nRatios: n = {len(ratios)}, median {S.median(ratios):.2f}, min {min(ratios):.2f}, max {max(ratios):.2f}.")
    (OUT / "e3_final_counts_sensitivity.md").write_text("\n".join(lines) + "\n")
    # final per-cell docs/s table
    t = ["# E3 final docs/s per cell (accepted runs; median over repetitions; (n) = accepted repetitions)\n",
         "Flip = in repetitions where both engines have an accepted run, the faster engine (best PostgreSQL method vs MongoDB) differs.\n",
         "| size | depth | batch | index | n_docs | pg_insert | pg_copy | mongo_insert_many | flip |", "|---|---|---|---|---|---|---|---|---|"]
    keys = sorted({k for k, _ in cell})
    for k in keys:
        per = {}
        out = []
        for m in ("pg_insert", "pg_copy", "mongo_insert_many"):
            acc = {rep: x for rep, x, _ in cell[(k, m)].get("accepted", [])}
            per[m] = acc
            out.append(f"{fmt(med(list(acc.values())), 0)} ({len(acc)})")
        w = set()
        for rep in per["mongo_insert_many"]:
            pg = [per[x][rep] for x in ("pg_insert", "pg_copy") if rep in per[x]]
            if pg:
                w.add(max(pg) > per["mongo_insert_many"][rep])
        t.append(f"| {k[0]} | {k[1]} | {k[2]} | {k[3]} | {k[4]:,} | " + " | ".join(out) + f" | {'FLIP' if len(w) > 1 else ('·' if w else 'n/a')} |")
    (OUT / "first_look_e3.md").write_text("\n".join(t) + "\n")
    return {"attempts": len(rows), "status": dict(status_counts), "accepted_orders": len(accepted_orders),
            "retried": len(retried), "retry_accepted": len(retry_ok), "missing": missing}


# ============================================================ E2 both versions
def e2():
    runs = collections.defaultdict(list)
    allr = []
    for f in glob.glob(str(ROOT / "results/e2/raw/*/run.json")):
        r = json.load(open(f))
        if r["status"] != "accepted":
            continue
        allr.append(r)
        u = r["run"]
        runs[((u.get("count", 20000), u["size_kb"], u["depth"]), r["strategy"])].append(r)

    def q(r, kind, p):
        v = r["statistics"]["queries"][kind][p]
        return v if isinstance(v, (int, float)) else None

    def upd(r):
        return r["statistics"]["updates"]["latency"]["update"]["p50_ms"]

    def hot(r):
        t = r["counters"]["updates"].get("table")
        return None if not t else t["n_tup_hot_upd"] / max(1, t["n_tup_upd"])

    pairs = {"P0": "M0", "PA": "MA", "PB": "MB", "M0": "P0", "MA": "PA", "MB": "PB"}

    def table(exclude):
        keep = lambda rs: [r for r in rs if not (exclude and r["run"]["order"] in WINDOW)]  # noqa: E731
        lines = ["| dataset | strat | n (window) | Q1 P50 | Q1 P99 | Q2 P50 | Q2 P99 | index MB | build s | upd P50 | upd ratio | HOT | flip Q1/Q2 |",
                 "|---|---|---|---|---|---|---|---|---|---|---|---|---|"]
        for k in sorted({k for k, _ in runs}):
            ds = f"{k[0] // 1000}k s{k[1]} d{k[2]}"
            for s in ("P0", "PA", "PB", "PC", "M0", "MA", "MB"):
                rs_all = runs.get((k, s), [])
                rs = keep(rs_all)
                if not rs_all:
                    continue
                nwin = sum(1 for r in rs_all if r["run"]["order"] in WINDOW)
                if not rs:
                    lines.append(f"| {ds} | {s} | 0 ({nwin}) | " + " | ".join(["–"] * 10) + " |")
                    continue
                base = keep(runs[(k, "P0" if s.startswith("P") else "M0")])
                bu, su = med([upd(r) for r in base]), med([upd(r) for r in rs])
                iname = f"{rs[0]['target']}__{s.lower()}"
                isz = med([r["storage_after_index"]["indexes"][iname] for r in rs if iname in r["storage_after_index"]["indexes"]])
                bld = med([r["index_build"]["build_s"] for r in rs if r["index_build"].get("build_s") is not None])
                flips = []
                if s in pairs:
                    other = {r["run"]["rep"]: r for r in keep(runs[(k, pairs[s])])}
                    for kind in ("q1", "q2"):
                        w = {q(r, kind, "p50_ms") < q(other[r["run"]["rep"]], kind, "p50_ms")
                             for r in rs if r["run"]["rep"] in other}
                        flips.append("FLIP" if len(w) > 1 else "·")
                p99 = lambda kind: None if s in ("P0", "M0") else med([x for x in (q(r, kind, "p99_ms") for r in rs) if x is not None])  # noqa: E731
                h = med([hot(r) for r in rs]) if s.startswith("P") else None
                ratio = (su / bu) if (s not in ("P0", "M0") and bu) else None
                lines.append(f"| {ds} | {s} | {len(rs)} ({0 if exclude else nwin}) | {fmt(med([q(r, 'q1', 'p50_ms') for r in rs]))} | "
                             f"{fmt(p99('q1'))} | {fmt(med([q(r, 'q2', 'p50_ms') for r in rs]))} | {fmt(p99('q2'))} | "
                             f"{fmt(isz / 2 ** 20 if isz else None, 2)} | {fmt(bld, 2)} | {fmt(su)} | {fmt(ratio, 2)} | {fmt(h, 2)} | "
                             f"{'/'.join(flips)} |")
        return lines

    head = ["# E2 tables: all accepted runs vs excluding the window (plan orders 29–79)\n",
            "Medians over repetitions; latencies in ms. n (window) = runs used (of which in the window). "
            "Baseline P99 unavailable (200 queries per kind). Update ratio = median update P50 with the index ÷ "
            "median update P50 of the same engine's baseline on the same dataset, using the same run set. "
            "HOT = share of HOT updates (PostgreSQL). Flip = the faster engine by query P50 differs between "
            "repetitions of the same pair. No interpretation.\n"]
    out = head + ["## A. All accepted runs (primary; window runs flagged in n)\n"] + table(False) + \
        ["\n## B. Excluding window runs (sensitivity)\n"] + table(True)
    # window effect on queries and updates: in-window vs out-of-window medians per (dataset, strategy)
    out += ["\n## C. Window runs vs other runs of the same dataset and strategy\n",
            "Ratio = median of window runs ÷ median of the other runs (only where both exist).\n",
            "| dataset | strat | n win / other | upd P50 ratio | Q1 P50 ratio | Q2 P50 ratio |", "|---|---|---|---|---|---|"]
    qr, ur = [], []
    for (k, s), rs in sorted(runs.items()):
        w = [r for r in rs if r["run"]["order"] in WINDOW]
        o = [r for r in rs if r["run"]["order"] not in WINDOW]
        if not w or not o:
            continue
        a = med([upd(r) for r in w]) / med([upd(r) for r in o])
        b = med([q(r, "q1", "p50_ms") for r in w]) / med([q(r, "q1", "p50_ms") for r in o])
        c = med([q(r, "q2", "p50_ms") for r in w]) / med([q(r, "q2", "p50_ms") for r in o])
        ur.append(a)
        qr += [b, c]
        out.append(f"| {k[0] // 1000}k s{k[1]} d{k[2]} | {s} | {len(w)} / {len(o)} | {a:.2f} | {b:.2f} | {c:.2f} |")
    out.append(f"\nAcross rows: update P50 ratio median {S.median(ur):.2f} (range {min(ur):.2f}–{max(ur):.2f}); "
               f"query P50 ratio median {S.median(qr):.2f} (range {min(qr):.2f}–{max(qr):.2f}).")
    (OUT / "e2_tables_all_vs_excl_window.md").write_text("\n".join(out) + "\n")
    return {"accepted": len(allr), "window_runs": sum(1 for r in allr if r["run"]["order"] in WINDOW),
            "upd_ratio_median": S.median(ur), "query_ratio_median": S.median(qr),
            "query_ratio_range": (min(qr), max(qr))}


# ============================================================ E1 time-clustered update episodes
def e1():
    rs = []
    for f in glob.glob(str(ROOT / "results/e1/raw/*/run.json")):
        r = json.load(open(f))
        if r.get("status") != "accepted":
            continue
        u = r["statistics"]["latency"].get("update")
        if not u:
            continue
        rs.append((r["started_at"], r["engine"], r["workload"], r["dataset"]["name"], u["p50_ms"], r["run_id"]))
    rs.sort()
    typ = {e: S.median([x[4] for x in rs if x[1] == e]) for e in ("postgres", "mongo")}
    flags = [x[4] > 1.35 * typ[x[1]] for x in rs]
    clusters, cur = [], []
    for x, fl in zip(rs, flags):
        if fl:
            cur.append(x)
        elif cur:
            clusters.append(cur)
            cur = []
    if cur:
        clusters.append(cur)
    lines = ["# E1 check: time-clustered update-latency elevation (observation only)\n",
             f"Accepted E1 runs with updates (workloads A and B): {len(rs)}. Typical update P50 (median of all such runs): "
             f"PostgreSQL {typ['postgres']:.3f} ms, MongoDB {typ['mongo']:.3f} ms. Elevated = update P50 > 1.35 × the engine's typical value "
             f"(same threshold as the E2 check). Runs are in start-time order; a cluster is a run of consecutive elevated runs.\n",
             f"Elevated runs: {sum(flags)} of {len(rs)}; clusters: {len(clusters)}.\n",
             "| cluster | first start | last start | runs | engines | update P50 range (ms) |", "|---|---|---|---|---|---|"]
    for i, c in enumerate(clusters, 1):
        lines.append(f"| {i} | {c[0][0]} | {c[-1][0]} | {len(c)} | {sorted({x[1] for x in c})} | "
                     f"{min(x[4] for x in c):.2f}–{max(x[4] for x in c):.2f} |")
    lines += ["\n## All runs (start time, engine, workload, dataset, update P50 ms, elevated)\n",
              "| start | engine | wl | dataset | upd P50 | elevated |", "|---|---|---|---|---|---|"]
    for x, fl in zip(rs, flags):
        lines.append(f"| {x[0]} | {x[1]} | {x[2]} | {x[3]} | {x[4]:.3f} | {'**yes**' if fl else ''} |")
    (OUT / "e1_update_clusters.md").write_text("\n".join(lines) + "\n")
    return {"runs": len(rs), "elevated": sum(flags), "clusters": [(c[0][0], c[-1][0], len(c)) for c in clusters],
            "typ": typ}


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    which = sys.argv[3:] or ["e3", "e2", "e1"]
    res = {w: globals()[w]() for w in which}
    print(json.dumps(res, indent=1, default=str))
