#!/usr/bin/env python3
"""Find the SLO values, tie tolerances and time windows for which the ranking of the rules stays the same.

For every run the per-request log data/<run>/latency.csv is read and goodput is recomputed at every SLO value
s = 1, 2, ..., 1999 ms, that is, at every whole millisecond below the 2 s client timeout. Goodput at SLO s is the
share of all requests sent in the window that were answered successfully within s ms, as in analyze_h.py
(timeouts and errors are misses). This equals the request-weighted mean of the tenants' within-SLO shares.

Ranking. Within each scenario the rules are ranked on the median goodput over their runs. Two values tie when they
differ by at most the tolerance tau. The rank of a rule is 1 + the number of rules that are better by more than tau.

Reference ranking: window t = 300-780 s, SLO 50 ms, tau 0.01, as in the paper. The script reports
  for each tau in TAUS     the interval of SLO values around 50 ms in which the ranking equals the reference
  for each window in WINS  the same interval at tau 0.01
For the main window and tau 0.01 this interval is 12 to 1999 ms (see eda/slo_invariance_summary.txt).
The calibration runs are not used.

Outputs:
  eda/slo_invariance_summary.txt  the reference ranking and the intervals (also printed)
  eda/slo_invariance.csv          median goodput and rank per scenario and rule at selected SLO values,
                                  main window, tau 0.01
Usage (from e1b/): python slo_invariance.py
"""
import os, numpy as np, pandas as pd
from slo_sweep import runs, TIMEOUT
from analyze_h import offset, HERE

S = np.arange(1, 2000)  # SLO values examined: 1 to 1999 ms in steps of 1 ms
TAUS = [0.001, 0.002, 0.003, 0.005, 0.01, 0.02, 0.05, 0.1, 0.15, 0.2]  # tie tolerances on goodput; the paper uses 0.01
# Windows in scenario time (s), start included and end excluded. The first is the main window of the paper.
WINS = [(300, 780), (400, 780), (500, 780), (600, 780), (300, 600)]
I50 = int(np.where(S == 50)[0][0])  # position of the 50 ms SLO in S


def medians(data, w):
    """Median goodput per scenario-rule cell at every SLO value in S.

    data: list of (scenario name, rule name, request table) with one entry per run. The request table has the
          columns t (scenario time, s), ok (1 for a successful request) and latency_ms.
    w:    window (start, end) in scenario time (s).
    Returns a dict {(scenario, rule): array of len(S)} holding, for each SLO value, the median over the cell's
    runs of the share of requests sent in the window that succeeded within that SLO.
    """
    cells = {}
    for sc, rule, lat in data:
        L = lat[(lat.t >= w[0]) & (lat.t < w[1])]
        # Sorted latencies of the run, with failed requests set to infinity so that they never count as answered.
        c = np.sort(np.where(L.ok == 1, L.latency_ms, np.inf))
        # Number of requests with latency <= s, for every s in S at once, over the number of requests sent.
        cells.setdefault((sc, rule), []).append(np.searchsorted(c, S, side="right") / len(c))
    return {k: np.median(v, 0) for k, v in cells.items()}


def ranks(med, tau):
    """Rank the rules within each scenario at every SLO value.

    med: output of medians().
    tau: tie tolerance on goodput.
    Returns a dict {(scenario, rule): integer array of len(S)}. The rank is 1 + the number of other rules of the
    same scenario whose median goodput is higher by more than tau.
    """
    return {k: 1 + sum((med[j] - med[k] > tau) for j in med if j[0] == k[0] and j != k) for k in med}


def interval(r, ref):
    """Interval of SLO values around 50 ms in which the ranking equals the reference ranking.

    r:   output of ranks().
    ref: dict {(scenario, rule): reference rank}.
    Returns (lowest SLO, highest SLO) in ms of the unbroken run of SLO values that contains 50 ms and in which
    every rule has its reference rank, or None when the ranking already differs at 50 ms.
    """
    # same[i] is True when every cell has its reference rank at SLO value S[i].
    same = np.all([r[k] == ref[k] for k in r], axis=0)
    if not same[I50]:
        return None
    # Extend the interval from 50 ms downwards and upwards while the ranking stays equal to the reference.
    lo, hi = I50, I50
    while lo > 0 and same[lo - 1]:
        lo -= 1
    while hi < len(S) - 1 and same[hi + 1]:
        hi += 1
    return int(S[lo]), int(S[hi])


def main():
    """Load the request logs, compute the intervals and write the summary text and the CSV table."""
    # Request logs of all analysed runs except calibration, with scenario time t (s).
    data = []
    for d, n, sc, rule in runs():
        if sc == "Calibration":
            continue
        lat = pd.read_csv(f"{d}/latency.csv")
        lat["t"] = lat.t_send_unix - offset(d) - 60
        data.append((sc, rule, lat))
    # Reference ranking: main window, tau 0.01, SLO 50 ms.
    med0 = medians(data, WINS[0])
    ref = {k: v[I50] for k, v in ranks(med0, 0.01).items()}
    out = [f"reference ranking (300-780 s, 50 ms, tau 0.01): " + "; ".join(f"{k[0]}/{k[1]}={v}" for k, v in sorted(ref.items()))]
    # Sensitivity to the tie tolerance, main window.
    out.append("tau -> SLO interval (ms) around 50 ms with the reference ranking (None: differs at 50 ms)")
    for tau in TAUS:
        out.append(f"  tau {tau}: {interval(ranks(med0, tau), ref)}")
    # Sensitivity to the window, tau 0.01.
    out.append("window -> SLO interval at tau 0.01")
    for w in WINS:
        out.append(f"  {w}: {interval(ranks(medians(data, w), 0.01), ref)}")
    txt = "\n".join(out)
    print(txt)
    open(os.path.join(HERE, "eda/slo_invariance_summary.txt"), "w").write(txt + "\n")
    # Table of median goodput and rank at selected SLO values (ms), main window, tau 0.01.
    # S starts at 1 ms, so SLO value s is at position s - 1.
    r = ranks(med0, 0.01)
    keep = [5, 10, 12, 13, 20, 50, 100, 200, 500, 1000, 1500, 1999]
    pd.DataFrame([dict(scenario=k[0], rule=k[1], slo_ms=s, goodput=float(med0[k][s - 1]), rank=int(r[k][s - 1]))
                  for k in r for s in keep]).to_csv(os.path.join(HERE, "eda/slo_invariance.csv"), index=False)


if __name__ == "__main__":
    main()
