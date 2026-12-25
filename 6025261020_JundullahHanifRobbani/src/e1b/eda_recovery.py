#!/usr/bin/env python3
"""Fit each tenant's CPU need and compute headroom, backlog and recovery time per tenant-run.

Input: eda/bins10.csv (written by eda_build.py), restricted to the cap regime (CPU limit equal to request) and
to the scenarios H0 (calibration), H1 (Overload) and H2 (Near capacity). Scenario time t is in seconds. Tenant a
steps up its request rate at t = 0, b at t = 120 and c at t = 240.

Step 1, need fit. A straight line is fitted by least squares to the CPU used by the application container against
the request rate, over steady 10 s bins in which the tenant had enough CPU:
  need (m) = k x rate (requests/s) + c0
The slope k is in ms of CPU per request (1 m x 1 s = 1 ms of CPU) and the intercept c0 is in m. The fit gives
k = 9.842 ms and c0 = 12.5 m, the constants K and C0 used by the other scripts.

Step 2, one row per run and tenant:
  rate          median request rate from 30 s after the tenant's step to t = 780 s (requests/s)
  need_m        k x rate + c0 (m)
  alloc_m       settled allocation: median applied CPU over t = 400-780 s (m)
  h_eff         headroom, alloc_m / need_m (dimensionless)
  lag_s         time from the step to the first later bin in which the applied CPU has reached alloc_m,
                to within 1 m (s)
  backlog_cpus  sum over the bins before that one of max(0, need - applied) x 10 s (CPU-seconds)
  spare_m       alloc_m - need_m (m)
  t_drain_pred  backlog_cpus / spare (s), infinite when spare <= 0. A model value, not a measurement.
  t_rec         measured recovery time: time from the step to the first bin from which every bin up to
                t = 780 s has a within-SLO share of at least 0.95 (s), infinite if there is none
  w_main        measured within-SLO share over the main window, t = 300-780 s
  w_steady      measured within-SLO share over the steady window, t = 600-780 s
  thr_steady    mean throttled fraction of CFS periods over the steady window

Step 3, backlog model. The function fluid() replays the measured allocation of each tenant-run through a simple
backlog model and adds two model columns, which are not measurements:
  t_rec_fluid   recovery time given by the model (s)
  w_main_pred   share of main-window bins that the model marks as served

Output: eda/recovery.csv. The paper's step figure (Fig. 4, fig_step.pdf) plots w_steady against h_eff.
The script also prints the fit, a summary per scenario, arm and tenant, and a comparison of the model with the
measured values.
Usage (from e1b/): python eda_recovery.py
"""
import numpy as np, pandas as pd, os
from analyze_h import HERE

# 10 s bins of the cap-regime runs of calibration, Overload and Near capacity.
b = pd.read_csv(os.path.join(HERE, "eda/bins10.csv"))
b = b[(b.regime == "cap") & b.scenario.isin(["H0", "H1", "H2"])].copy()
b["w"] = b.within / b.sent  # within-SLO share of the bin: requests within the SLO over requests sent
b["rps"] = b.sent / 10      # request rate of the bin (requests/s); a bin is 10 s long
# Scenario time (s) at which each tenant's request rate steps up.
ARR = {"a": 0, "b": 120, "c": 240}

# Need fit. Bins used: t = 450-780 s, at least 99% of the bin's requests within the SLO, throttled in fewer than
# 20% of CFS periods, and a CPU sample present. app_cpu is in cores, so it is multiplied by 1000 to obtain m.
# Model: app_cpu (m) = k x rps + c0, with k in ms of CPU per request and c0 in m.
s = b[(b.bin >= 450) & (b.bin < 780) & (b.w >= 0.99) & (b.thr_frac < 0.2) & b.app_cpu.notna()]
k, c0 = np.polyfit(s.rps, s.app_cpu * 1000, 1)
print(f"CPU model from {len(s)} steady served bins: app_cpu_m = {k:.3f} ms x rps + {c0:.1f} m")

# One row per run and tenant.
rows = []
for (sc, arm, rep, ten), g in b.groupby(["scenario", "arm", "rep", "tenant"]):
    g = g.sort_values("bin").set_index("bin")
    t0 = ARR[ten]  # time of this tenant's step (s)
    # Request rate after the step: median over the bins from 30 s after the step to t = 780 s.
    rate = g.loc[(g.index >= t0 + 30) & (g.index < 780), "rps"].median()
    need = k * rate + c0  # fitted CPU need (m)
    # Settled allocation: median applied CPU over t = 400-780 s (m).
    alloc = g.loc[(g.index >= 400) & (g.index < 780), "applied_m"].median()
    after = g[(g.index >= t0) & (g.index < 780)]  # bins from the step to the end of the window
    # Backlog built while the allocation lags the need. Walk the bins from the step. Stop at the first bin after
    # the step bin whose applied CPU is at least the settled allocation minus 1 m. Before that, each bin adds
    # max(0, need - applied) x 10 s, converted from m x s to CPU-seconds by the division by 1000.
    bl, settled_at = 0.0, np.nan
    for t, r in after.iterrows():
        nd = k * r.rps + c0  # need at this bin's own rate (m)
        if r.applied_m >= min(need, alloc) - 1 and t > t0 and r.applied_m >= alloc - 1:
            settled_at = t
            break
        bl += max(0.0, nd - r.applied_m) * 10 / 1000
    # Measured recovery time. A bin counts as served when its within-SLO share is at least 0.95.
    ok = (after.w >= 0.95).values[::-1]
    run_ok = np.cumprod(ok)[::-1]  # 1 where this and all later bins are >= 0.95
    idx = np.where(run_ok == 1)[0]
    t_rec = float(after.index[idx[0]] - t0) if len(idx) else np.inf
    spare = alloc - need  # CPU above the need once the allocation has settled (m)
    # t_drain_pred: time to work off the backlog with the spare CPU (s); spare / 1000 is in cores.
    # w_main and w_steady: requests within the SLO over requests sent, for t >= 300 s and t >= 600 s (up to 780 s).
    rows.append(dict(scenario=sc, arm=arm, rep=rep, tenant=ten, rate=rate, need_m=need, alloc_m=alloc, h_eff=alloc / need,
                     lag_s=settled_at - t0, backlog_cpus=bl, spare_m=spare,
                     t_drain_pred=bl / (spare / 1000) if spare > 0 else np.inf, t_rec=t_rec,
                     w_main=after.loc[(after.index >= 300), "within"].sum() / after.loc[(after.index >= 300), "sent"].sum(),
                     w_steady=after.loc[(after.index >= 600), "within"].sum() / after.loc[(after.index >= 600), "sent"].sum(),
                     thr_steady=after.loc[(after.index >= 600), "thr_frac"].mean()))
R = pd.DataFrame(rows)
R.to_csv(os.path.join(HERE, "eda/recovery.csv"), index=False)
pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 300)
# Printed summary: medians over the runs of each scenario, arm and tenant.
print(R.groupby(["scenario", "arm", "tenant"]).agg(n=("rep", "size"), h_eff=("h_eff", "median"), lag=("lag_s", "median"),
      backlog=("backlog_cpus", "median"), spare=("spare_m", "median"), pred=("t_drain_pred", "median"),
      t_rec=("t_rec", "median"), t_rec_min=("t_rec", "min"), t_rec_max=("t_rec", "max"), w_main=("w_main", "median"),
      w_steady=("w_steady", "median"), thr_steady=("thr_steady", "median")).round(3).to_string())

# --- Backlog model on the measured allocation trajectory (10 s bins; no loss: timed-out work is still done) ---
def fluid(g, t0, dt=10):
    """Replay one tenant-run through the backlog model.

    The backlog Q (CPU-seconds) grows by (need - applied) x dt in every bin and cannot fall below zero.
    No work is dropped: a request that times out still has to be processed.

    g:  10 s bins of one run and tenant, indexed by bin start (s), with the columns rps and applied_m (m).
    t0: time of the tenant's step (s).
    dt: bin length (s).
    Returns a list of (bin start in s, backlog in CPU-seconds at the end of the bin) for t0 <= t < 780.
    """
    Q, out = 0.0, []
    for t, r in g[(g.index >= t0) & (g.index < 780)].iterrows():
        # Capacity of the bin is the applied CPU (m). A bin without an arbiter sample (NaN, which is not equal
        # to itself) is given 250 m, the initial CPU request of the pods.
        cap = r.applied_m if r.applied_m == r.applied_m else 250.0
        Q = max(0.0, Q + (k * r.rps + c0 - cap) * dt / 1000)
        out.append((t, Q))
    return out

# Model values per run and tenant, from the measured allocation and request rate.
F = []
for (sc, arm, rep, ten), g in b.groupby(["scenario", "arm", "rep", "tenant"]):
    g = g.sort_values("bin").set_index("bin")
    t0 = ARR[ten]
    q = fluid(g, t0)
    qs = dict(q)  # backlog by bin start; not used below
    # A bin is marked as served if and only if the model's backlog is empty at its end.
    srv = [(t, Q <= 0) for t, Q in q]
    last_bad = max([t for t, ok in srv if not ok], default=None)
    # Recovery time of the model: end of the last bin with a backlog, relative to the step. It is 10 s (one bin)
    # when no bin has a backlog, and infinite when the last bin of the window (t = 770 s) still has one.
    t_pred = (last_bad + 10 - t0) if last_bad is not None else 10.0
    if last_bad is not None and last_bad >= 770:
        t_pred = np.inf
    main = [ok for t, ok in srv if 300 <= t < 780]  # main window, t = 300-780 s
    F.append(dict(scenario=sc, arm=arm, rep=rep, tenant=ten, t_rec_fluid=t_pred, w_main_pred=float(np.mean(main))))
F = pd.DataFrame(F)
# Add the model columns to the table and write it again, now complete.
R = R.merge(F, on=["scenario", "arm", "rep", "tenant"])
R.to_csv(os.path.join(HERE, "eda/recovery.csv"), index=False)

# Printed comparison of the model with the measurements.
# First, the tenant-runs in which both the measured and the model recovery time are finite.
fin = R[np.isfinite(R.t_rec) & np.isfinite(R.t_rec_fluid)]
print("\nfluid model vs measured recovery (finite cases):", len(fin), "tenant-runs")
print(fin.groupby(["scenario", "arm", "tenant"])[["h_eff", "t_rec_fluid", "t_rec", "w_main_pred", "w_main"]].median().round(3).to_string())
# Then the error of the model's main-window share over all tenant-runs, and the 8 largest errors.
print("\nall tenant-runs: |w_main_pred - w_main| median %.3f, max %.3f; corr %.3f" % (
    (R.w_main_pred - R.w_main).abs().median(), (R.w_main_pred - R.w_main).abs().max(), np.corrcoef(R.w_main_pred, R.w_main)[0, 1]))
print(R.assign(err=(R.w_main_pred - R.w_main)).sort_values("err", key=abs, ascending=False).head(8)[
      ["scenario", "arm", "rep", "tenant", "h_eff", "t_rec_fluid", "t_rec", "w_main_pred", "w_main"]].round(3).to_string(index=False))
