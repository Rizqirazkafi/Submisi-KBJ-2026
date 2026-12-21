"""Build the two methodology charts for Section 3.

Run from the repository root:
    python paper/figures/make_method_figs.py

Both charts are computed, not drawn by hand:
    method_fig2_levels.png  Eq. (level) and Eq. (alloc) of Section 3.2 with the
                            paper's settings (l = 5000, L = 10, lambda = 5.5, gamma = 2).
    method_fig3_entry.png   composition of one level-1 memory entry (budget 1,251 rows)
                            in a single illustrative run: 176 rows from the new task under
                            the published memory, 626 with the 50% plasticity fix.
"""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

from make_results_figs import BLUE, INK, INK2, GRID, style  # noqa: E402

OUT = Path(__file__).resolve().parent
ORANGE_TEXT = "#b04a12"   # darker step of the orange hue, used for text on white
OLD_GREY = "#8b909b"

# Paper settings (Section 3.2).
L_BUDGET, N_LEVELS, LAMBDA, GAMMA = 5000, 10, 5.5, 2.0
# Figure 3: the single illustrative run's level-1 entry and its new-task counts.
ENTRY_BUDGET, NEW_PUBLISHED, NEW_FIX = 1251, 176, 626


def level(s):
    v = 1 + (N_LEVELS - 1) * np.expm1(LAMBDA * s) / np.expm1(LAMBDA)
    return np.clip(np.floor(v + 0.5), 1, N_LEVELS).astype(int)


def alloc(lvl):
    g = GAMMA ** -np.arange(N_LEVELS, dtype=float)
    return int(L_BUDGET * (g / g.sum())[lvl - 1])


def fig_levels():
    s = np.linspace(0, 1, 20001)
    lv = level(s)
    s_cut = float(s[np.argmax(lv >= 2)])          # where level 1 ends
    fig, ax = plt.subplots(figsize=(6.6, 3.3), dpi=300)
    style(ax)
    ax.grid(axis="x", visible=False)
    ax.step(s, lv, where="post", color=BLUE, lw=2.0)
    for k in range(1, 3):                          # the two wide steps carry their budget on the step
        x0 = float(s[np.argmax(lv >= k)])
        ax.text(x0 + 0.01, k + 0.18, f"{alloc(k):,} rows", fontsize=7.5, color=INK, va="bottom")
    small = ", ".join(f"{alloc(k):,}" for k in range(3, N_LEVELS + 1))
    ax.text(0.51, 8.8, f"Budgets of levels 3–10:\n{small} rows", fontsize=7.5, color=INK2,
            va="center", ha="left")
    ax.axvline(s_cut, color=ORANGE_TEXT, lw=1.0, ls=(0, (2, 2)))
    ax.text(s_cut - 0.015, 5.0, f"$s$ = {s_cut:.3f}\nlevel 1 ends", fontsize=7.5,
            color=ORANGE_TEXT, ha="right", va="center")
    ax.set_xlim(0, 1)
    ax.set_ylim(0.5, 10.5)
    ax.set_yticks(range(1, 11))
    ax.set_xlabel("Drift severity $s$ (mean KS statistic over features)", fontsize=8.5, color=INK)
    ax.set_ylabel(r"Memory level $\ell$", fontsize=8.5, color=INK)
    fig.tight_layout()
    fig.savefig(OUT / "method_fig2_levels.png", facecolor="white")
    plt.close(fig)
    return s_cut


def fig_entry():
    budget = ENTRY_BUDGET
    rows = [("CITADEL\n(published)", NEW_PUBLISHED), ("Plasticity fix\n(50% reserved)", NEW_FIX)]
    fig, ax = plt.subplots(figsize=(5.4, 2.6), dpi=300)
    style(ax)
    ax.grid(axis="y", visible=False)
    for y, (name, new) in enumerate(rows):
        old = budget - new
        ax.barh(y, old, color=OLD_GREY, height=0.55, edgecolor="white", linewidth=1.0)
        ax.barh(y, new, left=old, color=BLUE, height=0.55, edgecolor="white", linewidth=1.0)
        ax.text(budget + 15, y, f"{new} new ({new / budget:.0%})", va="center", fontsize=8, color=INK)
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows], fontsize=8, color=INK)
    ax.set_xlim(0, budget * 1.25)
    ax.set_xlabel(f"Rows in one level-1 memory entry (budget {budget:,})", fontsize=8.5, color=INK)
    h = [plt.Rectangle((0, 0), 1, 1, color=OLD_GREY, label="Rows kept from older memory"),
         plt.Rectangle((0, 0), 1, 1, color=BLUE, label="Rows from the new task")]
    fig.legend(handles=h, loc="upper center", ncol=2, fontsize=7.5, frameon=False,
               bbox_to_anchor=(0.55, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.9))
    fig.savefig(OUT / "method_fig3_entry.png", facecolor="white")
    plt.close(fig)
    return budget


if __name__ == "__main__":
    cut = fig_levels()
    b = fig_entry()
    print(f"level 1 ends at s = {cut:.3f}; level budgets:",
          [alloc(k) for k in range(1, N_LEVELS + 1)], f"; entry budget {b}")
