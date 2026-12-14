"""F-c, F-d (E2) and F-e (E3) from the raw run folders (read-only).

Values: medians over accepted repetitions (all runs; window runs included, as in Tables III-V);
error bars: min-max over repetitions. Inconclusive = the faster engine differs between repetitions
(E2: per PostgreSQL/MongoDB pair and query; E3: faster PostgreSQL method vs MongoDB).
Writes docs/paper/figures/fig_e2_query_latency.*, fig_e2_index_size_build.*, fig_e3_insertion_rate.*
and figure_values_e2e3.json.

    .venv/bin/python scripts/figures/e2e3_figures.py
"""
import collections
import glob
import json
import statistics as st
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from style import CFG, COL2, METHOD, OUT, ROOT, plt, save  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402

CODE = {"P0": "PG-0", "PA": "PG-1", "PB": "PG-2", "PC": "PG-GIN", "M0": "MG-0", "MA": "MG-1", "MB": "MG-2"}
PAIRS = (("PG-0", "MG-0"), ("PG-1", "MG-1"), ("PG-2", "MG-2"))
DATASETS = [(20000, 1, 1), (20000, 1, 5), (20000, 16, 1), (20000, 16, 5), (200000, 1, 1), (200000, 1, 5)]
DS_LABEL = {d: f"{d[0] // 1000}k, {d[1]} KiB, d{d[2]}" for d in DATASETS}
VAL = {}


def e2_load():
    runs = collections.defaultdict(dict)
    for f in glob.glob(str(ROOT / "results/e2/raw/*/run.json")):
        r = json.load(open(f))
        assert r["status"] == "accepted"
        u = r["run"]
        runs[((u.get("count", 20000), u["size_kb"], u["depth"]), CODE[u["strategy"]])][u["rep"]] = r
    assert sum(len(v) for v in runs.values()) == 182
    return runs


def e2_flips(runs, q):
    out = set()
    for ds in DATASETS:
        for pg, mg in PAIRS:
            a, b = runs[(ds, pg)], runs[(ds, mg)]
            w = {a[k]["statistics"]["queries"][q]["p50_ms"] < b[k]["statistics"]["queries"][q]["p50_ms"]
                 for k in a if k in b}
            if len(w) > 1:
                out |= {(ds, pg), (ds, mg)}
    return out


def bars(ax, groups, series, get, style, width=0.11, flips=(), log=True):
    n = len(series)
    for j, s in enumerate(series):
        for i, g in enumerate(groups):
            v = get(g, s)
            if v is None:
                continue
            m, lo, hi = v
            x = i + (j - (n - 1) / 2) * width
            ax.bar(x, m, width, color=style[s]["color"], hatch=style[s]["hatch"], edgecolor="0.25", lw=0.3, zorder=2)
            if hi > lo:
                ax.errorbar(x, m, yerr=[[m - lo], [hi - m]], color="black", lw=0.5, capsize=1.2, zorder=3)
            if (g, s) in flips:
                ax.text(x, hi * (1.12 if log else 1.02), "†", ha="center", va="bottom", fontsize=7)
    ax.set_xticks(range(len(groups)))
    if log:
        ax.set_yscale("log")
    ax.grid(axis="x", visible=False)


def fig_e2_query(runs):
    order = ["PG-0", "PG-1", "PG-2", "PG-GIN", "MG-0", "MG-1", "MG-2"]
    fig, axes = plt.subplots(2, 1, figsize=(COL2, 4.0), sharex=True)
    for ax, q, name in zip(axes, ("q1", "q2"), ("Q1 (category)", "Q2 (category + region)")):
        flips = e2_flips(runs, q)

        def get(ds, s):
            xs = [r["statistics"]["queries"][q]["p50_ms"] for r in runs[(ds, s)].values()]
            VAL.setdefault("e2_query_p50", {})[f"{DS_LABEL[ds]}|{q}|{s}"] = st.median(xs)
            return st.median(xs), min(xs), max(xs)
        bars(ax, DATASETS, order, get, CFG, flips=flips)
        VAL.setdefault("e2_flips", {})[q] = sorted(f"{DS_LABEL[d]}|{s}" for d, s in flips)
        ax.set_ylabel(f"{name}\nmedian P50 (ms)")
        ax.set_ylim(0.15, 600)
    axes[1].set_xticklabels([DS_LABEL[d] for d in DATASETS])
    h = [Patch(facecolor=CFG[s]["color"], hatch=CFG[s]["hatch"], edgecolor="0.25", lw=0.3, label=s) for s in order]
    fig.legend(handles=h, ncol=7, loc="upper center", bbox_to_anchor=(0.5, 1.03), frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.95))
    save(fig, "fig_e2_query_latency")


def fig_e2_index(runs):
    order = ["PG-1", "PG-2", "PG-GIN", "MG-1", "MG-2"]
    fig, axes = plt.subplots(1, 2, figsize=(COL2, 2.4))

    def size(ds, s):
        rs = runs[(ds, s)].values()
        xs = [r["storage_after_index"]["indexes"][f"{r['target']}__{r['strategy'].lower()}"] / 2 ** 20 for r in rs]
        VAL.setdefault("e2_index_mib", {})[f"{DS_LABEL[ds]}|{s}"] = st.median(xs)
        return st.median(xs), min(xs), max(xs)

    def build(ds, s):
        xs = [r["index_build"]["build_s"] for r in runs[(ds, s)].values()]
        VAL.setdefault("e2_build_s", {})[f"{DS_LABEL[ds]}|{s}"] = st.median(xs)
        return st.median(xs), min(xs), max(xs)
    bars(axes[0], DATASETS, order, size, CFG, width=0.15)
    bars(axes[1], DATASETS, order, build, CFG, width=0.15)
    axes[0].set_ylabel("Index size (MiB)")
    axes[1].set_ylabel("Build time (s), median")
    for ax in axes:
        ax.set_xticklabels([DS_LABEL[d].replace(", ", "\n", 1) for d in DATASETS], fontsize=6.5)
    h = [Patch(facecolor=CFG[s]["color"], hatch=CFG[s]["hatch"], edgecolor="0.25", lw=0.3, label=s) for s in order]
    fig.legend(handles=h, ncol=5, loc="upper center", bbox_to_anchor=(0.5, 1.06), frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.93))
    save(fig, "fig_e2_index_size_build")


def fig_e3():
    cell = collections.defaultdict(dict)
    for f in glob.glob(str(ROOT / "results/e3/raw/*/run.json")):
        r = json.load(open(f))
        if r["status"] != "accepted":
            continue
        u = r["run"]
        cell[(u["size_kb"], u["depth"], u["batch"], u["index"])].setdefault(u["method"], {})[u["rep"]] = \
            (r["statistics"]["docs_per_s"], u["n_docs"])
    assert sum(len(v) for c in cell.values() for v in c.values()) == 320
    combos = [(s, d) for s in (1, 4, 16) for d in (1, 3, 5)]
    methods = list(METHOD)
    fig, axes = plt.subplots(2, 2, figsize=(COL2, 4.4), sharey=True)
    for i, batch in enumerate((100, 1000)):
        for j, idx in enumerate(sorted({k[3] for k in cell}, key=lambda x: x != "none")):
            ax = axes[i][j]
            flips, labels = set(), []
            for c in combos:
                m = cell[(c[0], c[1], batch, idx)]
                n = {v[1] for meth in m.values() for v in meth.values()}
                assert len(n) == 1
                labels.append(f"d{c[1]}\n{n.pop() // 1000}k")
                w = set()
                for rep, (mg, _) in m.get("mongo_insert_many", {}).items():
                    pg = [m[x][rep][0] for x in ("pg_insert", "pg_copy") if rep in m.get(x, {})]
                    if pg:
                        w.add(max(pg) > mg)
                key = f"{c[0]}KiB d{c[1]} b{batch} {idx}"
                VAL.setdefault("e3_faster", {})[key] = ("inconclusive" if len(w) > 1 else
                                                        "n/a" if not w else ("PG" if w.pop() else "MG"))
                if VAL["e3_faster"][key] == "inconclusive":
                    flips.add((c, "mongo_insert_many"))

            def get(c, meth):
                reps = cell[(c[0], c[1], batch, idx)].get(meth, {})
                xs = [v[0] for v in reps.values()]
                VAL.setdefault("e3_docs_s", {})[f"{c[0]}KiB d{c[1]} b{batch} {idx}|{meth}"] = \
                    [st.median(xs) if xs else None, len(xs)]
                return (st.median(xs), min(xs), max(xs)) if xs else None
            bars(ax, combos, methods, get, METHOD, width=0.26, flips=flips)
            for k, c in enumerate(combos):
                nm = len(cell[(c[0], c[1], batch, idx)].get("mongo_insert_many", {}))
                if nm < 3:
                    ax.text(k + 0.26, 2300 if nm == 0 else 9000, "n/a" if nm == 0 else f"n={nm}",
                            ha="center", fontsize=5.5, rotation=90)
            ax.set_xticklabels(labels, fontsize=6.5)
            for k, sz in enumerate((1, 4, 16)):
                ax.text(3 * k + 1, 110000, f"{sz} KiB", ha="center", va="center", fontsize=7)
            ax.set_title(f"Batch {batch:,}, index: {'none' if idx == 'none' else 'PG-1 / MG-1'}")
            ax.set_ylim(2000, 160000)
            for b in (2.5, 5.5):
                ax.axvline(b, color="0.7", lw=0.5)
        axes[i][0].set_ylabel("Insertion rate\n(documents/s, median)")
    h = [Patch(facecolor=METHOD[m]["color"], edgecolor="0.25", lw=0.3, label=METHOD[m]["label"]) for m in methods]
    fig.legend(handles=h, ncol=3, loc="upper center", bbox_to_anchor=(0.5, 1.02), frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.96))
    save(fig, "fig_e3_insertion_rate")


if __name__ == "__main__":
    r = e2_load()
    fig_e2_query(r)
    fig_e2_index(r)
    fig_e3()
    (OUT / "figure_values_e2e3.json").write_text(json.dumps(VAL, indent=1))
    print("ok")
