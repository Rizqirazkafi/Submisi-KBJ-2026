#!/usr/bin/env python3
"""Model predictions for the validation runs V90 and V100, fixed before the runs.

The output of this script is a model prediction, not a measurement. The paper reports only measured results.
analyze_val.py reads the file written here and prints the measured values of the validation runs next to these
predictions. The calculation uses no cluster and no run data, and it has no random part, so running it again
gives the same file.

Every model parameter was taken from the earlier runs (calibration H0, Overload H1, Near capacity H2):
  need    need_i = K x rate + C0 with K = 9.842 ms of CPU per request and C0 = 12.5 m (the fit of eda_recovery.py)
  claims  rate x 10 ms x margin 1.25, the demand that the rule sees, as in H1 and H2
  rules   P2 (Pro-rata) and P3 (Max-min) from policies.py, followed by finalize(); budget 3000 m; every tenant
          starts with a request of 250 m
  model   the backlog model of eda_model.py: the backlog grows by (need - applied) x dt, never falls below zero
          and loses no work; a second counts as served if and only if the backlog is empty at its end
  lag     15 s between a claim and the allocation computed from it, the value used in eda_model.py. Lags of 10 s
          and 20 s are also computed as a sensitivity check; the median lags measured in the earlier runs were
          10 s and 20 s (column lag_s of eda/recovery.csv).

Scenarios. Tenants a, b and c step up at t = 0, 120 and 240 s. The rates are the Near-capacity (H2) proportions,
scaled and rounded to whole requests per second:
  V90   a/b/c = 133/90/47 requests/s   (270 requests/s x 10 ms = 0.90 x budget)
  V100  a/b/c = 147/100/53 requests/s  (300 requests/s x 10 ms = 1.00 x budget)

Output: eda/validation_predictions.csv, one row per scenario, rule and lag, with the columns
  L_real          sum of the fitted needs divided by the budget
  alloc_<tenant>  predicted allocation at the end of the run (m)
  h_<tenant>      predicted headroom, allocation / need
  main_<tenant>, steady_<tenant>   predicted share of served seconds in t = 300-780 s and in t = 600-780 s
  served_main, served_steady       letters of the tenants with a predicted share of at least 0.95 ("-" if none)
  worst_main      smallest predicted main-window share over the tenants
  goodput_main    request-weighted mean of the predicted main-window shares
The same table is printed.
Usage (from e1b/): python predict_validation.py
"""
import os
import numpy as np, pandas as pd
from policies import POLICIES, finalize
import eda_model as M

# Folder of this script (e1b); the output goes to its eda/ subfolder.
HERE = os.path.dirname(os.path.abspath(__file__))
# Request rate of each tenant after its step, per validation scenario (requests/s).
SCEN = {"V90": {"a": 133, "b": 90, "c": 47}, "V100": {"a": 147, "b": 100, "c": 53}}
# Factor applied to the claim that the rule sees (claim = rate x 10 m x MARGIN).
MARGIN = 1.25


def sim(pol, hi, lag, T=780):
    """Simulate one validation scenario under one rule with the backlog model, at a resolution of 1 s.

    pol: rule label in policies.POLICIES ("P2" or "P3" here).
    hi:  request rate of each tenant after its step (requests/s).
    lag: delay between a claim and the allocation computed from it taking effect (s).
    T:   end of the simulation (s).
    Returns (applied, main, steady): the allocation per tenant at the end (m), and the predicted share of served
    seconds per tenant over the main window (t = 300-780 s) and over the steady window (t = 600-780 s).
    """
    applied = {k: float(M.INIT) for k in hi}  # CPU applied to each tenant (m), starting at the initial request
    hist = []                                 # claims of every past second (m)
    Q = {k: 0.0 for k in hi}                  # backlog per tenant (CPU-seconds)
    srv = {k: [] for k in hi}                 # per second: True when the backlog is empty at its end
    for t in range(T):
        # Request rate of this second: the low rate before the tenant's step, its high rate after.
        rate = {k: (hi[k] if t >= M.ARR[k] else M.LOW) for k in hi}
        # Claim seen by the rule: 10 m per request/s, times the margin (m).
        hist.append({k: rate[k] * 10 * MARGIN for k in hi})
        # From t = lag on, the allocation is the rule applied to the claims of lag seconds earlier.
        if t >= lag:
            applied = finalize(POLICIES[pol](hist[t - lag], M.B), M.B)
        for k in hi:
            # Backlog after this second: (need - applied) in m over 1 s, divided by 1000 to give CPU-seconds.
            Q[k] = max(0.0, Q[k] + (M.K * rate[k] + M.C0 - applied[k]) / 1000)
            srv[k].append(Q[k] <= 0)
    main = {k: float(np.mean(srv[k][300:780])) for k in hi}    # main window, t = 300-780 s
    steady = {k: float(np.mean(srv[k][600:780])) for k in hi}  # steady window, t = 600-780 s
    return applied, main, steady


# One row per scenario, rule and lag.
rows = []
for sc, hi in SCEN.items():
    need = {k: M.K * r + M.C0 for k, r in hi.items()}  # fitted need of each tenant after its step (m)
    for pol, name in (("P2", "Pro-rata"), ("P3", "Max-min")):
        # Lag in seconds: 15 s is the main value; 10 s and 20 s are the sensitivity check.
        for lag in (15, 10, 20):
            a, wm, ws = sim(pol, hi, lag)
            # Requests sent per tenant in the main window, which is 480 s long; the weights of the goodput.
            sent = {k: hi[k] * 480 for k in hi}
            # A tenant is listed in served_main or served_steady when its predicted share is at least 0.95.
            rows.append(dict(scenario=sc, rule=name, lag=lag, L_real=sum(need.values()) / M.B,
                             **{f"alloc_{k}": a[k] for k in "abc"}, **{f"h_{k}": a[k] / need[k] for k in "abc"},
                             **{f"main_{k}": wm[k] for k in "abc"}, **{f"steady_{k}": ws[k] for k in "abc"},
                             served_main="".join(k for k in "abc" if wm[k] >= 0.95) or "-",
                             served_steady="".join(k for k in "abc" if ws[k] >= 0.95) or "-",
                             worst_main=min(wm.values()),
                             goodput_main=sum(wm[k] * sent[k] for k in hi) / sum(sent.values())))
P = pd.DataFrame(rows)
P.to_csv(os.path.join(HERE, "eda/validation_predictions.csv"), index=False)
# Print the table with the columns in a fixed order.
pd.set_option("display.width", 250)
cols = ["scenario", "rule", "lag", "L_real", "alloc_a", "alloc_b", "alloc_c", "h_a", "h_b", "h_c",
        "main_a", "main_b", "main_c", "served_main", "steady_a", "steady_b", "steady_c", "served_steady",
        "worst_main", "goodput_main"]
print(P[cols].round(3).to_string(index=False))
