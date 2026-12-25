#!/usr/bin/env python3
"""Rank the division rules on measured outcomes, without a pass/fail cutoff, and correlate with allocation measures.

The outcome of a tenant is its within-SLO share as measured: requests answered within the 50 ms SLO over requests
sent in the main window, t = 300-780 s. Rules are ranked on this share directly, with no threshold that
classifies a tenant as served or failed.

Inputs (per-tenant summaries, main window only):
  summary_h_tenants.csv    Overload (H1), cap regime; the stock-VPA arm (Uip) is excluded
  summary_h2_tenants.csv   Near capacity (H2)
  summary_val_tenants.csv  validation runs at load 0.90 and 1.00 (V90, V100)

Outcome measures per run (dimensionless, 0 to 1):
  worst    smallest within-SLO share over the tenants
  mean     unweighted mean of the tenants' shares
  goodput  request-weighted mean of the tenants' shares
Allocation measures per run:
  J_cpu    Jain's index over the applied CPU a_i
  J_share  Jain's index over the granted fractions a_i / d_i (column "share" of the summaries)
  minh     smallest headroom h_i = a_i / n_i over the tenants, with the fitted need
           n_i = 9.842 ms x rate + 12.5 m (the fit of eda_recovery.py)

Outputs:
  eda/outcome_ranks.csv      one row per scenario-rule cell: median, minimum and maximum over runs of worst,
                             goodput and the tenants' shares; medians of the other measures; number of runs n;
                             rank of the rule within its scenario on median goodput and on median worst share
  eda/outcome_rank_corr.csv  Spearman rank correlation between each allocation measure and each outcome
                             measure, over all 14 cells and within Overload and Near capacity
Both tables are also printed.
Usage (from e1b/): python rank_outcomes.py
"""
import os
import numpy as np, pandas as pd

# Folder of this script (e1b).
HERE = os.path.dirname(os.path.abspath(__file__))
# K: fitted CPU per request (ms). C0: fitted intercept (m). WIN: length of the main window (s).
K, C0, WIN = 9.842, 12.5, 480.0
# Regular expression that extracts the arm label from a run name, for example "P3rec-cap" from
# "H1_P3rec-cap_oracle_r1". It matches the rule arms in the cap regime, the kubelet-only arm and the stock-VPA arm.
ARM = r'^\w+?_(P\d+rec-(?:cap|kubelet)|Uip-\w+?)_oracle'
# Arm label in the run names -> rule name used in the paper.
NAME = {"P1rec-cap": "Static", "P2rec-cap": "Pro-rata", "P3rec-cap": "Max-min", "P5rec-cap": "Credit", "P6rec-cap": "DRF",
        "P7rec-cap": "First-come", "P3rec-kubelet": "Kubelet-only"}
# Scenario label in the run names -> scenario name used in the paper.
SC = {"H1": "Overload", "H2": "Near capacity", "V90": "Load 0.90", "V100": "Load 1.00"}


# Tie step for outcome values (one percentage point). Goodput varied by 0.0005 over the 6 calibration runs,
# so a step of 0.01 is conservative.
TIE = 0.01


def tied(x):
    """Round values to the nearest multiple of TIE and return the multiples as floats.

    x: array-like of outcome values (shares, 0 to 1).
    Values that receive the same number are treated as tied when ranks are computed.
    """
    return np.floor(np.asarray(x, float) / TIE + 0.5)


def jain(x):
    """Jain's fairness index of the values x: (sum x)^2 / (n x sum x^2).

    x: array-like of non-negative values, one per tenant, in any unit (the index does not depend on scale).
    Returns a float between 1/n (one tenant holds everything) and 1 (all values equal).
    """
    x = np.asarray(x, float)
    return x.sum() ** 2 / (len(x) * (x ** 2).sum())


def load():
    """Read the per-tenant summaries and return the main-window rows of the compared runs.

    Returns a pandas DataFrame with one row per run and tenant. Besides the columns of the summaries it has
    "arm" (label from the run name), "scenario" and "rule" (names used in the paper) and "h", the headroom
    applied CPU / fitted need (dimensionless).
    """
    H = pd.read_csv(os.path.join(HERE, "summary_h_tenants.csv"))
    H2 = pd.read_csv(os.path.join(HERE, "summary_h2_tenants.csv"))
    V = pd.read_csv(os.path.join(HERE, "summary_val_tenants.csv"))
    for d in (H, H2, V):
        d["arm"] = d.run.str.extract(ARM)[0]
    # From the first table keep Overload in the cap regime, without the stock-VPA arm.
    H = H[(H.scenario == "H1") & H.arm.str.endswith("cap") & (H.arm != "Uip-cap")]
    A = pd.concat([H, H2, V])
    A = A[A.window == "main"].copy()
    A["scenario"] = A.scenario.map(SC)
    A["rule"] = A.arm.map(NAME)
    # Every remaining run must belong to a rule named in the paper.
    assert A.rule.notna().all(), A[A.rule.isna()].arm.unique()
    # Headroom h = a / n. The request rate is requests sent in the main window over its length (requests/s),
    # and the need is n = K x rate + C0 (m).
    A["h"] = A.applied_m / (K * A.sent / WIN + C0)
    return A


def main():
    """Compute the measures per run, aggregate them per scenario-rule cell, rank the rules and correlate.

    Writes eda/outcome_ranks.csv and eda/outcome_rank_corr.csv and prints both tables.
    """
    A = load()
    # One row per run: allocation measures, outcome measures and the share of each tenant.
    rows = []
    for (sc, rule, run), g in A.groupby(["scenario", "rule", "run"]):
        rows.append(dict(scenario=sc, rule=rule, run=run, minh=g.h.min(), J_cpu=jain(g.applied_m), J_share=jain(g.share),
                         worst=g.within_slo.min(), mean=g.within_slo.mean(),
                         goodput=(g.within_slo * g.sent).sum() / g.sent.sum(),
                         **{t: g.within_slo[g.tenant == t].iloc[0] for t in "abc"}))
    R = pd.DataFrame(rows)
    # One row per cell (scenario, rule). Outcomes get median, minimum and maximum over the runs; the other
    # measures get the median only.
    agg = {c: ["median", "min", "max"] for c in ["worst", "goodput", "a", "b", "c"]}
    agg.update({c: "median" for c in ["minh", "J_cpu", "J_share", "mean"]})
    C = R.groupby(["scenario", "rule"]).agg(agg)
    # Flatten the column names: "<measure>_<statistic>" for the outcomes, "<measure>" for the median-only measures.
    C.columns = ["_".join(c) if c[1] in ("median", "min", "max") and not isinstance(agg[c[0]], str) else c[0] for c in C.columns]
    C["n"] = R.groupby(["scenario", "rule"]).size()  # number of runs in the cell
    C = C.reset_index()
    # Rank within each scenario, highest value first. Values that round to the same multiple of TIE are tied,
    # and tied cells share the best rank of their group.
    for k in ["goodput_median", "worst_median"]:
        C["_t"] = tied(C[k])
        C["rank_" + k.split("_")[0]] = C.groupby("scenario")["_t"].rank(ascending=False, method="min").astype(int)
    C = C.drop(columns="_t")
    C.to_csv(os.path.join(HERE, "eda/outcome_ranks.csv"), index=False)
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 40)
    print(C.round(4).to_string(index=False))

    def sp(x, y):
        """Spearman rank correlation between an allocation measure x and an outcome measure y.

        x is rounded to 3 decimals and y is passed through tied() before ranking; equal values get the mean
        of their ranks. Returns the Pearson correlation of the two rank lists, or NaN when either list is
        constant.
        """
        rx = pd.Series(np.round(np.asarray(x, float), 3)).rank()
        ry = pd.Series(tied(y)).rank()
        return float("nan") if rx.std() == 0 or ry.std() == 0 else float(np.corrcoef(rx, ry)[0, 1])
    Cm = C.rename(columns={"goodput_median": "goodput", "worst_median": "worst"})
    # Correlations over all cells, and within the two scenarios that have more than two rules.
    out = []
    for scope, s in [("all cells", Cm)] + [(k, Cm[Cm.scenario == k]) for k in ("Overload", "Near capacity")]:
        for i in ("J_cpu", "J_share", "minh"):
            for o in ("goodput", "worst"):
                out.append(dict(scope=scope, cells=len(s), allocation=i, outcome=o, spearman=sp(s[i], s[o])))
    Q = pd.DataFrame(out)
    Q.to_csv(os.path.join(HERE, "eda/outcome_rank_corr.csv"), index=False)
    print()
    print(Q.round(2).to_string(index=False))


if __name__ == "__main__":
    main()
