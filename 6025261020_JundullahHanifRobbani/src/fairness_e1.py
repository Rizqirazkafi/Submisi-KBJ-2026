#!/usr/bin/env python3
"""Allocation fairness measures for the status quo experiment (runs produced by run_arm.sh).

Input: every run directory data/<arm>_r<rep>/ with loadgen.log and arbiter.csv. The paths are relative to the
current directory, so the script must be started from the folder that holds data/.
Output: fairness_e1.csv in the current directory, one row per run; the same table is printed.

Offered demand, from the schedule of run_arm.sh at 10 ms of CPU per request (analysis time t = load generator
clock - 60 s):
  service A  200 m until t = 0, 2000 m for t in [0, 780), 200 m afterwards
  service B  200 m until t = 180 s, 2000 m for t in [180, 780), 200 m afterwards
Window: the equal-demand window, t in [180, 780) s, unless stated otherwise.
Budget: 3000 m for the two services; equal-split entitlement F = 1500 m per service.
A service without a Running pod at a sample time has an allocation of 0.

Columns of fairness_e1.csv (allocation = CPU request applied by the kubelet, m):
  run                    name of the run directory
  jain_window_mean, jain_window_min
                         Jain index over the two services of the demand share met (allocation / demand, capped
                         at 1), computed per 60 s window; mean and minimum over the windows
  min_share_mean         mean over the sample times of the smaller of the two demand shares
  cumalloc_A_cpu_s, cumalloc_B_cpu_s
                         allocation summed over the window (CPU-seconds)
  cumalloc_maxmin_ratio  smaller cumulative allocation divided by the larger one
  cumalloc_jain          Jain index of the two cumulative allocations
  f_njc_alloc            mean over sample times and services of min(1, demand share met / demand share that the
                         entitlement F would meet)
  net_credit_A_cpu_s, net_credit_B_cpu_s
                         sum over t in [0, 900) s of (F - allocation), in CPU-seconds: positive when the service
                         was held below its entitlement on balance, negative when it was above

Usage: python fairness_e1.py
"""
import glob, os
import numpy as np, pandas as pd

# EQ0, EQ1  start and end of the equal-demand window (s, analysis time)
# B         CPU request budget of the two services (m); not used in a formula below
# F         equal-split entitlement per service, half of B (m)
EQ0, EQ1, B, F = 180, 780, 3000.0, 1500.0

# jain(x): Jain fairness index (sum x)^2 / (n * sum x^2) of the values x, between 1/n and 1; NaN when all
# values are 0.
jain = lambda x: float(np.sum(x) ** 2 / (len(x) * np.sum(np.square(x)))) if np.sum(np.square(x)) > 0 else float("nan")


def dem(svc, t):
    """Offered CPU demand of a service at analysis time t.

    Input:  svc, "svc-a" or "svc-b"; t, array of times in s.
    Output: array in m: 2000 while the service is in its high phase (from t = 0 for A, from t = 180 s for B,
            until t = 780 s), otherwise 200.
    """
    return np.where((t >= (0 if svc == "svc-a" else 180)) & (t < 780), 2000.0, 200.0)


# One row of measures per run.
rows = []
for run in sorted(glob.glob("data/*_r[0-9]")):
    # Origin of the analysis time: start of the load generator (unix seconds) + 60 s of warm-up.
    t0 = float([l.split()[1] for l in open(f"{run}/loadgen.log") if l.startswith("START")][0]) + 60
    ar = pd.read_csv(f"{run}/arbiter.csv")
    # Snap the sample times to the 5 s sampling grid.
    ar["tick"] = ((ar.t_unix - t0) / 5).round() * 5
    # A: allocation per tick and service (m) on the grid t = -55 ... 895 s; the largest value if a service has
    # two pods at a tick, 0 where no sample exists.
    A = ar.groupby(["tick", "svc"]).applied_m.max().unstack().reindex(np.arange(-55, 900, 5.0)).fillna(0)
    # D: offered demand on the same grid (m).
    D = pd.DataFrame({s: dem(s, A.index.values) for s in ["svc-a", "svc-b"]}, index=A.index)
    # Restrict both to the equal-demand window.
    w = (A.index >= EQ0) & (A.index < EQ1)
    Aw, Dw = A[w], D[w]
    # Demand share met per tick and service, capped at 1.
    share = (Aw / Dw).clip(upper=1)
    # Jain index of the mean share per 60 s window (win = start of the window of each tick).
    win = (Aw.index // 60) * 60
    wj = share.groupby(win).mean().apply(lambda r: jain(r.values), axis=1)
    # Cumulative allocation per service in the window: sum of m x 5 s / 1000 = CPU-seconds.
    ca = Aw.sum() * 5 / 1000
    # Net credit per service over t in [0, 900) s: shortfall below F minus excess above F, summed over the
    # ticks. This equals the sum of (F - allocation) x 5 s / 1000, in CPU-seconds.
    whole = (A.index >= 0) & (A.index < 900)
    net = {s: float(((F - A[whole][s]).clip(lower=0) - (A[whole][s] - F).clip(lower=0)).sum() * 5 / 1000) for s in A.columns}
    rows.append(dict(run=os.path.basename(run),
        jain_window_mean=round(wj.mean(), 3), jain_window_min=round(wj.min(), 3),
        min_share_mean=round(share.min(axis=1).mean(), 3),
        cumalloc_A_cpu_s=round(ca["svc-a"], 0), cumalloc_B_cpu_s=round(ca["svc-b"], 0),
        cumalloc_maxmin_ratio=round(ca.min() / ca.max(), 3), cumalloc_jain=round(jain(ca.values), 3),
        f_njc_alloc=round(float(((Aw / Dw).clip(upper=1) / (F / Dw).clip(upper=1)).clip(upper=1).mean(axis=1).mean()), 3),
        net_credit_A_cpu_s=round(net["svc-a"], 0), net_credit_B_cpu_s=round(net["svc-b"], 0)))

# Write and print the table.
df = pd.DataFrame(rows)
df.to_csv("fairness_e1.csv", index=False)
print(df.to_string(index=False))
