"""Build the results figures for Section 4 from the Kaggle logs.

Run from the repository root:
    python paper/figures/make_results_figs.py

Inputs (read only):
    results/defence-v2.log        G0 (ungated) and Defence v2 (cap) summary + 95% CI blocks
    results/defense-v1 (1).log    Defence v1 (quota) summary + 95% CI blocks
Outputs:
    paper/figures/results_fig1_tradeoff.png
    paper/figures/results_fig2_contamination.png
"""
import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(__file__).resolve().parent
LOG_V2 = ROOT / "results" / "defence-v2.log"
LOG_V1 = ROOT / "results" / "defense-v1 (1).log"

COLS = ["roc_LL", "adj_LL", "raw_LL", "raw_BWT", "contam_final", "contam_max",
        "persistence", "new_share", "update_s", "train_s"]
DATASETS = ("unsw_nb15", "wustl_iiot")
NAMES = {"unsw_nb15": "UNSW-NB15", "wustl_iiot": "WUSTL-IIoT"}

# Reference palette, categorical slots 1-3 (validated all-pairs, light mode).
BLUE, ORANGE, AQUA = "#2a78d6", "#eb6834", "#1baf7a"
INK, INK2, GRID = "#0b0b0b", "#52514e", "#e4e3df"


def strip(line):
    """Drop the Kaggle log prefix ('12.3s 45 ')."""
    return re.sub(r"^\S+s \d+ ", "", line.rstrip("\n"))


def parse(path):
    """Return {(dataset, condition): {metric: (mean, ci)}} from one log."""
    lines = [strip(l) for l in path.read_text(encoding="utf-8").splitlines()]
    means, cis = {}, {}
    ds, mode = None, None
    for l in lines:
        m = re.match(r"=== (\w+) \(\w+\)$", l)
        if m:
            ds, mode = m.group(1), "mean"
            continue
        if l.startswith("95% CI half-widths"):
            mode, ds = "ci", None
            continue
        if mode == "mean" and ds:
            m = re.match(r"(G\d+__\w+)\s+15\s+(.*)$", l)
            if m:
                vals = [float(v) for v in re.findall(r"(-?\d+\.\d+) ±", m.group(2))]
                means[(ds, m.group(1))] = dict(zip(COLS, vals))
            elif l.strip() == "" and means:
                pass
        elif mode == "ci":
            parts = l.split()
            if not parts:
                if cis:
                    mode = None
                continue
            if parts[0] in DATASETS:
                ds, parts = parts[0], parts[1:]
            if ds and parts and parts[0].startswith("G") and "__" in parts[0]:
                cis[(ds, parts[0])] = dict(zip(COLS, map(float, parts[1:])))
    return {k: {c: (means[k][c], cis.get(k, {}).get(c, 0.0)) for c in COLS} for k in means}


def style(ax):
    ax.grid(True, color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    for s in ("top", "right"):
        ax.spines[s].set_visible(False)
    for s in ("left", "bottom"):
        ax.spines[s].set_color(INK2)
        ax.spines[s].set_linewidth(0.6)
    ax.tick_params(colors=INK2, labelsize=8, width=0.6)


def fig_tradeoff(v2):
    """New-task share vs lifelong ROC-AUC, published (P) vs plasticity fix (F)."""
    fig, ax = plt.subplots(figsize=(5.2, 3.4), dpi=300)
    style(ax)
    for ds, col in (("wustl_iiot", BLUE), ("unsw_nb15", ORANGE)):
        pts = [v2[(ds, f"G0__{c}_clean")] for c in ("P", "F")]
        xs = [p["new_share"][0] for p in pts]
        ys = [p["roc_LL"][0] for p in pts]
        ax.annotate("", xy=(xs[1], ys[1]), xytext=(xs[0], ys[0]),
                    arrowprops=dict(arrowstyle="-|>", color=col, lw=1.2,
                                    shrinkA=6, shrinkB=6, mutation_scale=9))
        for p, x, y, mk in zip(pts, xs, ys, ("o", "s")):
            ax.errorbar(x, y, xerr=p["new_share"][1], yerr=p["roc_LL"][1], fmt=mk,
                        ms=6.5, color=col, mec="white", mew=1.2, elinewidth=1.0,
                        capsize=0, zorder=3)
        ax.text(xs[1] + pts[1]["new_share"][1] + 0.003, ys[1], NAMES[ds], color=INK, fontsize=8,
                va="center", ha="left")
    # Marker legend (shape = memory), drawn in neutral ink.
    h = [plt.Line2D([], [], ls="", marker=m, ms=6, color=INK2, label=l)
         for m, l in (("o", "Published memory"), ("s", "Plasticity fix (50%)"))]
    ax.legend(handles=h, loc="lower left", fontsize=7.5, frameon=False)
    ax.set_xlabel("New-task share of memory after each update", fontsize=8.5, color=INK)
    ax.set_ylabel("Lifelong ROC-AUC (clean)", fontsize=8.5, color=INK)
    ax.set_xlim(0, 0.14)
    ax.axvline(0.05, color=INK2, lw=0.7, ls=(0, (3, 3)))
    ax.text(0.051, ax.get_ylim()[1], "5% threshold (H1)", fontsize=7, color=INK2,
            va="top", ha="left")
    fig.tight_layout()
    fig.savefig(OUT / "results_fig1_tradeoff.png", facecolor="white")
    plt.close(fig)


CONDS = [("F_late_quiet_r5_a75", r"Quiet late, $\rho$=5%"),
         ("F_late_quiet_r10_a75", r"Quiet late, $\rho$=10%"),
         ("P_boot_r5", r"First task, $\rho$=5%"),
         ("P_boot_r10", r"First task, $\rho$=10%"),
         ("P_bootpre_r5", r"+ preprocessing, $\rho$=5%"),
         ("P_bootpre_r10", r"+ preprocessing, $\rho$=10%")]


def fig_contamination(v1, v2):
    """Final contamination per attack: no gates, both gates with quota, with cap."""
    series = [("No gates (G0)", BLUE, "o", v2, "G0"),
              ("Both gates, quota", ORANGE, "D", v1, "G12"),
              ("Both gates, cap", AQUA, "^", v2, "G12")]
    fig, axes = plt.subplots(1, 2, figsize=(6.6, 3.0), dpi=300, sharey=True)
    ypos = list(range(len(CONDS)))[::-1]
    for ax, ds in zip(axes, DATASETS):
        style(ax)
        ax.grid(axis="y", visible=False)
        for k, (label, col, mk, src, g) in enumerate(series):
            off = (1 - k) * 0.22
            for (cond, _), y in zip(CONDS, ypos):
                m, ci = src[(ds, f"{g}__{cond}")]["contam_final"]
                ax.errorbar(m, y + off, xerr=ci, fmt=mk, ms=5.5, color=col, mec="white",
                            mew=0.9, elinewidth=1.0, capsize=0, zorder=3,
                            label=label if (cond == CONDS[0][0]) else None)
        ax.set_title(NAMES[ds], fontsize=9, color=INK, loc="left")
        ax.set_xlabel("Poison share of final memory", fontsize=8.5, color=INK)
        ax.set_xlim(left=-0.01 if ds == "wustl_iiot" else -0.03)
    axes[0].set_yticks(ypos)
    axes[0].set_yticklabels([c[1] for c in CONDS], fontsize=8, color=INK)
    h = [plt.Line2D([], [], ls="", marker=mk, ms=5.5, color=col, mec="white", mew=0.9,
                    label=label) for label, col, mk, _, _ in series]
    fig.legend(handles=h, loc="upper center", ncol=3, fontsize=7.5, frameon=False,
               bbox_to_anchor=(0.55, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.92))
    fig.savefig(OUT / "results_fig2_contamination.png", facecolor="white")
    plt.close(fig)


if __name__ == "__main__":
    v2, v1 = parse(LOG_V2), parse(LOG_V1)
    for name, d in (("v2", v2), ("v1", v1)):
        print(name, len(d), "cells parsed;",
              sum(1 for k in d if d[k]["roc_LL"][1] > 0), "with CIs")
    fig_tradeoff(v2)
    fig_contamination(v1, v2)
    print("written:", *sorted(p.name for p in OUT.glob("results_fig*.png")))
