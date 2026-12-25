#!/usr/bin/env python3
"""Build tidy per-interval tables from the raw run folders.

For every run and tenant, the request log, the arbiter log and the Prometheus export are cut into bins of scenario
time t. Scenario time is the load generator's clock minus 60 s (the same convention as analyze_h.py), so tenant a's
demand step is at t = 0 s. The run folders are only read, never changed.

Inputs, per run folder data/<scenario>_<arm>_<demand>_r<repetition>/:
  scenario.json   run settings (CPU regime, proxy on or off)
  run.log         start time of the load generator (read by analyze_h.offset)
  latency.csv     one row per request sent: send time (unix s), service, latency (ms), success flag
  arbiter.csv     periodic samples per service: oracle demand, applied CPU (m), resize status
  prom.csv        Prometheus samples per pod and container: CPU use and CFS throttling (optional)

Output, 10 s table: one row per run, tenant and 10 s bin, with the columns
  tenant, bin          tenant letter (a, b, c) and start of the bin in scenario time (s)
  sent, ok             requests sent in the bin, and those answered successfully
  within               requests answered successfully within the 50 ms SLO
  p50, p90, p99, max   latency of the successful requests (ms)
  run, scenario, arm, rep, regime, proxy   identification of the run
  applied_m            CPU applied to the tenant, mean of the arbiter samples in the bin (m)
  oracle_m             oracle CPU demand logged by the arbiter, mean over the bin (m)
  status               resize status values logged in the bin, sorted and joined by commas
  app_cpu              CPU used by the "app" container (cores), summed over the tenant's pods
  proxy_cpu            CPU used by the "linkerd-proxy" container (cores), summed over the tenant's pods
  thr_frac             fraction of CFS periods in which the "app" container was throttled, maximum over the pods
Output, 1 s table: one row per run, tenant and 1 s bin, with the columns tenant, bin, sent, ok, within, p50, p99, max
and the identification of the run.

Files written:
  eda/bins10.csv, eda/bins1.csv   calibration (H0), Overload (H1) and Near-capacity (H2) runs
  eda/bins10_val.csv              validation runs (V90, V100), with --val

Usage (from e1b/): python eda_build.py [--val] [run_dir ...]
  Without run folders the default is data/H0_*, data/H1_* and data/H2_*, or data/V90_* and data/V100_* with --val.
"""
import glob, json, os, sys
import numpy as np
import pandas as pd
from analyze_h import offset, HERE

# Folder that receives the output tables (e1b/eda).
OUT = os.path.join(HERE, "eda")


def label(lbl, key):
    """Return the value of one label from a Prometheus label string.

    lbl: label string of the form "key1=value1;key2=value2" (column "labels" of prom.csv).
    key: name of the label to look up.
    Returns the value as a string, or None when the label is absent.
    """
    for kv in str(lbl).split(";"):
        if kv.startswith(key + "="):
            return kv.split("=", 1)[1]
    return None


def build(run):
    """Bin the logs of one run.

    run: path of a run folder named <scenario>_<arm>_<demand>_r<repetition>.
    Returns (b10, b1): two pandas DataFrames with one row per tenant and bin, for 10 s bins and 1 s bins.
    The columns are listed in the module docstring. Latencies are in ms, applied_m and oracle_m in m,
    app_cpu and proxy_cpu in cores.
    """
    # Run identification from the folder name: scenario, arm (rule and regime), demand source, repetition.
    name = os.path.basename(run.rstrip("/"))
    sc, pol, dem, rep = name.split("_")[0], name.split("_")[1], name.split("_")[2], int(name.split("_r")[-1])
    scn = json.load(open(f"{run}/scenario.json"))
    start = offset(run)  # start of the load generator, unix seconds

    # Request log. Scenario time t = send time - start - 60 s.
    lat = pd.read_csv(f"{run}/latency.csv")
    lat["t"] = lat.t_send_unix - start - 60
    lat["tenant"] = lat.svc.str.lower()
    # A request is within the SLO when it succeeded and took at most 50 ms.
    lat["within"] = (lat.ok == 1) & (lat.latency_ms <= 50)
    # Columns that identify the run. Runs whose scenario.json lacks these keys get the defaults "weight" and "on".
    meta = dict(run=name, scenario=sc, arm=pol, rep=rep, regime=scn.get("cpu_regime", "weight"),
                proxy=scn.get("linkerd_proxy", "on"))

    # Request counts and latency percentiles per tenant and bin, for bin widths bw of 10 s and 1 s.
    out10, out1 = [], []
    for bw, out in ((10, out10), (1, out1)):
        lat["bin"] = (lat.t // bw * bw).astype(int)  # start of the bin (s)
        g = lat.groupby(["tenant", "bin"])
        okl = lat[lat.ok == 1].groupby(["tenant", "bin"]).latency_ms  # latencies of successful requests only
        df = pd.DataFrame({"sent": g.size(), "ok": g.ok.sum(), "within": g.within.sum(),
                           "p50": okl.quantile(.5), "p99": okl.quantile(.99), "max": okl.max()}).reset_index()
        if bw == 10:
            # p90 is added to the 10 s table only, aligned on (tenant, bin).
            df["p90"] = okl.quantile(.9).reindex(pd.MultiIndex.from_frame(df[["tenant", "bin"]])).values
        for k, v in meta.items():
            df[k] = v
        out.append(df)
    b10 = out10[0]

    # Arbiter log: applied CPU and oracle demand per tenant, averaged over each 10 s bin.
    # t_lg is the load generator's clock in seconds, so scenario time is t_lg - 60.
    arb = pd.read_csv(f"{run}/arbiter.csv")
    arb["t"] = arb.t_lg - 60
    arb["tenant"] = arb.svc.str.replace("svc-", "")
    arb["bin"] = (arb.t // 10 * 10).astype(int)
    a = arb.groupby(["tenant", "bin"]).agg(applied_m=("applied_m", "mean"), oracle_m=("oracle_m", "mean"),
                                          status=("status", lambda s: ",".join(sorted(set(map(str, s)))))).reset_index()
    b10 = b10.merge(a, on=["tenant", "bin"], how="left")

    # Prometheus export, when present: CPU use (cores) and throttled fraction of CFS periods per container.
    if os.path.exists(f"{run}/prom.csv"):
        p = pd.read_csv(f"{run}/prom.csv")
        p = p[p.series.isin(["pod_cpu_cores", "pod_cfs_throttled_frac"])].copy()
        p["container"] = p.labels.map(lambda l: label(l, "container"))
        p["pod"] = p.labels.map(lambda l: label(l, "pod"))
        # Keep the pods of the test services. Their names start with "svc-<tenant>-".
        p = p[p.pod.fillna("").str.startswith("svc-")]
        p["tenant"] = p.pod.str.split("-").str[1]
        p["t"] = p.t_unix - start - 60
        p["bin"] = (p.t // 10 * 10).astype(int)
        # CPU use: sum over the tenant's pods (and over the samples in the bin), one column per container.
        cpu = p[p.series == "pod_cpu_cores"].groupby(["tenant", "container", "bin"]).value.sum().unstack("container")
        cpu = cpu.rename(columns={"app": "app_cpu", "linkerd-proxy": "proxy_cpu"})
        # Throttled fraction of the application container: maximum over the tenant's pods.
        thr = p[(p.series == "pod_cfs_throttled_frac") & (p.container == "app")].groupby(["tenant", "bin"]).value.max()
        b10 = b10.merge(cpu[[c for c in ("app_cpu", "proxy_cpu") if c in cpu]].reset_index(), on=["tenant", "bin"], how="left")
        b10 = b10.merge(thr.rename("thr_frac").reset_index(), on=["tenant", "bin"], how="left")
    return b10, out1[0]


def main():
    """Bin every selected run and write the tables to eda/.

    Reads the command line (see the module docstring). A run folder that cannot be processed is reported
    with "skip" and left out. Prints the number of runs written.
    """
    # "--val" builds the 10 s bins of the validation runs (load 0.90 and 1.00) into eda/bins10_val.csv.
    # Without it, the bins of the calibration, Overload and Near-capacity runs go to eda/bins10.csv and eda/bins1.csv.
    args = sys.argv[1:]
    val = bool(args) and args[0] == "--val"
    if val:
        args = args[1:]
        default = sorted(glob.glob(os.path.join(HERE, "data/V90_*_r*")) + glob.glob(os.path.join(HERE, "data/V100_*_r*")))
    else:
        default = sorted(glob.glob(os.path.join(HERE, "data/H[012]_*_r*")))
    # Run folders named on the command line replace the default list.
    runs = args or default
    os.makedirs(OUT, exist_ok=True)
    B10, B1 = [], []
    for r in runs:
        try:
            b10, b1 = build(r)
        except Exception as e:
            # A run folder that raises an error (for example a missing file) is skipped.
            print("skip", r, e)
            continue
        B10.append(b10)
        B1.append(b1)
    if val:
        pd.concat(B10).to_csv(os.path.join(OUT, "bins10_val.csv"), index=False)
    else:
        pd.concat(B10).to_csv(os.path.join(OUT, "bins10.csv"), index=False)
        pd.concat(B1).to_csv(os.path.join(OUT, "bins1.csv"), index=False)
    print(len(B10), "runs")


if __name__ == "__main__":
    main()
