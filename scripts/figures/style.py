"""Shared figure style for the conference-paper figures (same as scripts/e1_figures.py)."""
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs/paper/figures"
COL1, COL2 = 8.8 / 2.54, 18.0 / 2.54          # single / full width (in) for A4 IEEE two-column
PG, MG = "#0072B2", "#D55E00"                   # Okabe-Ito, as in the E1 figures
# E2 configurations: PostgreSQL in blue/green, MongoDB in orange; baselines hatched
CFG = {
    "PG-0": dict(color="#A6CEE3", hatch="////"), "PG-1": dict(color="#56B4E9", hatch=""),
    "PG-2": dict(color=PG, hatch=""), "PG-GIN": dict(color="#009E73", hatch="...."),
    "MG-0": dict(color="#FDD0A2", hatch="\\\\\\\\"), "MG-1": dict(color="#E69F00", hatch=""),
    "MG-2": dict(color=MG, hatch=""),
}
METHOD = {"pg_insert": dict(color="#56B4E9", hatch="", label="PG INSERT"),
          "pg_copy": dict(color=PG, hatch="", label="PG COPY"),
          "mongo_insert_many": dict(color=MG, hatch="", label="MongoDB insert_many")}
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral", "DejaVu Serif"], "mathtext.fontset": "stix",
    "font.size": 8, "axes.titlesize": 8, "axes.labelsize": 8, "xtick.labelsize": 7, "ytick.labelsize": 7,
    "legend.fontsize": 7, "axes.linewidth": 0.6, "grid.linewidth": 0.4, "grid.alpha": 0.4,
    "lines.linewidth": 1.0, "lines.markersize": 4, "errorbar.capsize": 1.5, "savefig.bbox": "tight",
    "savefig.pad_inches": 0.02, "pdf.fonttype": 42, "ps.fonttype": 42, "axes.grid": True,
    "hatch.linewidth": 0.4,
})


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.pdf")
    fig.savefig(OUT / f"{name}.png", dpi=300)
    plt.close(fig)
