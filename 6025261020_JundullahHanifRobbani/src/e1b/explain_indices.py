#!/usr/bin/env python3
"""Index values per scenario-rule cell, and a headroom-based measure, set against goodput.

Uses rank_outcomes.load(), so the runs, the main window (t = 300-780 s) and the need fit are those of
rank_outcomes.py. Only existing run summaries are read.

Measures per run:
  J_cpu    Jain's index over the applied CPU a_i
  J_share  Jain's index over the granted fractions a_i / d_i
  J_h      Jain's index over the headrooms h_i = a_i / n_i
  minh     smallest headroom over the tenants
  covered  share of all requests that were sent by tenants with h_i >= 1, that is, by tenants whose allocation
           reaches their fitted need. It is computed from the allocation and the fit and uses no outcome data.
  goodput  request-weighted within-SLO share over the tenants
  worst    smallest within-SLO share over the tenants
  h, frac  the tenants' headrooms and granted fractions in the order a/b/c, as text
Per cell (scenario, rule): the median over the runs of each numeric measure, and h and frac of the cell's first run.

Spearman rank correlations are taken over the 14 scenario-rule cells as in rank_outcomes.py: allocation measures
are rounded to 3 decimals and outcome values are tied in steps of 0.01 before ranking.
The last printed line checks that Jain's index does not change when every value is multiplied by a constant.

Outputs:
  eda/index_explain.csv       one row per cell (data of the paper's Fig. 3, fig_index_goodput.pdf)
  eda/index_explain_corr.csv  Spearman correlation of each allocation measure with goodput and with the worst share
Usage (from e1b/): python explain_indices.py
"""
import os
import numpy as np, pandas as pd
from rank_outcomes import load, jain, tied, HERE

# Main-window rows of the compared runs, one per run and tenant, with the headroom column "h".
A = load()

# One row per run.
rows = []
for (sc, rule, run), g in A.groupby(["scenario", "rule", "run"]):
    g = g.sort_values("tenant")  # tenants in the order a, b, c
    # covered: requests sent by the tenants with h >= 1, over the requests sent by all tenants.
    rows.append(dict(scenario=sc, rule=rule, run=run, J_cpu=jain(g.applied_m), J_share=jain(g.share), J_h=jain(g.h),
                     minh=g.h.min(), covered=g.sent[g.h >= 1].sum() / g.sent.sum(),
                     goodput=(g.within_slo * g.sent).sum() / g.sent.sum(), worst=g.within_slo.min(),
                     h="/".join(f"{x:.3f}" for x in g.h), frac="/".join(f"{x:.3f}" for x in g.share)))
R = pd.DataFrame(rows)

# One row per cell: medians over the runs; the text columns h and frac come from the first run of the cell.
C = R.groupby(["scenario", "rule"]).agg(J_cpu=("J_cpu", "median"), J_share=("J_share", "median"), J_h=("J_h", "median"),
                                         minh=("minh", "median"), covered=("covered", "median"),
                                         goodput=("goodput", "median"), worst=("worst", "median"),
                                         h=("h", "first"), frac=("frac", "first")).reset_index()
C.to_csv(os.path.join(HERE, "eda/index_explain.csv"), index=False)


def sp(x, y):
    """Spearman rank correlation between an allocation measure x and an outcome measure y.

    x: allocation measure per cell, rounded to 3 decimals before ranking.
    y: outcome measure per cell (share, 0 to 1), tied in steps of 0.01 by rank_outcomes.tied() before ranking.
    Equal values get the mean of their ranks. Returns the Pearson correlation of the two rank lists.
    """
    rx = pd.Series(np.round(np.asarray(x, float), 3)).rank()
    ry = pd.Series(tied(y)).rank()
    return float(np.corrcoef(rx, ry)[0, 1])


# Correlation of every allocation measure with both outcome measures, over all cells.
Q = pd.DataFrame([dict(allocation=i, outcome=o, spearman=sp(C[i], C[o]))
                  for i in ("J_cpu", "J_share", "J_h", "minh", "covered") for o in ("goodput", "worst")])
Q.to_csv(os.path.join(HERE, "eda/index_explain_corr.csv"), index=False)
pd.set_option("display.width", 250)
print(C.round(4).to_string(index=False))
print()
print(Q.round(3).to_string(index=False))
# Scale check: Jain's index of an example allocation vector (m) and of the same vector doubled.
x = np.array([1477., 1000., 522.])
print("\nscale check J(x), J(2x):", jain(x), jain(2 * x))
