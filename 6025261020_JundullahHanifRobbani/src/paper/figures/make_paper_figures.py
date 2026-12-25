#!/usr/bin/env python3
"""Draw the three data figures of the paper as PDF files next to this script.

  fig_statusquo.pdf      Fig. 2. Stock VPA path: allocated CPU and VPA target of services A and B over time, for
                         run 1 of InPlace (a) and of InPlaceOrRecreate (b).
                         Input: data/inplace_r1 and data/iporrecreate_r1 (arbiter.csv, loadgen.log).
  fig_index_goodput.pdf  Fig. 3. Goodput against three allocation measures over the 14 scenario-rule cells.
                         Input: e1b/eda/index_explain.csv and index_explain_corr.csv (explain_indices.py).
  fig_step.pdf           Fig. 4. Steady within-SLO share against headroom, one marker per run and tenant.
                         Input: e1b/eda/recovery.csv (eda_recovery.py) and, for the validation runs,
                         the steady-window rows of e1b/summary_val_tenants.csv (analyze_val.py).
All plotted values are measurements or are computed from measurements. No model prediction is plotted.

Style: serif font (STIX General, bundled with matplotlib) at 10 pt, the size of the paper's body text, fonts
embedded as TrueType (pdf.fonttype 42, so no Type 3 fonts), no titles inside the plots (the captions carry them),
Okabe-Ito colours together with distinct markers or line styles so that every figure can be read in grayscale.
Figs. 2 and 4 are 3.5 in wide (one column) and Fig. 3 is 7.16 in wide (two columns). The files are saved at exactly
these widths, without cropping, so that the paper includes them at scale 1 and the text keeps its size in print.

The input paths are resolved relative to this file. CPU is plotted in cores in Fig. 2.
Usage (from the repository root): python paper/figures/make_paper_figures.py
"""
import os
import numpy as np, pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

HERE = os.path.dirname(os.path.abspath(__file__))  # folder of this script; the PDF files are written here
E1B = os.path.join(HERE, "..", "..", "e1b")        # rule comparison: derived tables
E1 = os.path.join(HERE, "..", "..", "data")        # stock VPA path: run logs
W = 3.5   # IEEE column width, inches
FS = 10   # size (pt) of every text in the figures; the body text of the paper is 10 pt
# Colour (Okabe-Ito palette, colour-blind safe) and marker of each tenant. The markers identify the tenants in
# grayscale.
TEN = {"a": ("#0072B2", "o"), "b": ("#D55E00", "s"), "c": ("#009E73", "^")}
# Common style of all figures: font, one font size for all text, line widths (pt), inward ticks, light grid, no
# legend frame, TrueType font embedding, 300 dpi.
plt.rcParams.update({
    "font.family": "serif", "font.serif": ["STIXGeneral"],
    "mathtext.fontset": "stix", "font.size": FS, "axes.labelsize": FS, "xtick.labelsize": FS, "ytick.labelsize": FS,
    "legend.fontsize": FS, "axes.linewidth": 0.6, "xtick.major.width": 0.6, "ytick.major.width": 0.6,
    "xtick.direction": "in", "ytick.direction": "in", "lines.linewidth": 1.0, "axes.grid": True,
    "grid.color": "0.85", "grid.linewidth": 0.4, "grid.linestyle": "-", "legend.frameon": False,
    "pdf.fonttype": 42, "ps.fonttype": 42, "savefig.dpi": 300, "figure.facecolor": "white",
})


def save(fig, name):
    """Write a figure to <name>.pdf in the folder of this script and close it.

    fig:  matplotlib Figure.
    name: file name without extension.
    The page of the PDF has the size given to the figure (figsize). It is not cropped, so the width in the file is
    the width in the paper.
    """
    fig.savefig(os.path.join(HERE, f"{name}.pdf"))
    plt.close(fig)


def panel(ax, s):
    """Write a panel label such as "(a)" in the upper left corner of an axes.

    ax: matplotlib Axes.
    s:  label text.
    """
    ax.text(0.02, 0.97, s, transform=ax.transAxes, va="top", ha="left", fontsize=FS)


# Fig. 4 (fig_step.pdf): steady within-SLO share against headroom ---------------------------------------------------
# Open markers: every row of recovery.csv, that is, the cap-regime tenant-runs of calibration, Overload and Near
# capacity, including the stock-VPA arm. x is h_eff (settled allocation / fitted need) and y is w_steady (share over
# t = 600-780 s). Filled markers: the validation tenant-runs, with x = h_meas and y = within_slo of the steady window.
rec = pd.read_csv(os.path.join(E1B, "eda/recovery.csv"))          # comparison tenant-runs (open markers)
val = pd.read_csv(os.path.join(E1B, "summary_val_tenants.csv"))   # validation tenant-runs (filled markers)
val = val[val.window == "steady"]
# legend: one open marker per tenant, plus one filled marker that stands for the validation runs
h = [Line2D([], [], marker=mk, ls="", ms=4.5, mfc="none", mec=col, mew=0.8, label=f"tenant {t}")
     for t, (col, mk) in TEN.items()]
h += [Line2D([], [], marker="o", ls="", ms=4.5, mfc="0.3", mec="0.3", label="validation (filled)")]
# width and height in inches; the constrained layout keeps all labels inside the page of the figure
fig, a0 = plt.subplots(figsize=(W, 2.5), layout="constrained")
for t, (col, mk) in TEN.items():
    g = rec[rec.tenant == t]
    a0.scatter(g.h_eff, g.w_steady, s=18, marker=mk, facecolor="none", edgecolor=col, lw=0.8, zorder=3)
    g = val[val.tenant == t]
    a0.scatter(g.h_meas, g.within_slo, s=18, marker=mk, facecolor=col, edgecolor=col, lw=0.8, zorder=4)
a0.axvline(1.0, color="0.3", lw=0.6, ls="--")  # headroom 1: the allocation equals the fitted need
a0.set_xlabel(r"headroom $h$")
a0.set_ylabel("within-SLO share")
a0.set_ylim(-0.05, 1.12)  # the share lies in [0, 1]; the limits add a margin on both sides
a0.set_xlim(0.1, 1.35)    # range of headroom shown
a0.legend(handles=h, loc="center left", handletextpad=0.2, borderaxespad=0.3)
save(fig, "fig_step")

# Fig. 2 (fig_statusquo.pdf): stock VPA path (RQ1) ------------------------------------------------------------------
# EQ0, EQ1: start and end (s) of the shaded span, from B's demand step to the end of the high load. In this span
# both services demand 2 CPU.
# WARM: warm-up (s) between the start of the load generator and A's demand step, which is the zero of the time axis.
EQ0, EQ1, WARM = 180, 780, 60
# Legend name and colour of each service.
SVC = {"svc-a": ("A", "#0072B2"), "svc-b": ("B", "#D55E00")}


def e1load(run):
    """Read the arbiter log of one run of the stock VPA path and put it on a 5 s time grid.

    run: name of a run folder under data/, for example "inplace_r1".
    Returns (al, st), two pandas DataFrames with one row per tick and service. The tick is the time since A's
    demand step, rounded to 5 s.
    al: "applied", the largest applied CPU in the tick (m), and "target", the largest VPA target in the tick (m).
    st: "status", True when a sample of the tick has the resize status "Deferred".
    """
    # Start of the load generator (unix s): the last line of loadgen.log that begins with "START".
    start = [float(l.split()[1]) for l in open(os.path.join(E1, run, "loadgen.log")) if l.startswith("START")][-1]
    ar = pd.read_csv(os.path.join(E1, run, "arbiter.csv"))
    ar["tick"] = ((ar.t_unix - start - WARM) / 5).round() * 5
    al = ar.groupby(["tick", "svc"]).agg(applied=("applied_m", "max"), target=("desired_m", "max")).reset_index()
    st = ar.groupby(["tick", "svc"]).status.agg(lambda s: "Deferred" in set(s)).reset_index()
    return al, st


# two panels, one above the other, with a common time axis
fig, ax = plt.subplots(2, 1, figsize=(W, 4.3), sharex=True, layout="constrained")
grid = np.arange(-30, 801, 5)  # time grid: -30 to 800 s in steps of 5 s
for j, (run, lab) in enumerate((("inplace_r1", "(a)"), ("iporrecreate_r1", "(b)"))):
    al, st = e1load(run)
    for svc, (nm, col) in SVC.items():
        d = al[al.svc == svc].set_index("tick").reindex(grid)
        # Solid step line: allocated CPU, converted from m to cores. A tick without a sample is drawn as 0.
        ax[j].step(grid, d.applied.fillna(0) / 1000, where="post", color=col, lw=1.1, label=f"{nm} allocated")
        # Dotted line: VPA target (cores).
        ax[j].plot(grid, d.target / 1000, color=col, lw=0.8, ls=(0, (1.5, 1.2)), label=f"{nm} VPA target")
    # Short vertical marks at y = 3.3 show the ticks in which B's resize was Deferred.
    dd = st[(st.svc == "svc-b") & st.status & (st.tick >= -30) & (st.tick <= 800)]
    ax[j].scatter(dd.tick, np.full(len(dd), 3.3), marker="|", s=14, color="0.25", lw=0.6, label="B Deferred")
    ax[j].axvspan(EQ0, EQ1, color="0.93", lw=0, zorder=0)   # shaded span: both services demand 2 CPU
    ax[j].axhline(3.0, color="0.3", lw=0.6, ls="--")        # dashed line: the request budget of 3 CPU
    ax[j].set_ylim(0, 3.55)   # CPU axis (cores): up to just above the Deferred marks at 3.3
    ax[j].set_xlim(-30, 800)  # time axis (s): the range of the grid
    ax[j].set_ylabel("CPU (cores)")
    panel(ax[j], lab)
ax[1].set_xlabel("time since A's demand step (s)")
ax[1].set_xticks(np.arange(0, 801, 200))  # a tick every 200 s leaves room for the 10 pt labels
# One legend for both panels, below the figure, built from the entries of the upper panel, in two columns.
hh, ll = ax[0].get_legend_handles_labels()
fig.legend(hh, ll, loc="outside lower center", ncol=2, handlelength=1.6, columnspacing=1.0)
save(fig, "fig_statusquo")


# Fig. 3 (fig_index_goodput.pdf): goodput against allocation measures over the 14 scenario-rule cells --------------
# Data: e1b/eda/index_explain.csv, built by e1b/explain_indices.py. One row per cell (scenario, rule):
#   J_cpu   = Jain's index over the allocations a_i (raw CPU)
#   J_share = Jain's index over the granted fractions a_i / d_i
#   covered = share of all requests sent by tenants with headroom h_i >= 1 (uses no outcome data)
#   goodput = median goodput over the cell's runs at the 50 ms SLO
# Panels share the y axis (goodput). Spearman rho is printed in each panel; the paper's values come from
# e1b/eda/outcome_rank_corr.csv and index_explain_corr.csv.
ie = pd.read_csv(os.path.join(E1B, "eda/index_explain.csv"))
# Colour (Okabe-Ito) and marker of each scenario. Every scenario has its own marker, so the series can be told
# apart without colour.
SCN = {"Overload": ("#0072B2", "o"), "Near capacity": ("#D55E00", "s"),
       "Load 0.90": ("#009E73", "D"), "Load 1.00": ("#CC79A7", "^")}
# Column of index_explain.csv on the x axis of each panel, and its axis label.
# The labels are broken into two lines so that they fit under a panel at 10 pt.
PANELS = [("J_cpu", "Jain's index over CPU,\n" + r"$J(a_i)$"),
          ("J_share", "Jain's index over granted fractions,\n" + r"$J(a_i/d_i)$"),
          ("covered", "request share of tenants\n" + r"with $h_i\geq1$")]
# 7.16 in = IEEE two-column text width
fig, ax = plt.subplots(1, 3, figsize=(7.16, 2.9), sharey=True, layout="constrained")
for k, (col, xlabel) in enumerate(PANELS):
    for sc, (c, mk) in SCN.items():
        g = ie[ie.scenario == sc]
        ax[k].scatter(g[col], g.goodput, s=30, marker=mk, facecolor=c, edgecolor="white", lw=0.5, zorder=3, label=sc)
    # Spearman rho as printed in the paper: read from explain_indices.py's output, which rounds the allocation
    # measure to 3 decimals and ties goodput values in steps of 0.01 before ranking (the tie rule of the paper's
    # Design and Analysis section). Recomputing it here without those ties gives slightly different values
    # (-0.53, -0.03, 0.79), so the figure uses the same file.
    iec = pd.read_csv(os.path.join(E1B, "eda/index_explain_corr.csv"))
    rho = float(iec[(iec.allocation == col) & (iec.outcome == "goodput")].spearman.iloc[0])
    # mathtext renders a true minus sign for negative rho
    ax[k].text(0.03, 0.97, f"({'abc'[k]})  " + rf"$\rho = {rho:.2f}$", transform=ax[k].transAxes,
               va="top", ha="left", fontsize=FS)
    ax[k].set_xlabel(xlabel)
    print(f"fig_index_goodput panel {'abc'[k]}: spearman rho = {rho:.2f}")
ax[2].plot([0, 1], [0, 1], color="0.4", lw=0.6, ls="--", zorder=1)   # the line y = x: goodput equal to the x value
ax[0].set_ylabel("goodput")
ax[0].set_ylim(-0.05, 1.08)  # goodput lies in [0, 1]; the limits add a margin on both sides
for a in ax[:2]:
    a.set_xlim(0.6, 1.03)                                    # Jain's index for 3 tenants lies in [1/3, 1]
ax[2].set_xlim(-0.05, 1.05)                                  # the request share lies in [0, 1]
# One legend for the three panels, above the figure.
hh, ll = ax[0].get_legend_handles_labels()
fig.legend(hh, ll, loc="outside upper center", ncol=4, handletextpad=0.3, columnspacing=1.2)
save(fig, "fig_index_goodput")
print("figures ok")
