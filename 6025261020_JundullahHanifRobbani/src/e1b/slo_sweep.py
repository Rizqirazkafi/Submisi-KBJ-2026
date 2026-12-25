#!/usr/bin/env python3
"""Recompute the within-SLO shares of the logged runs at several SLO values.

For each run, the per-request log data/<run>/latency.csv is read and each tenant's within-SLO share is computed
for every SLO value in SLOS, over the main window t = 300-780 s. The definitions are those of analyze_h.analyse:
the share is taken over the requests sent, and timeouts and errors count as misses. The client timeout was 2 s.

Runs used: the calibration runs (H0, whose spread is the noise floor), the Overload runs (H1) of the six rules in
the cap regime, the Near-capacity runs (H2) and the validation runs (V90, V100). Runs of the stock-VPA arm and of
the weight regime are left out, because their arm labels are not in RULE.

The script also writes percentiles of the censored latency: the latency of every request sent, with timeouts and
errors set to the 2000 ms timeout.

Outputs:
  eda/slo_sweep_tenants.csv  one row per run and tenant: requests sent, p50/p95/p99 of the censored latency (ms)
                             and the share w<SLO> for every SLO value
  eda/slo_sweep_cells.csv    one row per scenario, rule and SLO value: median, minimum and maximum over runs of
                             the worst tenant's share and of goodput, median share per tenant, and the rank of
                             the rule within its scenario (values in the same 0.01 step are tied)
The script prints goodput, rank and worst share by SLO for each scenario, and the calibration ranges.
Usage (from e1b/): python slo_sweep.py
"""
import glob, os
import numpy as np, pandas as pd
from analyze_h import offset, HERE

SLOS = [50, 100, 200, 500, 1000, 1500]  # SLO values at which the shares are recomputed (ms); 50 ms is the paper's SLO
WIN = (300, 780)                        # main window in scenario time (s): start included, end excluded
TIMEOUT = 2000.0                        # client timeout (ms); latency assigned to failed and timed-out requests
TIE = 0.01                              # tie step for shares and goodput when ranking
# Scenario label in the run names -> scenario name used in the paper.
SC = {"H0": "Calibration", "H1": "Overload", "H2": "Near capacity", "V90": "Load 0.90", "V100": "Load 1.00"}
# Arm label in the run names -> rule name used in the paper. Arms that are not listed are not analysed.
RULE = {"P1rec-cap": "Static", "P2rec-cap": "Pro-rata", "P3rec-cap": "Max-min", "P5rec-cap": "Credit",
        "P6rec-cap": "DRF", "P7rec-cap": "First-come", "P3rec-kubelet": "Kubelet-only"}


def runs():
    """List the run folders to analyse.

    Returns a list of tuples (path of the run folder, run name, scenario name, rule name), sorted by path, for
    the folders data/<scenario>_<arm>_oracle_r<n> whose scenario is in SC, whose arm is in RULE and that contain
    a latency.csv.
    """
    out = []
    for d in sorted(glob.glob(os.path.join(HERE, "data", "*_oracle_r*"))):
        n = os.path.basename(d)
        sc, arm = n.split("_")[0], n.split("_")[1]
        if sc in SC and arm in RULE and os.path.exists(f"{d}/latency.csv"):
            out.append((d, n, SC[sc], RULE[arm]))
    return out


def tied(x):
    """Round values to the nearest multiple of TIE and return the multiples as floats.

    x: array-like of shares (0 to 1). Values that receive the same number are treated as tied when ranking.
    """
    return np.floor(np.asarray(x, float) / TIE + 0.5)


def main():
    """Compute the shares per tenant-run and per cell, write both tables and print a summary."""
    rows = []
    for d, n, sc, rule in runs():
        lat = pd.read_csv(f"{d}/latency.csv")
        # Scenario time t = send time - start of the load generator - 60 s.
        lat["t"] = lat.t_send_unix - offset(d) - 60
        L = lat[(lat.t >= WIN[0]) & (lat.t < WIN[1])]
        for s, g in L.groupby("svc"):
            # Censored latency (ms): the measured latency of a successful request, at most TIMEOUT, and TIMEOUT
            # for a request that failed or timed out.
            cens = np.where(g.ok == 1, g.latency_ms.clip(upper=TIMEOUT), TIMEOUT)
            r = dict(run=n, scenario=sc, rule=rule, tenant=s.lower(), sent=len(g),
                     p95_cens=float(np.percentile(cens, 95)), p99_cens=float(np.percentile(cens, 99)),
                     p50_cens=float(np.percentile(cens, 50)))
            # Within-SLO share at SLO x: successful requests answered within x ms, over the requests sent.
            for x in SLOS:
                r[f"w{x}"] = float(((g.ok == 1) & (g.latency_ms <= x)).mean())
            rows.append(r)
    T = pd.DataFrame(rows)
    T.to_csv(os.path.join(HERE, "eda/slo_sweep_tenants.csv"), index=False)

    # For every SLO value: measures per run, then medians and ranges per cell (scenario, rule).
    cells = []
    for x in SLOS:
        k = f"w{x}"
        # Per run: the worst tenant's share, goodput (request-weighted share) and the share of each tenant.
        R = T.groupby(["scenario", "rule", "run"]).apply(
            lambda g: pd.Series(dict(worst=g[k].min(), goodput=(g[k] * g.sent).sum() / g.sent.sum(),
                                     **{t: g[k][g.tenant == t].iloc[0] for t in "abc"})), include_groups=False).reset_index()
        C = R.groupby(["scenario", "rule"]).agg(n=("run", "size"), worst=("worst", "median"), worst_min=("worst", "min"),
                                                worst_max=("worst", "max"), goodput=("goodput", "median"),
                                                goodput_min=("goodput", "min"), goodput_max=("goodput", "max"),
                                                a=("a", "median"), b=("b", "median"), c=("c", "median")).reset_index()
        C["slo_ms"] = x
        # Rank within each scenario on the median, highest first. Tied cells share a rank and the next
        # distinct value gets the next integer (dense ranking).
        for m in ("goodput", "worst"):
            C["_t"] = tied(C[m])
            C[f"rank_{m}"] = C.groupby("scenario")["_t"].rank(ascending=False, method="dense").astype(int)
        cells.append(C.drop(columns="_t"))
    C = pd.concat(cells)
    C.to_csv(os.path.join(HERE, "eda/slo_sweep_cells.csv"), index=False)

    # Printed summary.
    pd.set_option("display.width", 250)
    pd.set_option("display.max_rows", 500)
    print(T.groupby(["scenario"]).run.nunique().to_string())  # number of runs per scenario
    for sc, g in C[C.scenario != "Calibration"].groupby("scenario"):
        print(f"\n== {sc}: goodput (rank) by SLO ==")
        print(g.pivot_table(index="rule", columns="slo_ms", values="goodput").round(3).to_string())
        print(g.pivot_table(index="rule", columns="slo_ms", values="rank_goodput").to_string())
        print("worst:")
        print(g.pivot_table(index="rule", columns="slo_ms", values="worst").round(3).to_string())
    # Range over the identical calibration runs: the run-to-run noise of each measure at each SLO value.
    print("\nCalibration ranges (noise floor) by SLO:")
    print(C[C.scenario == "Calibration"][["slo_ms", "worst_min", "worst_max", "goodput_min", "goodput_max"]].round(4).to_string(index=False))


if __name__ == "__main__":
    main()
