#!/usr/bin/env python3
"""Analysis of the Near capacity experiment (scenario H2; runs produced by run_h2.sh).

Usage (from e1b/): python analyze_h2.py [run_dir ...]   (default: every data/H2_*_r*)
Outputs (in e1b/): summary_h2_runs.csv and summary_h2_tenants.csv, and printed tables for each window.

The script calls analyze_h.analyse() for every run, so the windows (main: t = 300-780 s, arrival: t = 0-300 s),
the latency threshold of 50 ms and the served criterion (within-SLO share >= 0.95) are the same as for the
Overload runs, and the two output files have the columns described in analyze_h.py plus the column "arm". It
does not call analyze_h.main(), so the files summary_h_*.csv are left unchanged. The design of this experiment
and the predicted allocations in PRED were fixed before the runs.

Arms: analyze_h removes the TAG from the policy label, which would merge the Max-min arm and the Kubelet-only
arm (both run P3rec). The column "arm" therefore holds the full policy field of the directory name:
  P2rec-cap = Pro-rata, P3rec-cap = Max-min, P7rec-cap = First-come, P3rec-kubelet = Kubelet-only.

Printed for each window:
  per run             worst_within, served, goodput, deferred_s, throttled, busy
  served-set count    how often each set of served tenants (for example "abc"; "-" = none) occurs over the
                      repetitions of an arm
  per arm and tenant  median over the repetitions of within_slo (with minimum and maximum), p50, p99, success,
                      applied_m and deferred_s; pred_m, the predicted allocation (m); and applied/real, the
                      applied CPU divided by the offered load
"""
import glob, os, sys
import pandas as pd
from analyze_h import analyse, HERE

# Predicted CPU allocation in m for the tenants (a, b, c) of each arm. The values were computed offline before
# the runs with policies.allocate and policies.finalize_multi; for the Kubelet-only arm they are the demands of
# a and c and the initial request of 250 m for b.
PRED = {
    "P2rec-cap": (1473, 1000, 526), "P3rec-cap": (1187, 1187, 625), "P7rec-cap": (1750, 1000, 250),
    "P3rec-kubelet": (1750, 250, 625),
}
# Offered load per tenant in m: 140, 95 and 50 requests/s at 10 ms of CPU per request.
REAL = {"a": 1400, "b": 950, "c": 500}


def arm(run):
    """Arm of a run: the policy field of its directory name including the TAG, for example P3rec-kubelet."""
    return os.path.basename(run.rstrip("/")).split("_")[1]


def main():
    """Analyse the H2 run directories, write the two summary files and print the tables.

    Input:  run directories given on the command line (default: all data/H2_*_r* next to this script).
    Output: summary_h2_runs.csv (one row per run and window) and summary_h2_tenants.csv (one row per run,
            window and tenant) next to this script; three printed tables per window.
    """
    runs = sys.argv[1:] or sorted(glob.glob(os.path.join(HERE, "data/H2_*_r*")))
    # Run-level rows R and tenant-level rows T of all runs, each tagged with its arm.
    R, T = [], []
    for r in runs:
        rr, tt = analyse(r)
        for x in rr + tt:
            x["arm"] = arm(r)
        R += rr
        T += tt
    R, T = pd.DataFrame(R), pd.DataFrame(T)
    R.to_csv(os.path.join(HERE, "summary_h2_runs.csv"), index=False)
    T.to_csv(os.path.join(HERE, "summary_h2_tenants.csv"), index=False)
    pd.set_option("display.width", 250)
    for w in ("main", "arrival"):
        Rw, Tw = R[R.window == w], T[T.window == w]
        print(f"\n== {w} window: per run ==")
        print(Rw[["arm", "rep", "worst_within", "served", "goodput", "deferred_s", "throttled", "busy"]]
              .sort_values(["arm", "rep"]).round(4).to_string(index=False))
        # Served set of each run: the letters of the tenants with a within-SLO share of at least 0.95, joined in
        # alphabetical order; "-" for a run in which no tenant is served.
        ss = (Tw[Tw.within_slo >= 0.95].groupby(["arm", "rep"]).tenant.apply(lambda s: "".join(sorted(s)))
              .reindex(pd.MultiIndex.from_frame(Rw[["arm", "rep"]]), fill_value="-"))
        print(f"\n== {w} window: served-set frequency over reps ==")
        print(ss.reset_index().groupby("arm").tenant.value_counts().to_string())
        print(f"\n== {w} window: per tenant, median over reps (min-max) ==")
        # Per arm and tenant: number of runs n and medians over the repetitions.
        g = Tw.groupby(["arm", "tenant"])
        out = pd.DataFrame({
            "n": g.size(),
            "within": g.within_slo.median(), "within_min": g.within_slo.min(), "within_max": g.within_slo.max(),
            "p50": g.p50.median(), "p99": g.p99.median(), "success": g.success.median(),
            "applied_m": g.applied_m.median() if "applied_m" in Tw else None,
            "deferred_s": g.deferred_s.median() if "deferred_s" in Tw else None,
        }).reset_index()
        # Predicted allocation of the arm and tenant (m), empty for an arm or tenant without a prediction.
        out["pred_m"] = [PRED.get(a, (None,) * 3)["abc".index(t)] if t in "abc" else None for a, t in zip(out.arm, out.tenant)]
        # Applied CPU relative to the offered load of the tenant.
        out["applied/real"] = out.applied_m / out.tenant.map(REAL)
        print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    main()
