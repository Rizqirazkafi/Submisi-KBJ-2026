#!/usr/bin/env python3
"""Analysis of the status quo experiment (stock VPA path, services A and B; runs produced by run_arm.sh).

For each run directory data/<arm>_r<rep>/ that contains arbiter.csv, latency.csv and loadgen.log:
  - CPU allocation per service over time (request applied by the kubelet, request in the pod spec, VPA
    target) and CPU usage                                              -> figures/<run>_alloc.png
  - 95th-percentile latency per service in 30 s bins                   -> figures/<run>_latency.png
  - one summary row per run: allocation gap and time to parity in the equal-demand window, time with a
    Deferred resize, latency and success rate                          -> summary.csv

Arms (first part of the directory name):
  inplace       stock VPA with updateMode InPlace
  iporrecreate  stock VPA with updateMode InPlaceOrRecreate
  arbiter       VPA in mode Off; arbiter.py applies each VPA target to its pod directly

Time axis: analysis time t = load generator clock - 60 s of warm-up. Service A steps to high load at t = 0 and
service B at t = 180 s. Both services have the same high demand for t in [180, 780) s, called the equal-demand
window below.
Parity: the first t >= 180 s after which |allocation of A - allocation of B| <= PARITY_TOL_M for the rest of
the equal-demand window.
Units: CPU in millicores (m) in the CSV columns named *_m and in cores on the figure axes; time in seconds;
latency in milliseconds.

Usage: python analyze.py   (no arguments; reads data/, writes figures/ and summary.csv next to this file)
"""
import glob, os, sys
import pandas as pd
import matplotlib
matplotlib.use("Agg")  # file output only, no display needed
import matplotlib.pyplot as plt

# Folder of this script; all inputs and outputs are located relative to it.
HERE = os.path.dirname(os.path.abspath(__file__))
# EQ0, EQ1      start and end of the equal-demand window (s, analysis time)
# Q             time quantum in which the parity delay is also expressed (s): the VPA recommender interval,
#               the slowest control loop that changes a target
# PARITY_TOL_M  the two allocations count as equal when they differ by at most this many millicores
# WARMUP        warm-up before service A steps up (s); analysis time = load generator clock - WARMUP
EQ0, EQ1, Q, PARITY_TOL_M, WARMUP = 180, 780, 60, 150, 60
# Line colour of each service in the figures.
COL = {"svc-a": "#2a6fdb", "svc-b": "#e0702a"}


def load(run):
    """Read the samples of one run and put them on the analysis time axis.

    Input:  run, path of a run directory.
    Output: (ar, la).
      ar  arbiter.csv: one row per pod per 5 s sample with the VPA target (desired_m), the CPU request in the
          pod spec (spec_m), the CPU request applied by the kubelet (applied_m), the CPU usage (usage_m), all in
          m, and the resize status. A column t is added.
      la  latency.csv: one row per request with send time, service, latency_ms and ok (1 = answered with HTTP
          200). A column t is added and the service letters A and B are mapped to svc-a and svc-b.
    t is in seconds; t = 0 is the load generator start plus WARMUP.
    """
    # The START line of loadgen.log holds the start time of the load generator (unix seconds).
    start = None
    for line in open(os.path.join(run, "loadgen.log")):
        if line.startswith("START"):
            start = float(line.split()[1])
    t0 = start + WARMUP
    ar = pd.read_csv(os.path.join(run, "arbiter.csv"))
    ar["t"] = ar.t_unix - t0
    la = pd.read_csv(os.path.join(run, "latency.csv"))
    la["t"] = la.t_send_unix - t0
    la["svc"] = la.svc.map({"A": "svc-a", "B": "svc-b"})
    return ar, la


def parity_time(g):
    """Time at which the allocations of A and B become equal and stay equal.

    Input:  g, DataFrame indexed by t (s, equal-demand window only) with the columns svc-a and svc-b holding
            the applied CPU request in m.
    Output: t in s of the first sample after the last one whose gap |A - B| exceeds PARITY_TOL_M. EQ0 if no
            sample exceeds the tolerance. NaN if the last sample of the window still exceeds it, that is if
            parity is not reached within the window.
    """
    gap = (g["svc-a"] - g["svc-b"]).abs()
    bad = gap[gap > PARITY_TOL_M]
    if bad.empty:
        return float(EQ0)
    last_bad = bad.index.max()
    after = gap[gap.index > last_bad]
    return float(after.index.min()) if not after.empty else float("nan")


def analyze(run):
    """Draw the two figures of one run and return its summary row.

    Input:  run, path of a run directory named <arm>_r<rep>.
    Output: dict with one value per column of summary.csv. The suffix _eq marks values taken over the
            equal-demand window.
      run, arm, rep                    directory name and its two parts
      mean_alloc_A_eq_m, mean_alloc_B_eq_m          mean applied CPU request (m)
      alloc_A_at_eq_start_m, alloc_B_at_eq_start_m  applied CPU request at t = EQ0 (m)
      cum_alloc_gap_A_minus_B_cpu_s    sum over the window of (A - B) x 5 s (CPU-seconds)
      parity_t_s                       result of parity_time() (s)
      parity_after_eq_s, parity_after_eq_quanta     the same counted from EQ0, in s and in units of Q
      deferred_A_s, deferred_B_s       time with resize status Deferred over the whole run (s)
      deferred_A_eq_s, deferred_B_eq_s the same within the window (s)
      p95_A_eq_ms, p95_B_eq_ms         95th-percentile latency (ms)
      p95_gap_B_minus_A_ms             difference of the two (ms)
      ok_rate_A_eq, ok_rate_B_eq       share of requests with ok = 1
      pods_seen_A, pods_seen_B         number of distinct pod names seen for the service
      B_no_running_pod_eq_s            time within the window in which B had no allocation (s)
      latency_rows, arbiter_ticks      number of requests and number of 5 s sample times in the inputs
    Side effects: writes figures/<run>_alloc.png and figures/<run>_latency.png.
    """
    name = os.path.basename(run)
    arm, rep = name.rsplit("_r", 1)
    ar, la = load(run)
    # Snap the sample times to the 5 s sampling grid, then keep one row per (tick, service). In the recreate
    # arm a service can have two pods for a short time; the larger value is taken.
    ar["tick"] = (ar.t / 5).round() * 5
    al = ar.groupby(["tick", "svc"]).agg(applied_m=("applied_m", "max"), spec_m=("spec_m", "max"),
                                         desired_m=("desired_m", "max"), usage_m=("usage_m", "max"),
                                         limit_m=("limit_m", "max")).reset_index()
    # Resize status per (tick, service): Deferred if any pod of the service reports it, else the first status.
    st = ar.groupby(["tick", "svc"]).status.agg(lambda s: "Deferred" if "Deferred" in set(s) else s.iloc[0]).reset_index()

    # Figure 1. Top panel: applied request, spec request and VPA target per service (cores). Bottom panel: CPU
    # usage per service (cores). Ticks with status Deferred are marked above the budget line, at 3.15 cores for
    # A and 3.23 cores for B.
    fig, ax = plt.subplots(2, 1, figsize=(10, 7), sharex=True)
    for svc, d in al.groupby("svc"):
        ax[0].plot(d.tick, d.applied_m / 1000, color=COL[svc], lw=2, label=f"{svc} allocated (actuated request)")
        ax[0].plot(d.tick, d.spec_m / 1000, color=COL[svc], lw=1, ls="--", label=f"{svc} requested (spec)")
        ax[0].plot(d.tick, d.desired_m / 1000, color=COL[svc], lw=1, ls=":", label=f"{svc} VPA target")
        ax[1].plot(d.tick, d.usage_m / 1000, color=COL[svc], lw=1.5, label=f"{svc} usage")
        dd = st[(st.svc == svc) & (st.status == "Deferred")]
        ax[0].scatter(dd.tick, [3.15 + (0.08 if svc == "svc-b" else 0)] * len(dd), marker="|", color=COL[svc], s=30)
    # Grey band: equal-demand window. Vertical lines: step of A (t = 0) and step of B (t = EQ0).
    for a in ax:
        a.axvspan(EQ0, EQ1, color="0.92", zorder=0)
        a.axvline(0, color="0.5", lw=0.8)
        a.axvline(EQ0, color="0.5", lw=0.8)
        a.grid(alpha=0.3)
    # Mark with a cross, drawn at 0.02 cores, every tick at which a service has no pod with a non-zero applied
    # request.
    grid = range(int(al.tick.min()), int(al.tick.max()) + 1, 5)
    for svc in ["svc-a", "svc-b"]:
        have = set(al[(al.svc == svc) & (al.applied_m > 0)].tick.astype(int))
        miss = [t for t in grid if t not in have]
        if miss:
            ax[0].scatter(miss, [0.02] * len(miss), marker="x", color=COL[svc], s=12,
                          label=f"{svc} no Running pod (evicted/Pending)")
    # Horizontal line: the CPU request budget of the two services on the test node (3 cores).
    ax[0].axhline(3.0, color="k", lw=0.8, ls="-.")
    ax[0].text(EQ1, 3.0, " 3 CPU budget", va="bottom", fontsize=8)
    ax[0].set_ylabel("CPU (cores)")
    ax[0].legend(fontsize=7, ncol=2, loc="upper left")
    ax[0].set_title(f"{name}: allocation (ticks at top = Deferred); grey = equal high demand")
    ax[1].set_ylabel("usage (cores)")
    ax[1].set_xlabel("t (s), 0 = A bursts, 180 = B bursts")
    ax[1].legend(fontsize=7)
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "figures", f"{name}_alloc.png"), dpi=110)
    plt.close(fig)

    # Figure 2: 95th-percentile latency per service in 30 s bins, log scale. The column is called "minute" but
    # holds the start of a 30 s bin.
    la["minute"] = (la.t // 30) * 30
    p = la.groupby(["minute", "svc"]).latency_ms.quantile(0.95).unstack()
    fig, ax = plt.subplots(figsize=(10, 3.5))
    for svc in p.columns:
        ax.plot(p.index, p[svc], color=COL[svc], label=f"{svc} p95 (30 s bins)")
    ax.axvspan(EQ0, EQ1, color="0.92", zorder=0)
    ax.set_yscale("log")
    ax.set_ylabel("latency ms")
    ax.set_xlabel("t (s)")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    ax.set_title(f"{name}: p95 latency")
    fig.tight_layout()
    fig.savefig(os.path.join(HERE, "figures", f"{name}_latency.png"), dpi=110)
    plt.close(fig)

    # Summary over the equal-demand window. A service with no Running pod at a tick (evicted, or its
    # replacement still Pending) counts as an allocation of 0.
    eq = al[(al.tick >= EQ0) & (al.tick < EQ1)].pivot(index="tick", columns="svc", values="applied_m")
    eq = eq.reindex(range(EQ0, EQ1, 5)).fillna(0.0)
    cum_gap = float(((eq["svc-a"] - eq["svc-b"]) * 5 / 1000).sum())  # CPU-seconds
    pt = parity_time(eq) if not eq.empty else float("nan")
    le = la[(la.t >= EQ0) & (la.t < EQ1)]
    p95 = le.groupby("svc").latency_ms.quantile(0.95)
    okr = le.groupby("svc").ok.mean()
    # Time with status Deferred: number of 5 s ticks x 5 s, over the whole run and within the window.
    deferred = {s: 5 * int(((st.svc == s) & (st.status == "Deferred")).sum()) for s in ["svc-a", "svc-b"]}
    deferred_eq = {s: 5 * int(((st.svc == s) & (st.status == "Deferred") & (st.tick >= EQ0) & (st.tick < EQ1)).sum()) for s in ["svc-a", "svc-b"]}
    # Number of distinct pods per service; more than one means that the pod was replaced during the run.
    pods = ar.groupby("svc").pod.nunique()
    row = dict(run=name, arm=arm, rep=int(rep),
               mean_alloc_A_eq_m=round(eq["svc-a"].mean(), 1), mean_alloc_B_eq_m=round(eq["svc-b"].mean(), 1),
               alloc_A_at_eq_start_m=eq["svc-a"].iloc[0] if not eq.empty else None,
               alloc_B_at_eq_start_m=eq["svc-b"].iloc[0] if not eq.empty else None,
               cum_alloc_gap_A_minus_B_cpu_s=round(cum_gap, 1),
               parity_t_s=pt, parity_after_eq_s=pt - EQ0, parity_after_eq_quanta=round((pt - EQ0) / Q, 2),
               deferred_A_s=deferred["svc-a"], deferred_B_s=deferred["svc-b"],
               deferred_A_eq_s=deferred_eq["svc-a"], deferred_B_eq_s=deferred_eq["svc-b"],
               p95_A_eq_ms=round(p95.get("svc-a", float("nan")), 1), p95_B_eq_ms=round(p95.get("svc-b", float("nan")), 1),
               p95_gap_B_minus_A_ms=round(p95.get("svc-b", float("nan")) - p95.get("svc-a", float("nan")), 1),
               ok_rate_A_eq=round(okr.get("svc-a", float("nan")), 4), ok_rate_B_eq=round(okr.get("svc-b", float("nan")), 4),
               pods_seen_A=int(pods.get("svc-a", 0)), pods_seen_B=int(pods.get("svc-b", 0)),
               B_no_running_pod_eq_s=5 * int((eq["svc-b"] == 0).sum()),
               latency_rows=len(la), arbiter_ticks=int(ar.tick.nunique()))
    return row


def main():
    """Analyse every complete run directory under data/ and write summary.csv.

    A directory without arbiter.csv, latency.csv or loadgen.log is skipped. A run whose analysis raises an
    error is reported on stderr and left out. The summary table is also printed, one column per run.
    """
    os.makedirs(os.path.join(HERE, "figures"), exist_ok=True)
    rows = []
    for run in sorted(glob.glob(os.path.join(HERE, "data", "*_r*"))):
        if not all(os.path.exists(os.path.join(run, f)) for f in ["arbiter.csv", "latency.csv", "loadgen.log"]):
            print("skip (incomplete):", run)
            continue
        try:
            rows.append(analyze(run))
            print("ok:", run)
        except Exception as e:
            print("FAILED:", run, e, file=sys.stderr)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(HERE, "summary.csv"), index=False)
    with pd.option_context("display.width", 250, "display.max_columns", 50):
        print(df.T)


if __name__ == "__main__":
    main()
