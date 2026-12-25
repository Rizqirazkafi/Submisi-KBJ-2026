#!/usr/bin/env python3
"""Analysis of the validation experiment (scenarios V90 and V100; runs produced by run_val.sh).

Usage (from e1b/): python analyze_val.py [--dry] [run_dir ...]   (default: data/V90_*_r* and data/V100_*_r*)
Outputs (in e1b/): summary_val_runs.csv and summary_val_tenants.csv (not written with --dry), and printed
tables.

The script calls analyze_h.analyse() for every run, after adding a third window, steady = t in [600, 780) s,
to analyze_h.WINDOWS for this process only. The other windows (main: t = 300-780 s, arrival: t = 0-300 s), the
latency threshold of 50 ms and the columns are those of analyze_h.py. It does not call analyze_h.main(), so the
files summary_h_*.csv are left unchanged.

The measured runs are compared with the model predictions in eda/validation_predictions.csv, which
predict_validation.py wrote before the validation runs. The predictions are model output, not measurements.
Five predictions fixed before the runs are checked; V1 to V5 are the labels that this script prints:
  V1  the applied CPU (mean over the steady window) is within 5 m of the predicted allocation, for every
      tenant and run
  V2  the set of tenants served in the steady window equals the predicted set, for every run
  V3  position of the step between served and not served, in the steady window: tenant a under Max-min at V90
      and tenant c under Pro-rata at V100 have a within-SLO share <= 0.05; tenants a and b under Pro-rata at
      V100 have a within-SLO share >= 0.95
  V4  the main-window within-SLO share lies inside the band predicted for lags of 10 to 20 s, widened by 0.10
      on each side, in at least 22 of the 24 tenant-runs
  V5  under Pro-rata the smallest main-window share over the tenants is higher at V90 than at V100 for every
      pairing of runs; under Max-min it is <= 0.01 at both loads
A tenant counts as served when its within-SLO share is at least 0.95.

Columns added to the tenant table (summary_val_tenants.csv):
  rule         Pro-rata or Max-min, from the policy label
  rate         requests sent per second in the window
  need_m       CPU needed at that rate according to the fitted model, K x rate + C0 (m)
  h_meas       measured headroom, applied_m / need_m
  alloc_pred, h_pred       predicted allocation (m) and predicted headroom, for a lag of 15 s
  main_pred, steady_pred   predicted within-SLO share in the main and in the steady window, for a lag of 15 s
  band_lo, band_hi         smallest and largest predicted main-window share over the lags 10, 15 and 20 s
"""
import glob, os, sys
import numpy as np, pandas as pd
import analyze_h
from analyze_h import analyse, HERE

# Fitted need model: need_m = K x rate + C0, with K in ms of CPU per request and C0 in m. These are the values
# of eda_model.py (the fit of eda_recovery.py), which predict_validation.py also uses.
K, C0 = 9.842, 12.5
# Steady window, t in [600, 780) s, added to the windows that analyze_h.analyse() evaluates.
analyze_h.WINDOWS["steady"] = (600, 780)
# Paper name of the two rules that the validation runs use.
RULE = {"P2rec": "Pro-rata", "P3rec": "Max-min"}


def main():
    """Analyse the validation runs, attach the model predictions and print the comparison.

    Input:  run directories given on the command line (default: all V90 and V100 runs under data/); the
            option --dry suppresses the two output files; eda/validation_predictions.csv.
    Output: summary_val_runs.csv and summary_val_tenants.csv next to this script (unless --dry). Printed: one
            table per tenant-run for the steady window and one for the main window, then the result of the
            checks V1 to V5. The checks are skipped if no prediction matches the runs.
    """
    args = [a for a in sys.argv[1:] if a != "--dry"]
    dry = "--dry" in sys.argv
    runs = args or sorted(glob.glob(os.path.join(HERE, "data/V90_*_r*")) + glob.glob(os.path.join(HERE, "data/V100_*_r*")))
    # P: predictions, one row per scenario, rule and lag.
    P = pd.read_csv(os.path.join(HERE, "eda/validation_predictions.csv"))
    # Run-level rows R and tenant-level rows T of all runs.
    R, T = [], []
    for r in runs:
        rr, tt = analyse(r)
        R += rr
        T += tt
    R, T = pd.DataFrame(R), pd.DataFrame(T)
    T["rule"] = T.policy.map(RULE)
    # Request rate = requests sent in the window / length of the window (requests/s).
    T["rate"] = T.sent / T.window.map({w: b - a for w, (a, b) in analyze_h.WINDOWS.items()})
    # CPU need at that rate (m) and measured headroom (applied CPU / need).
    T["need_m"] = K * T.rate + C0
    T["h_meas"] = T.applied_m / T.need_m
    # Attach the predictions of the same scenario and rule to every tenant row. The lag of 15 s gives the
    # predicted values; band_lo and band_hi are the minimum and maximum of the main-window prediction over the
    # lags 10, 15 and 20 s.
    rows = []
    for _, x in T.iterrows():
        p = P[(P.scenario == x.scenario) & (P.rule == x.rule)]
        d = dict(x)
        if len(p):
            t = x.tenant
            p15 = p[p.lag == 15].iloc[0]
            d.update(alloc_pred=p15[f"alloc_{t}"], h_pred=p15[f"h_{t}"], main_pred=p15[f"main_{t}"],
                     steady_pred=p15[f"steady_{t}"], band_lo=p[f"main_{t}"].min(), band_hi=p[f"main_{t}"].max())
        rows.append(d)
    T = pd.DataFrame(rows)
    if not dry:
        R.to_csv(os.path.join(HERE, "summary_val_runs.csv"), index=False)
        T.to_csv(os.path.join(HERE, "summary_val_tenants.csv"), index=False)
    pd.set_option("display.width", 250)
    # S: tenant rows of the steady window. Mn: tenant rows of the main window.
    S = T[T.window == "steady"].copy()
    Mn = T[T.window == "main"].copy()
    cols = ["scenario", "rule", "rep", "tenant", "rate", "applied_m", "alloc_pred", "h_meas", "h_pred", "within_slo", "p99"]
    print("== steady window t 600-780 (per tenant-run) ==")
    print(S[[c for c in cols if c in S] + [c for c in ["steady_pred"] if c in S]].round(3).to_string(index=False))
    print("\n== main window t 300-780 (per tenant-run) ==")
    print(Mn[[c for c in cols if c in Mn] + [c for c in ["main_pred", "band_lo", "band_hi"] if c in Mn]].round(3).to_string(index=False))
    if "alloc_pred" not in T or T.alloc_pred.isna().all():
        print("\n(no validation predictions match these runs; verdicts skipped)")
        return
    print("\n== verdicts on the predictions fixed before the runs ==")
    # V1: applied CPU in the steady window against the predicted allocation, tolerance 5 m.
    v1 = (S.applied_m - S.alloc_pred).abs()
    print(f"V1 allocation within 5 m: {int((v1 <= 5).sum())}/{len(v1)} tenant-runs (max |diff| {v1.max():.1f} m)")
    # V2: per run, the measured set of served tenants (within-SLO share >= 0.95 in the steady window) against
    # the predicted set; "-" stands for the empty set.
    ok2 = []
    for (sc, rule, rep), g in S.groupby(["scenario", "rule", "rep"]):
        meas = "".join(sorted(g[g.within_slo >= 0.95].tenant)) or "-"
        pred = "".join(sorted(g[g.steady_pred >= 0.95].tenant)) or "-"
        ok2.append(meas == pred)
        print(f"   V2 {sc} {rule} r{rep}: served {meas}, predicted {pred} -> {'OK' if meas == pred else 'MISS'}")
    print(f"V2 steady served set: {sum(ok2)}/{len(ok2)} runs")
    # V3: four (scenario, rule, tenant) cases next to the predicted step. "fail" expects a steady within-SLO
    # share <= 0.05, "served" expects >= 0.95.
    for sc, rule, t, want in (("V90", "Max-min", "a", "fail"), ("V100", "Pro-rata", "c", "fail"),
                              ("V100", "Pro-rata", "a", "served"), ("V100", "Pro-rata", "b", "served")):
        g = S[(S.scenario == sc) & (S.rule == rule) & (S.tenant == t)]
        ok = (g.within_slo <= 0.05) if want == "fail" else (g.within_slo >= 0.95)
        print(f"V3 {sc} {rule} {t} (h_pred {g.h_pred.iloc[0] if len(g) else float('nan'):.3f}, h_meas "
              f"{', '.join(f'{v:.3f}' for v in g.h_meas)}): steady {', '.join(f'{v:.4f}' for v in g.within_slo)} "
              f"-> predicted {want}: {int(ok.sum())}/{len(g)}")
    # V4: main-window within-SLO share inside the predicted band widened by 0.10 on each side.
    inband = (Mn.within_slo >= Mn.band_lo - 0.10) & (Mn.within_slo <= Mn.band_hi + 0.10)
    print(f"V4 main-window share inside model band +-0.10: {int(inband.sum())}/{len(Mn)} tenant-runs "
          f"(criterion >= 22 of 24); median |measured - lag-15 prediction| {(Mn.within_slo - Mn.main_pred).abs().median():.3f}")
    # V5: smallest main-window within-SLO share over the tenants of each run (W). Pro-rata: every V90 run above
    # every V100 run. Max-min: at most 0.01 in every run.
    W = Mn.groupby(["scenario", "rule", "rep"]).within_slo.min().reset_index()
    p90 = W[(W.scenario == "V90") & (W.rule == "Pro-rata")].within_slo
    p100 = W[(W.scenario == "V100") & (W.rule == "Pro-rata")].within_slo
    mm = W[W.rule == "Max-min"].within_slo
    print(f"V5 pro-rata worst main: V90 {list(p90.round(3))}, V100 {list(p100.round(3))} -> "
          f"{'OK' if len(p90) and len(p100) and p90.min() > p100.max() else 'MISS'}; "
          f"max-min worst main {list(mm.round(4))} -> {'OK' if len(mm) and mm.max() <= 0.01 else 'MISS'}")


if __name__ == "__main__":
    main()
