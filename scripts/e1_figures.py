"""E1 publication figures from the raw run folders (numerical source of truth).

Reads results/e1/raw/*/run.json (read-only) and writes only to results/e1/figures/:
  fig1..fig6 (PDF + 600 dpi PNG), figure_data_runs.csv, figure_data_cells.csv, figure_values.json.
Every plotted value is recorded in figure_values.json for validation.

    .venv/bin/python scripts/e1_figures.py
"""
from __future__ import annotations

import csv
import json
import statistics as st
from collections import defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.patches import Patch  # noqa: E402
from matplotlib.ticker import FuncFormatter, NullFormatter  # noqa: E402

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "results/e1/raw"
OUT = ROOT / "results/e1/figures"
SIZES, DEPTHS, WORKLOADS, ENGINES = (1, 4, 16), (1, 3, 5), ("C", "B", "A"), ("postgres", "mongo")
WL_NAME = {"C": "Workload C (read-only, 100/0)", "B": "Workload B (read-mostly, 95/5)",
           "A": "Workload A (update-heavy, 50/50)"}
ENG_NAME = {"postgres": "PostgreSQL 19 (JSONB)", "mongo": "MongoDB 8.0"}
# Okabe-Ito, colour-blind safe; markers keep engines distinguishable in greyscale
COLOR = {"postgres": "#0072B2", "mongo": "#D55E00"}
MARK = {"postgres": "o", "mongo": "s"}
DEPTH_LS = {1: "-", 3: "--", 5: ":"}
SIZE_LS = {1: "-", 4: "--", 16: ":"}
REP_MARK = {1: "o", 2: "^", 3: "D"}
PCTS = ("p50_ms", "p95_ms", "p99_ms")
COL1, COL2 = 3.5, 7.16       # IEEE single / double column width (in)

plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "axes.linewidth": 0.6, "grid.linewidth": 0.4, "grid.alpha": 0.4,
    "lines.linewidth": 1.0, "lines.markersize": 4, "errorbar.capsize": 2, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.grid": True,
})
VALUES: dict = {}


def load():
    runs = []
    for d in sorted(RAW.iterdir()):
        if d.name.startswith("."):
            continue
        r = json.loads((d / "run.json").read_text())
        s, lat = r["statistics"], r["statistics"]["latency"]
        row = {"run_id": r["run_id"], "size_kb": r["dataset"]["size_kb"], "depth": r["dataset"]["depth"],
               "workload": r["workload"], "rep": r["rep"], "engine": r["engine"], "status": r["status"],
               "throughput_ops_s": s["throughput_ops_s"],
               "pg_autovacuum_overlap": (r["physical_summary"]["autovacuum"]["overlapped_measurement"]
                                         if r["engine"] == "postgres" else None)}
        for g in ("read", "update"):
            for p in PCTS:
                row[f"{g}_{p}"] = lat[g][p] if g in lat and isinstance(lat[g].get(p), (int, float)) else None
        runs.append(row)
    assert len(runs) == 162 and all(x["status"] == "accepted" for x in runs)
    return runs


def by_cell(runs):
    c = defaultdict(dict)
    for x in runs:
        c[(x["size_kb"], x["depth"], x["workload"], x["engine"])][x["rep"]] = x
    assert len(c) == 54 and all(sorted(v) == [1, 2, 3] for v in c.values())
    return c


def triple(c, key, field):
    return [c[key][i][field] for i in (1, 2, 3)]


def med(c, key, field):
    return st.median(triple(c, key, field))


def inconsistent_cells(c):
    out = []
    for s in SIZES:
        for d in DEPTHS:
            for w in WORKLOADS:
                pr = [c[(s, d, w, "postgres")][i]["throughput_ops_s"] / c[(s, d, w, "mongo")][i]["throughput_ops_s"]
                      for i in (1, 2, 3)]
                if not (all(x > 1 for x in pr) or all(x < 1 for x in pr)):
                    out.append((s, d, w))
    return out


def save(fig, name):
    for ext, kw in (("pdf", {}), ("png", {"dpi": 600})):
        fig.savefig(OUT / f"{name}.{ext}", **kw)
    plt.close(fig)


def engine_legend(extra=()):
    h = [Line2D([], [], color=COLOR[e], marker=MARK[e], ls="none", label=ENG_NAME[e]) for e in ENGINES]
    return h + list(extra)


def fig_throughput_lines(c, xfactor, linefactor, name, xlabel):
    """Fig. 1 (x = size, line style = depth) and Fig. 2 (x = depth, line style = size)."""
    xs = SIZES if xfactor == "size" else DEPTHS
    ls_vals, ls_map = (DEPTHS, DEPTH_LS) if linefactor == "depth" else (SIZES, SIZE_LS)
    fig, axes = plt.subplots(1, 3, figsize=(COL2, 2.3), sharey=False)
    rec = {}
    for ax, w in zip(axes, WORKLOADS):
        for e in ENGINES:
            for lv in ls_vals:
                keys = [((x, lv) if xfactor == "size" else (lv, x)) for x in xs]
                keys = [(s, d, w, e) for s, d in keys]
                m = [med(c, k, "throughput_ops_s") for k in keys]
                lo = [m[i] - min(triple(c, k, "throughput_ops_s")) for i, k in enumerate(keys)]
                hi = [max(triple(c, k, "throughput_ops_s")) - m[i] for i, k in enumerate(keys)]
                off = {"postgres": -0.06, "mongo": 0.06}[e] * (1 if xfactor == "depth" else 0)
                xpos = [x + off for x in xs] if xfactor == "depth" else xs
                ax.errorbar(xpos, m, yerr=[lo, hi], color=COLOR[e], marker=MARK[e], ls=ls_map[lv],
                            markersize=3, elinewidth=0.6, mfc="white" if lv != ls_vals[0] else COLOR[e])
                rec[f"{w}|{e}|{linefactor}={lv}"] = {"x": list(xs), "median": m,
                                                     "min": [min(triple(c, k, "throughput_ops_s")) for k in keys],
                                                     "max": [max(triple(c, k, "throughput_ops_s")) for k in keys]}
        ax.set_title(WL_NAME[w])
        ax.set_xlabel(xlabel)
        if xfactor == "size":
            ax.set_xscale("log", base=2)
        ax.set_xticks(xs)
        ax.set_xticklabels([str(x) for x in xs])
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("Throughput (ops/s)")
    lab = "Depth" if linefactor == "depth" else "Size"
    unit = "" if linefactor == "depth" else " KiB"
    extra = [Line2D([], [], color="0.3", ls=ls_map[v], marker="o", markersize=3,
                    mfc="0.3" if v == ls_vals[0] else "white", label=f"{lab} {v}{unit}") for v in ls_vals]
    fig.legend(handles=engine_legend(extra), loc="lower center", ncol=5, bbox_to_anchor=(0.5, 0.0), frameon=False)
    fig.tight_layout(rect=(0, 0.08, 1, 1))
    VALUES[name] = rec
    save(fig, name)


def cell_axis(ax, w=None):
    pos, labels = [], []
    for i, s in enumerate(SIZES):
        for j, d in enumerate(DEPTHS):
            pos.append(i * 4 + j)
            labels.append(f"d{d}")
    ax.set_xticks(pos)
    ax.set_xticklabels(labels)
    for i, s in enumerate(SIZES):
        ax.text(i * 4 + 1, -0.22, f"{s} KiB", transform=ax.get_xaxis_transform(), ha="center", va="top", fontsize=7)
        if i:
            ax.axvline(i * 4 - 1, color="0.75", lw=0.5)
    ax.grid(axis="x", visible=False)
    ax.set_xlim(-0.7, 10.7)
    return pos


def fig_ratio(c, incons):
    fig, axes = plt.subplots(1, 3, figsize=(COL2, 2.4), sharey=True)
    rec = {}
    for ax, w in zip(axes, WORKLOADS):
        pos = cell_axis(ax)
        k = 0
        for s in SIZES:
            for d in DEPTHS:
                kp, km = (s, d, w, "postgres"), (s, d, w, "mongo")
                ratio = med(c, kp, "throughput_ops_s") / med(c, km, "throughput_ops_s")
                reps = [c[kp][i]["throughput_ops_s"] / c[km][i]["throughput_ops_s"] for i in (1, 2, 3)]
                bad = (s, d, w) in incons
                if bad:
                    ax.axvspan(pos[k] - 0.45, pos[k] + 0.45, color="#F0E442", alpha=0.45, lw=0, zorder=0)
                for i, rv in zip((1, 2, 3), reps):
                    ax.plot(pos[k], rv, marker=REP_MARK[i], color="0.45", mfc="none", markersize=3, ls="none", mew=0.6)
                ax.plot(pos[k], ratio, marker="_", color="black", markersize=9, mew=1.4, ls="none")
                rec[f"{s}|{d}|{w}"] = {"ratio_of_medians": ratio, "rep_ratios": reps, "inconsistent": bad}
                k += 1
        ax.axhline(1.0, color="black", lw=0.8, ls="--")
        ax.set_title(WL_NAME[w])
        ax.set_ylim(0.6, 1.9)
    axes[0].set_ylabel("PostgreSQL / MongoDB throughput")
    for ax in axes:
        ax.text(0.98, 0.02, "parity = 1.0", transform=ax.transAxes, ha="right", va="bottom", fontsize=6)
    h = [Line2D([], [], color="black", marker="_", markersize=9, mew=1.4, ls="none", label="Ratio of medians")]
    h += [Line2D([], [], color="0.45", marker=REP_MARK[i], mfc="none", ls="none", label=f"Rep. {i} ratio")
          for i in (1, 2, 3)]
    h += [plt.Rectangle((0, 0), 1, 1, color="#F0E442", alpha=0.45, label="Faster engine differs between reps.")]
    fig.legend(handles=h, loc="lower center", ncol=5, bbox_to_anchor=(0.5, 0.0), frameon=False)
    fig.tight_layout(rect=(0, 0.06, 1, 1))
    VALUES["fig3_throughput_ratio"] = rec
    save(fig, "fig3_throughput_ratio")


def fig_latency(c, group, workloads, name, log=False):
    fig, axes = plt.subplots(len(workloads), 3, figsize=(COL2, 1.75 * len(workloads) + 0.4), squeeze=False)
    rec = {}
    for r_i, w in enumerate(workloads):
        for p_i, p in enumerate(PCTS):
            ax = axes[r_i][p_i]
            pos = cell_axis(ax)
            for e in ENGINES:
                off = -0.18 if e == "postgres" else 0.18
                k = 0
                ms, los, his = [], [], []
                for s in SIZES:
                    for d in DEPTHS:
                        key = (s, d, w, e)
                        f = f"{group}_{p}"
                        m = med(c, key, f)
                        t = triple(c, key, f)
                        ms.append(m); los.append(min(t)); his.append(max(t))
                        k += 1
                ax.errorbar([x + off for x in pos], ms, yerr=[[m - lo for m, lo in zip(ms, los)],
                                                              [hi - m for m, hi in zip(ms, his)]],
                            color=COLOR[e], marker=MARK[e], ls="none", markersize=3, elinewidth=0.7)
                rec[f"{w}|{e}|{p}"] = {"cells": [f"{s}|{d}" for s in SIZES for d in DEPTHS], "median": ms,
                                       "min": los, "max": his}
            if log:
                ax.set_yscale("log")
                ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:g}"))
                ax.yaxis.set_minor_formatter(FuncFormatter(lambda v, _: f"{v:g}" if str(f"{v:g}")[0] in "1235" else ""))
            else:
                ax.set_ylim(bottom=0)
            ax.set_title(f"{WL_NAME[w].split(' (')[0]}: {group} {p.split('_')[0].upper()}")
            if p_i == 0:
                ax.set_ylabel("Latency (ms)" + (", log scale" if log else ""))
    fig.legend(handles=engine_legend(), loc="lower center", ncol=2, bbox_to_anchor=(0.5, -0.04), frameon=False)
    fig.tight_layout(rect=(0, 0.04, 1, 1), h_pad=1.6)
    VALUES[name] = rec
    save(fig, name)


def fig_variability(c, incons):
    fig, axes = plt.subplots(1, 3, figsize=(COL2, 2.5), sharey=False)
    rec = {}
    for ax, s in zip(axes, SIZES):
        for j, d in enumerate(DEPTHS):
            bad = (s, d, "A") in incons
            if bad:
                ax.axvspan(j - 0.45, j + 0.45, color="#F0E442", alpha=0.45, lw=0, zorder=0)
            for e in ENGINES:
                key = (s, d, "A", e)
                off = -0.15 if e == "postgres" else 0.15
                t = triple(c, key, "throughput_ops_s")
                for i, v in zip((1, 2, 3), t):
                    ov = e == "postgres" and c[key][i]["pg_autovacuum_overlap"]
                    ax.plot(j + off + (i - 2) * 0.06, v, marker=REP_MARK[i], color=COLOR[e], ls="none",
                            mfc=COLOR[e] if not ov else "white", markersize=3.5, mew=0.8)
                m = st.median(t)
                ax.plot([j + off - 0.11, j + off + 0.11], [m, m], color=COLOR[e], lw=1.2)
                rec[f"{s}|{d}|{e}"] = {"reps": t, "median": m,
                                       "pg_autovacuum_overlap": [c[key][i]["pg_autovacuum_overlap"] for i in (1, 2, 3)]
                                       if e == "postgres" else None, "inconsistent": bad}
        ax.set_xticks(range(3))
        ax.set_xticklabels([f"Depth {d}" for d in DEPTHS])
        ax.grid(axis="x", visible=False)
        ax.set_title(f"Workload A, {s} KiB")
        ax.set_ylim(bottom=0)
    axes[0].set_ylabel("Throughput (ops/s)")
    h = [Patch(color=COLOR[e], label=ENG_NAME[e] + (" (left)" if e == "postgres" else " (right)")) for e in ENGINES]
    h += [Line2D([], [], color="0.3", marker=REP_MARK[i], ls="none", label=f"Rep. {i}") for i in (1, 2, 3)]
    h += [Line2D([], [], color="0.3", lw=1.2, label="Median"),
          Line2D([], [], color=COLOR["postgres"], marker="o", mfc="white", ls="none", label="PG autovacuum overlap"),
          plt.Rectangle((0, 0), 1, 1, color="#F0E442", alpha=0.45, label="Faster engine differs between reps.")]
    fig.legend(handles=h, loc="lower center", ncol=4, bbox_to_anchor=(0.5, 0.0), frameon=False)
    fig.tight_layout(rect=(0, 0.14, 1, 1))
    VALUES["fig6_workload_a_variability"] = rec
    save(fig, "fig6_workload_a_variability")


def write_data(runs, c, incons):
    fields = list(runs[0])
    with (OUT / "figure_data_runs.csv").open("w", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=fields)
        wr.writeheader()
        wr.writerows(sorted(runs, key=lambda x: (x["workload"], x["size_kb"], x["depth"], x["engine"], x["rep"])))
    cols = ["size_kb", "depth", "workload", "engine", "throughput_median", "throughput_min", "throughput_max"]
    for g in ("read", "update"):
        for p in PCTS:
            cols += [f"{g}_{p}_median", f"{g}_{p}_min", f"{g}_{p}_max"]
    cols += ["pg_mongo_ratio_of_medians", "faster_engine_differs_between_reps"]
    with (OUT / "figure_data_cells.csv").open("w", newline="") as f:
        wr = csv.writer(f)
        wr.writerow(cols)
        for w in WORKLOADS:
            for s in SIZES:
                for d in DEPTHS:
                    ratio = med(c, (s, d, w, "postgres"), "throughput_ops_s") / med(c, (s, d, w, "mongo"), "throughput_ops_s")
                    for e in ENGINES:
                        k = (s, d, w, e)
                        row = [s, d, w, e]
                        for fld in ["throughput_ops_s"] + [f"{g}_{p}" for g in ("read", "update") for p in PCTS]:
                            t = triple(c, k, fld)
                            row += ["", "", ""] if None in t else [st.median(t), min(t), max(t)]
                        wr.writerow(row + [ratio, (s, d, w) in incons])


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    runs = load()
    c = by_cell(runs)
    incons = inconsistent_cells(c)
    fig_throughput_lines(c, "size", "depth", "fig1_throughput_by_size", "Document size (KiB)")
    fig_throughput_lines(c, "depth", "size", "fig2_throughput_by_depth", "Nesting depth")
    fig_ratio(c, incons)
    fig_latency(c, "read", WORKLOADS, "fig4_read_latency")
    fig_latency(c, "update", ("B", "A"), "fig5_update_latency", log=True)
    fig_variability(c, incons)
    write_data(runs, c, incons)
    VALUES["inconsistent_cells"] = [list(x) for x in incons]
    (OUT / "figure_values.json").write_text(json.dumps(VALUES, indent=1) + "\n")
    print("inconsistent cells:", incons)


if __name__ == "__main__":
    main()
