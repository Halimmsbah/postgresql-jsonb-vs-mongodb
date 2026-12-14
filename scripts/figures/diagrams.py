"""F-a (testbed and run procedure) and F-b (document structure, depth 1 vs depth 5).

Schematics only: every label is taken from Section III (testbed, configuration, run procedures)
and from bench/generator/builder.py (document layout). No measured values.

    .venv/bin/python scripts/figures/diagrams.py
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from style import COL1, COL2, MG, PG, plt, save  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

Q_COL, U_COL = "#CCE5F5", "#F9D9C3"     # query fields (category, region) / updated fields (status, counter)


def box(ax, x, y, w, h, text="", fc="white", ec="0.3", lw=0.6, fs=6.5, ha="center", va="center", bold=False,
        tx=None, ty=None, r=0.012):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw))
    if text:
        ax.text(tx if tx is not None else x + w / 2, ty if ty is not None else y + h / 2, text, ha=ha, va=va,
                fontsize=fs, fontweight="bold" if bold else "normal", linespacing=1.15)


def arrow(ax, a, b, **kw):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=6, lw=0.6, color="0.25", **kw))


def fig_a():
    fig, ax = plt.subplots(figsize=(COL2, 3.3))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    # ---------------- testbed (left)
    box(ax, 0.0, 0.0, 0.40, 1.0, fc="0.97", ec="0.5")
    ax.text(0.2, 0.965, "Testbed (one host)", ha="center", va="center", fontsize=7, fontweight="bold")
    ax.text(0.2, 0.918, "Laptop: AMD Ryzen 5 5600H (12 logical CPUs), 16 GiB, Windows 11", ha="center", va="center", fontsize=5.0)
    box(ax, 0.02, 0.03, 0.36, 0.85, fc="white", ec="0.5")
    ax.text(0.2, 0.83, "WSL2: Ubuntu 24.04.5 LTS (about 6.70 GiB memory, 2 GiB swap)", ha="center", va="center", fontsize=5.0)
    box(ax, 0.04, 0.38, 0.32, 0.41, fc="0.95", ec="0.5")
    ax.text(0.2, 0.765, "Docker Engine 29.10.1 (no container limits)", ha="center", fontsize=5.6)
    box(ax, 0.055, 0.42, 0.14, 0.32, "PostgreSQL 19.0\n(JSONB)\n\nfsync, synchronous_\ncommit, full_page_\nwrites on\nshared_buffers 128 MB",
        fc="#E3F0F9", ec=PG, fs=5.4)
    box(ax, 0.205, 0.42, 0.14, 0.32, "MongoDB 8.0.18\n(BSON, WiredTiger)\n\nwrite concern\n{w: 1, j: true}\nWiredTiger cache\nabout 2.85 GiB",
        fc="#FBE6D8", ec=MG, fs=5.4)
    ax.text(0.2, 0.395, "only the engine under test runs", ha="center", fontsize=5.2, style="italic")
    box(ax, 0.04, 0.17, 0.32, 0.17, "Client: Python 3.12.3, one worker, closed loop\n"
        "psycopg 3.3.9 / PyMongo 4.20.2 via 127.0.0.1\nclient-observed latency per request", fc="white", fs=5.2)
    arrow(ax, (0.2, 0.34), (0.2, 0.38))
    box(ax, 0.04, 0.05, 0.32, 0.10, "Monitor (1 s): memory, swap, CPU, disk, containers;\n"
        "E2/E3 also: /proc/diskstats, WAL/journal counters", fc="white", fs=5.0)
    # ---------------- per-run procedure (right)
    ax.text(0.71, 0.975, "Per-run procedure", ha="center", va="center", fontsize=7, fontweight="bold")
    cols = [
        ("E1 (point reads/updates)", [
            "Verify environment", "Reload dataset", "Validate count,\nIDs, checksum",
            "Stabilize (VACUUM/\nCHECKPOINT; fsync)", "Warm-up\n(same ratio)", "Measured ops\n(N per workload)",
            "Post-run checks"]),
        ("E2 (secondary indexes)", [
            "Verify environment", "Reload + validate", "Drop sec. index;\nstabilize",
            "Timed index build", "Plan assertion\n(all 200 params)", "Query warm-up,\nmeasured Q1/Q2",
            "5,000 updates\nwith index"]),
        ("E3 (bulk insertion)", [
            "Verify environment", "Create table/coll.\n(+ PG-1/MG-1)", "Settle wait\n(continuation)",
            "Timed batches\n(100 or 1,000 docs)", "Validate IDs\nand content", "Record storage\nsizes",
            "Drop target"]),
    ]
    x0, cw, gap = 0.425, 0.175, 0.012
    for j, (title, steps) in enumerate(cols):
        x = x0 + j * (cw + gap)
        ax.text(x + cw / 2, 0.905, title, ha="center", fontsize=6.2, fontweight="bold")
        h, top = 0.095, 0.875
        for i, s in enumerate(steps):
            y = top - (i + 1) * (h + 0.027)
            timed = s.startswith(("Measured", "Timed", "Query warm-up", "5,000"))
            box(ax, x, y, cw, h, s, fc="#FFF4C2" if timed else "white", fs=5.4)
            if i:
                arrow(ax, (x + cw / 2, y + h + 0.027), (x + cw / 2, y + h))
    box(ax, 0.43, -0.005, 0.012, 0.018, fc="#FFF4C2")
    ax.text(0.447, 0.004, "contains the timed measurement", fontsize=5.2, va="center")
    for artist in ax.patches + ax.texts:   # the legend swatch sits just below y = 0; keep it unclipped
        artist.set_clip_on(False)
    save(fig, "fig_method_procedure")


def chips(ax, x, y, names, h=0.05, fs=5.6, pad=0.012, gap=0.012, right=1.0):
    """Draw one row of field chips; each box is sized from the rendered text, so chips never touch."""
    renderer = ax.figure.canvas.get_renderer()
    to_axes = ax.transData.inverted()
    for n in names:
        fc = Q_COL if n in ("category", "region") else U_COL if n in ("status", "counter") else \
            "0.88" if n.startswith("l") and n[1:2].isdigit() else "white"
        txt = ax.text(x + pad, y, n, ha="left", va="center", fontsize=fs, family="DejaVu Sans Mono", zorder=3)
        (x0, _), (x1, _) = to_axes.transform(txt.get_window_extent(renderer).get_points())
        w = (x1 - x0) + 2 * pad
        ax.add_patch(FancyBboxPatch((x, y - h / 2), w, h, boxstyle="round,pad=0,rounding_size=0.008",
                                    fc=fc, ec="0.55", lw=0.4, zorder=2))
        x += w + gap
    assert x - gap <= right - 0.008, f"chip row overflows its box: {x - gap:.3f} > {right - 0.008:.3f}"
    return x - gap


COMMON = ["name", "seq", "active", "tags[3]", "text"]
DEEP = ["category", "region", "score", "status", "counter"]


def fig_b():
    fig, ax = plt.subplots(figsize=(COL1, 2.55))
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    # depth 1
    ax.text(0.0, 0.975, "Depth 1 (1 object, 10 keys, 12 values)", fontsize=6.6, fontweight="bold", va="center")
    box(ax, 0.0, 0.775, 1.0, 0.165, ec="0.4")
    chips(ax, 0.015, 0.895, COMMON)
    chips(ax, 0.015, 0.82, DEEP)
    # depth 5: box k is inset by (k-1)*inset on the left and raised by (k-1)*rise at the bottom, so each
    # box's left and bottom edges lie visibly inside its parent; the right edge steps in by (k-1)*rinset.
    ax.text(0.0, 0.725, "Depth 5 (5 objects, 34 keys, 40 values)", fontsize=6.6, fontweight="bold", va="center")
    top, row, inset, bottom, rise, rinset = 0.69, 0.092, 0.035, 0.10, 0.02, 0.012
    for k in range(1, 6):
        y0 = top - (k - 1) * row
        x0 = (k - 1) * inset
        yb = bottom + (k - 1) * rise
        xr = 1.0 - (k - 1) * rinset
        box(ax, x0, yb, xr - x0, y0 - yb, fc="white" if k % 2 else "0.965", ec="0.4")
        ax.text(x0 + 0.006, y0 - 0.02, f"L{k}", fontsize=5.4, style="italic", color="0.35", va="center")
        names = COMMON + ([f"l{k + 1}:{{...}}"] if k < 5 else [])
        chips(ax, x0 + 0.05, y0 - 0.045, names, h=0.046, fs=5.3, right=xr)
    chips(ax, 4 * inset + 0.05, top - 4 * row - 0.1, DEEP, h=0.046, fs=5.3, right=1.0 - 4 * rinset)
    # legend
    for i, (fc, t) in enumerate(((Q_COL, "query fields (E2 indexes)"), (U_COL, "updated fields (E1, E2 updates)"))):
        x = 0.0 + i * 0.47
        ax.add_patch(FancyBboxPatch((x, 0.018), 0.035, 0.035, boxstyle="round,pad=0,rounding_size=0.006",
                                    fc=fc, ec="0.55", lw=0.4))
        ax.text(x + 0.045, 0.035, t, fontsize=5.8, va="center")
    save(fig, "fig_document_structure")


if __name__ == "__main__":
    fig_a()
    fig_b()
    print("ok")
