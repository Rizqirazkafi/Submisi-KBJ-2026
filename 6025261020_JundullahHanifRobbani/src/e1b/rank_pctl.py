#!/usr/bin/env python3
"""Rank the division rules on latency percentiles, without an SLO value (the p90 latency check of the paper).

Per tenant and run: the q-th percentile of the latency of all requests sent in the main window, t = 300-780 s,
for q in QS. Timeouts and errors are set to the 2 s client timeout, which was fixed before the runs. A value of
2000 ms therefore means "2 s or more" (censored), and such values tie with each other.
Per run: the tenants' percentiles sorted worst first (columns p<q>_k1, p<q>_k2, p<q>_k3), and the percentile
pooled over all requests of the run (column pool_p<q>).
Per scenario and rule: the median, minimum and maximum of these statistics over the runs.

Comparison. Two rules are compared leximin on the medians: the worst tenant's percentile first, then the second
worst, then the third. They are also compared on the pooled percentile. Lower latency is better. Two values tie
when they differ by no more than the calibration spread, which is the range of the same percentile over the 6
identical calibration runs (H0). This spread is computed in this script from the data and is not a chosen
constant. The rank of a rule is 1 + the number of rules of its scenario that are strictly better.

Outputs (latencies in ms):
  eda/pctl_tenants.csv  one row per run and tenant: requests sent, share of requests at the timeout, percentiles
  eda/pctl_cells.csv    one row per scenario and rule: statistics over runs and the ranks rank_lex_p<q>
                        (leximin over tenants) and rank_pool_p<q> (pooled)
  eda/pctl_noise.csv    range of every statistic over the calibration runs
Usage (from e1b/): python rank_pctl.py
"""
import os, re, numpy as np, pandas as pd
from slo_sweep import runs, WIN, TIMEOUT
from analyze_h import offset, HERE

# Latency percentiles that are computed. The paper reports the check for the 90th percentile.
QS = [50, 90, 95, 99]


def tenant_table():
    """Compute latency percentiles per tenant-run and per run from the request logs.

    Returns (tenants, pooled), two pandas DataFrames.
    tenants: one row per run and tenant, with the requests sent in the main window, timeout_frac (share of
             these requests whose censored latency is at the timeout) and p<q> for q in QS (ms).
    pooled:  one row per run, with pool_p<q>, the percentile over all requests of the run in the window (ms).
    """
    rows, pooled = [], []
    for d, n, sc, rule in runs():
        lat = pd.read_csv(f"{d}/latency.csv")
        # Scenario time t = send time - start of the load generator - 60 s.
        lat["t"] = lat.t_send_unix - offset(d) - 60
        L = lat[(lat.t >= WIN[0]) & (lat.t < WIN[1])].copy()
        # Censored latency c (ms): the measured latency of a successful request, at most TIMEOUT, and TIMEOUT
        # for a request that failed or timed out.
        L["c"] = np.where(L.ok == 1, L.latency_ms.clip(upper=TIMEOUT), TIMEOUT)
        for s, g in L.groupby("svc"):
            rows.append(dict(run=n, scenario=sc, rule=rule, tenant=s.lower(), sent=len(g),
                             timeout_frac=float((g.c >= TIMEOUT).mean()), **{f"p{q}": float(np.percentile(g.c, q)) for q in QS}))
        pooled.append(dict(run=n, scenario=sc, rule=rule, **{f"pool_p{q}": float(np.percentile(L.c, q)) for q in QS}))
    return pd.DataFrame(rows), pd.DataFrame(pooled)


def main():
    """Build the tables, derive the tie tolerances from the calibration runs, rank the rules, write and print."""
    T, P = tenant_table()
    T.to_csv(os.path.join(HERE, "eda/pctl_tenants.csv"), index=False)
    # One row per run: for every percentile the three tenants' values sorted worst (highest) first, as the
    # columns p<q>_k1, p<q>_k2, p<q>_k3, joined with the pooled percentiles of the run.
    R = []
    for (sc, rule, run), g in T.groupby(["scenario", "rule", "run"]):
        r = dict(scenario=sc, rule=rule, run=run)
        for q in QS:
            v = np.sort(g[f"p{q}"].values)[::-1]  # worst first
            r.update({f"p{q}_k{i+1}": v[i] for i in range(3)})
        R.append(r)
    R = pd.DataFrame(R).merge(P)
    # Names of the statistic columns: the sorted tenant percentiles and the pooled percentiles.
    stats = [c for c in R.columns if c.startswith("p") or c.startswith("pool_")]
    # Calibration spread: range (maximum - minimum) of every statistic over the identical calibration runs (H0).
    cal = R[R.scenario == "Calibration"]
    noise = (cal[stats].max() - cal[stats].min()).rename("cal_range").to_frame()
    noise["cal_runs"] = len(cal)
    noise.to_csv(os.path.join(HERE, "eda/pctl_noise.csv"))
    tol = noise.cal_range.to_dict()
    # One row per cell (scenario, rule) of the other scenarios: number of runs, and the median, minimum and
    # maximum of every statistic over the runs.
    C = R[R.scenario != "Calibration"].groupby(["scenario", "rule"]).agg(
        n=("run", "size"), **{s: (s, "median") for s in stats}, **{s + "_min": (s, "min") for s in stats},
        **{s + "_max": (s, "max") for s in stats}).reset_index()

    # Tie tolerance per percentile (ms): the largest calibration range among the three sorted tenant columns.
    # Values at the timeout are all equal to TIMEOUT, so they tie exactly. In the calibration runs the two worst
    # tenants are at the timeout in every run (range 0, see eda/pctl_noise.csv), so the tolerance is the range of
    # the third tenant's percentile, the only one below the timeout.
    unc = {q: max(tol[f"p{q}_k{i}"] for i in (1, 2, 3)) for q in QS}
    def tl(k):
        """Tie tolerance (ms) for column k: that of the percentile named in the column, also for pooled columns."""
        return unc[int(re.search(r"p(\d+)", k).group(1))]

    def cmp(x, y, keys):
        """Compare two cells x and y (rows of C) on the columns keys, taken in order.

        The first column on which the values differ by more than the tolerance decides.
        Returns -1 when x is better (lower latency), 1 when x is worse and 0 when all columns tie.
        """
        for k in keys:
            d = x[k] - y[k]
            if abs(d) > tl(k):
                return -1 if d < 0 else 1
        return 0
    # Two rankings per percentile: leximin over the sorted tenant columns, and on the pooled percentile alone.
    for q in QS:
        lex = [f"p{q}_k1", f"p{q}_k2", f"p{q}_k3"]
        for name, keys in ((f"rank_lex_p{q}", lex), (f"rank_pool_p{q}", [f"pool_p{q}"])):
            C[name] = 0
            for sc, g in C.groupby("scenario"):
                for i in g.index:
                    # Rank = 1 + number of other rules of the scenario that are strictly better than rule i.
                    C.loc[i, name] = 1 + sum(cmp(C.loc[j], C.loc[i], keys) < 0 for j in g.index if j != i)
    C.to_csv(os.path.join(HERE, "eda/pctl_cells.csv"), index=False)

    # Printed summary: calibration ranges, the p90 statistics with all ranks, and the count of censored p90 values.
    pd.set_option("display.width", 250)
    pd.set_option("display.max_columns", 60)
    print("calibration range per statistic (ms):")
    print(noise.cal_range.round(2).to_string())
    show = ["scenario", "rule", "n", "p90_k1", "p90_k2", "p90_k3", "pool_p90"] + [c for c in C.columns if c.startswith("rank_")]
    print(C[show].round(1).to_string(index=False))
    print("\nuncensored p90 range:", T[T.p90 < TIMEOUT].p90.agg(["min", "max"]).round(1).tolist(),
          " censored:", int((T.p90 >= TIMEOUT).sum()), "of", len(T))


if __name__ == "__main__":
    main()
