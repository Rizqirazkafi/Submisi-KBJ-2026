#!/usr/bin/env python3
"""Analysis of the division-rule comparison: calibration (H0) and Overload (H1) runs produced by run_b.sh.

Usage (from e1b/): python analyze_h.py [run_dir ...]   (default: every data/H0_*_r* and data/H1_*_r*)
Outputs (in e1b/): summary_h_runs.csv, summary_h_tenants.csv, summary_h_cells.csv, and a printed comparison.

The windows, measures and thresholds of this script were fixed before the runs.

Time: analysis time t = load generator clock - 60 s of warm-up. Two windows are evaluated:
  main     t in [300, 780) s, all tenants at their high rate
  arrival  t in [0, 300) s, the tenants step up one after another

Per tenant and window (summary_h_tenants.csv):
  sent            requests sent in the window
  success         share of the requests sent that were answered successfully (ok = 1)
  within_slo      within-SLO share: requests answered successfully within 50 ms, divided by the requests sent.
                  Timeouts and errors count as misses.
  within_slo_30, within_slo_100   the same with thresholds of 30 ms and 100 ms (sensitivity to the threshold)
  p50, p90, p99   latency percentiles of the successful requests (ms)
  p99_rel_P1      p99 divided by the p99 of the Static arm (P1rec) for the same scenario, regime, repetition,
                  window and tenant
  share           mean over the samples of min(1, applied CPU / demand), with demand = oracle demand x margin
  applied_m       mean CPU request applied by the kubelet (m)
  oracle_m        mean oracle demand x margin (m)
  deferred_s      time with a resize status that contains Deferred or Infeasible (s)
  restarts        largest restart count of the service container seen in the window

Per run and window (summary_h_runs.csv):
  worst_within    smallest within_slo over the tenants
  served          number of tenants with within_slo >= 0.95
  goodput         requests answered within the SLO divided by requests sent, over all tenants
  jain_share, min_share   Jain index and minimum of the tenants' share
  deferred_s, restarts    sums over the tenants
  worst_within_30, worst_within_100   worst_within with the thresholds of 30 ms and 100 ms
  credit_<tenant>         net credit of a tenant over t in [0, 780) s (CPU-seconds), see analyse()
  credit_disparity_cpus   largest minus smallest net credit (CPU-seconds)
  throttled       mean share of CFS periods in which the test node container was throttled
  busy            mean CPU use of the test node container (cores)
The columns scenario, policy (arm label without the TAG), regime (cap or weight) and rep identify the run.

Per cell (summary_h_cells.csv): a cell is one (regime, policy) pair of scenario H1. The file holds the median,
minimum, maximum and count over the repetitions of worst_within, served and goodput in the main window.

Noise floor: for each of these three measures, the range (maximum - minimum) over the calibration runs (H0) in
the main window. The printed comparison gives, per regime, the difference between the median of each policy and
the median of Max-min (P3rec), and marks it "> noise" only if its absolute value exceeds that range. The
printed text calls the calibration "A/A".
"""
import glob, json, os, re, sys
import numpy as np
import pandas as pd

# Folder of this script (e1b); run directories are read from its data/ subfolder.
HERE = os.path.dirname(os.path.abspath(__file__))
# Evaluation windows, name: (start, end) in s of analysis time; the end is exclusive.
WINDOWS = {"main": (300, 780), "arrival": (0, 300)}
# SLO_MS: latency threshold of the within-SLO share (ms). SLO_SENS: alternative thresholds (ms).
SLO_MS, SLO_SENS = 50.0, (30.0, 100.0)
# A tenant counts as served when its within-SLO share is at least this value.
SERVED = 0.95
# Run-level measures that are summarised per cell and compared with the noise floor.
PRIMARY = ["worst_within", "served", "goodput"]


def jain(x):
    """Jain fairness index (sum x)^2 / (n * sum x^2) of the values in x.

    NaN entries are dropped first. Returns NaN if no value is left or if all values are 0.
    """
    x = np.asarray([v for v in x if v == v], float)
    return float(x.sum() ** 2 / (len(x) * (x ** 2).sum())) if len(x) and (x ** 2).sum() > 0 else np.nan


def parse(run):
    """Split the name of a run directory, <scenario>_<policy>[-<TAG>]_<demand>_r<rep>.

    Input:  run, path of the run directory.
    Output: (name, scenario, policy, rep): the directory name, the scenario, the policy label without the TAG
            suffix (for example P3rec for P3rec-cap), and the repetition number as an integer.
    """
    name = os.path.basename(run.rstrip("/"))
    m = re.match(r"(?P<sc>[^_]+)_(?P<pol>[^_]+)_(?P<dem>[^_]+)_r(?P<rep>\d+)$", name)
    return name, m.group("sc"), m.group("pol").split("-")[0], int(m.group("rep"))  # strip regime TAG


def offset(run):
    """Start time of the load generator of a run, in unix seconds.

    Read from the line "loadgen START <unix time>" of run.log. If that line is missing, the median of
    t_unix - t_lg in arbiter.csv is used (t_lg is the time since the load generator start).
    """
    txt = open(f"{run}/run.log").read()
    m = re.search(r"loadgen START (\d+)", txt)
    if m:
        return float(m.group(1))
    a = pd.read_csv(f"{run}/arbiter.csv")
    return float((a.t_unix - a.t_lg).median())


def analyse(run):
    """Compute the measures of one run for every window in WINDOWS.

    Input:  run, path of a run directory with scenario.json, run.log and latency.csv. arbiter.csv (allocation
            columns) and host.csv (throttling and CPU use of the node) are used if present.
    Output: (runs, tenants), two lists of dicts: one row per window, and one row per window and tenant. The
            columns are described in the module docstring.

    Net credit (columns credit_<tenant>): over t in [0, 780) s, the sum of
    (min(demand, B / n) - applied CPU) x dt, in CPU-seconds, with B = 3000 m, n the number of tenants and
    demand = oracle demand x margin. A positive value means that the tenant was held below the smaller of its
    demand and the equal share. The same value is written to the rows of every window.
    """
    name, sc, pol, rep = parse(run)
    scn = json.load(open(f"{run}/scenario.json"))
    regime = scn.get("cpu_regime", "weight")
    # Demand seen by the rule = oracle demand x margin; 1.0 if scenario.json holds no margin.
    margin = float(scn.get("demand_margin", 1.0))
    start = offset(run)
    lat = pd.read_csv(f"{run}/latency.csv")
    lat["t"] = lat.t_send_unix - start - 60  # analysis time of each request (s)
    arb = pd.read_csv(f"{run}/arbiter.csv") if os.path.exists(f"{run}/arbiter.csv") else None
    host = pd.read_csv(f"{run}/host.csv") if os.path.exists(f"{run}/host.csv") else None
    meta = dict(run=name, scenario=sc, policy=pol, regime=regime, rep=rep)
    runs, tenants = [], []
    # Net credit per tenant over t in [0, 780) s (see the docstring). dt is the time since the previous sample
    # of the same service, limited to 15 s, so a gap in the samples counts as at most 15 s.
    credit = {}
    if arb is not None:
        A = arb[(arb.t_lg - 60 >= 0) & (arb.t_lg - 60 < 780)].sort_values("t_unix")
        fair = 3000.0 / max(1, A.svc.nunique())  # equal share of the 3000 m budget (m)
        for s, g in A.groupby("svc"):
            dt = g.t_unix.diff().fillna(0).clip(upper=15)
            credit[s.replace("svc-", "")] = float((((g.oracle_m * margin).clip(upper=fair) - g.applied_m) * dt).sum() / 1000)
    for w, (t0, t1) in WINDOWS.items():
        L = lat[(lat.t >= t0) & (lat.t < t1)]
        # One row per tenant in this window.
        rows = []
        for s, g in L.groupby("svc"):
            ok = g[g.ok == 1]
            # Latency measures. within_slo is taken over all requests sent, the percentiles over the
            # successful requests only.
            row = dict(meta, window=w, tenant=s.lower(), sent=len(g), success=len(ok) / max(1, len(g)),
                       within_slo=((g.ok == 1) & (g.latency_ms <= SLO_MS)).mean(),
                       p50=ok.latency_ms.quantile(.5) if len(ok) else np.nan,
                       p90=ok.latency_ms.quantile(.9) if len(ok) else np.nan,
                       p99=ok.latency_ms.quantile(.99) if len(ok) else np.nan)
            for x in SLO_SENS:
                row[f"within_slo_{int(x)}"] = ((g.ok == 1) & (g.latency_ms <= x)).mean()
            # Allocation measures from the observer samples of this tenant in the window.
            if arb is not None:
                A = arb[(arb.t_lg - 60 >= t0) & (arb.t_lg - 60 < t1) & (arb.svc == f"svc-{s.lower()}")]
                if len(A):
                    # share: applied CPU / demand per sample, capped at 1; a demand below 1 m is set to 1 m.
                    row["share"] = float((A.applied_m / (A.oracle_m * margin).clip(lower=1)).clip(upper=1).mean())
                    row["applied_m"] = float(A.applied_m.mean())
                    row["oracle_m"] = float(A.oracle_m.mean() * margin)
                    # deferred_s: number of samples with a pending resize x median sample interval (5 s if
                    # there is a single sample).
                    dt = float(A.t_unix.diff().median()) if len(A) > 1 else 5.0
                    st = A.status.fillna("").astype(str)
                    row["deferred_s"] = float((st.str.contains("Deferred|Infeasible", case=False)).sum() * dt)
                    row["restarts"] = int(A.restarts.fillna(0).max())
            rows.append(row)
        tenants += rows
        T = pd.DataFrame(rows)
        if T.empty:
            continue
        # One row for the run in this window.
        r = dict(meta, window=w, worst_within=T.within_slo.min(), served=int((T.within_slo >= SERVED).sum()),
                 goodput=float((T.within_slo * T.sent).sum() / max(1, T.sent.sum())),
                 jain_share=jain(T.get("share", [])), min_share=T["share"].min() if "share" in T else np.nan,
                 deferred_s=T["deferred_s"].sum() if "deferred_s" in T else np.nan,
                 restarts=T["restarts"].sum() if "restarts" in T else np.nan)
        for x in SLO_SENS:
            r[f"worst_within_{int(x)}"] = T[f"within_slo_{int(x)}"].min()
        if credit:
            r["credit_disparity_cpus"] = max(credit.values()) - min(credit.values())
            r.update({f"credit_{k}": v for k, v in credit.items()})
        # Test node container in this window: share of throttled CFS periods and CPU use in cores.
        if host is not None and "worker3_thr_frac" in host:
            H = host[(host.t_unix - start - 60 >= t0) & (host.t_unix - start - 60 < t1)]
            r["throttled"] = H.worker3_thr_frac.mean()
            r["busy"] = H.worker3_cpu.mean() if "worker3_cpu" in H else np.nan
        runs.append(r)
    return runs, tenants


def main():
    """Analyse the run directories, write the three summary files and print the comparison.

    Input:  run directories given on the command line (default: all H0 and H1 runs under data/).
    Output: summary_h_runs.csv, summary_h_tenants.csv and summary_h_cells.csv next to this script. Printed:
            the noise floor, the calibration runs, the cell table, and the difference of every policy from
            Max-min (P3rec) per regime.
    A run directory that cannot be analysed (for example an incomplete run) is reported and skipped.
    """
    runs = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, "data", "H[01]_*_r*")))
    R, T = [], []
    for run in runs:
        try:
            r, t = analyse(run)
        except Exception as e:  # incomplete run
            print(f"skip {run}: {e}")
            continue
        R += r
        T += t
    if not R:
        print("no runs")
        return
    R, T = pd.DataFrame(R), pd.DataFrame(T)
    # p99 relative to P1rec for the same scenario, regime, repetition, window and tenant (NaN without P1rec).
    ref = T[T.policy == "P1rec"].set_index(["scenario", "regime", "rep", "window", "tenant"]).p99
    T["p99_rel_P1"] = [row.p99 / ref.get((row.scenario, row.regime, row.rep, row.window, row.tenant), np.nan)
                       for row in T.itertuples()]
    R.to_csv(os.path.join(HERE, "summary_h_runs.csv"), index=False)
    T.to_csv(os.path.join(HERE, "summary_h_tenants.csv"), index=False)
    # Main window only from here on.
    M = R[R.window == "main"]
    # Noise floor: range of each primary measure over the calibration runs (NaN with fewer than 2 runs).
    aa = M[M.scenario == "H0"]
    noise = {m: (aa[m].max() - aa[m].min()) if len(aa) >= 2 else np.nan for m in PRIMARY}
    # Cells: median, minimum, maximum and number of repetitions per (regime, policy) of scenario H1.
    C = M[M.scenario == "H1"].groupby(["regime", "policy"])[PRIMARY].agg(["median", "min", "max", "count"])
    C.columns = ["_".join(c) for c in C.columns]
    C.to_csv(os.path.join(HERE, "summary_h_cells.csv"))
    pd.set_option("display.width", 220)
    pd.set_option("display.max_columns", 30)
    print("A/A noise (range over H0 runs):", {k: round(v, 4) for k, v in noise.items()}, f"n={len(aa)}")
    if not aa.empty:
        print(aa[["run", "regime"] + PRIMARY + ["busy", "throttled"]].round(4).to_string(index=False))
    if len(C):
        print(C.round(4).to_string())
        # Per regime: difference of medians between every policy and P3rec, flagged against the noise floor.
        for reg in C.index.get_level_values(0).unique():
            if (reg, "P3rec") not in C.index:
                continue
            for pol in C.loc[reg].index:
                if pol == "P3rec":
                    continue
                diffs = {m: C.loc[(reg, pol), f"{m}_median"] - C.loc[(reg, "P3rec"), f"{m}_median"] for m in PRIMARY}
                flag = {m: ("> noise" if noise[m] == noise[m] and abs(v) > noise[m] else "within noise")
                        for m, v in diffs.items()}
                print(f"{reg:6s} {pol:6s} - P3rec:", {m: (round(v, 4), flag[m]) for m, v in diffs.items()})


if __name__ == "__main__":
    main()
