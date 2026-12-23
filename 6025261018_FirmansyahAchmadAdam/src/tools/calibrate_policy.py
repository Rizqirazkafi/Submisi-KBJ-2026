# tools/calibrate_policy.py
# Kalibrasi threshold SKIP/LOW/MEDIUM dari validation trace berlabel event.
#
# Prinsip:
#   IDLE   -> tindakan benar {SKIP, LOW}
#   ACTIVE -> tindakan benar {MEDIUM, HIGH}
#
# LOW threshold adalah batas utama idle-vs-active, dipilih untuk memaksimalkan
# balanced accuracy. SKIP dan MEDIUM membagi masing-masing kelas pada median
# sehingga keempat aksi tetap terwakili tanpa mengubah batas klasifikasi utama.
#
import argparse
import json

import numpy as np
import pandas as pd


def state_at(t, segs):
    for s in segs:
        if s["start"] <= t < s["end"]:
            return s["state"]
    return "idle"


def main():
    ap = argparse.ArgumentParser(description="Kalibrasi threshold policy")
    ap.add_argument("--csv", required=True, help="log validation arm utility")
    ap.add_argument("--meta", required=True)
    ap.add_argument("--interval", type=float, default=0.5)
    args = ap.parse_args()

    d = pd.read_csv(args.csv)
    meta = json.load(open(args.meta, encoding="utf-8"))
    duration = meta["duration_s"]
    t = pd.to_numeric(d.get("video_ts_ms"), errors="coerce") / 1000
    if t.isna().all():
        t = (pd.to_numeric(d["frame_id"]) - 1) * args.interval
    d["gt"] = [(state_at(float(x) % duration, meta["segments"])) for x in t]
    u = pd.to_numeric(d["utility"], errors="coerce")

    idle = u[d["gt"] == "idle"].dropna().to_numpy()
    active = u[d["gt"] == "active"].dropna().to_numpy()
    if not len(idle) or not len(active):
        raise SystemExit("Trace validation harus mengandung frame idle dan active")

    candidates = np.unique(np.concatenate([idle, active]))
    best = None
    for thr in candidates:
        idle_acc = np.mean(idle < thr)
        active_acc = np.mean(active >= thr)
        bal = (idle_acc + active_acc) / 2
        # tie-break: batas dengan margin terbesar ke median kedua kelas
        margin = min(thr - np.median(idle), np.median(active) - thr)
        key = (bal, margin)
        if best is None or key > best[0]:
            best = (key, float(thr), idle_acc, active_acc)

    t_low = round(best[1], 2)
    # SKIP membagi utility IDLE (median), harus < t_low.
    t_skip = round(min(np.median(idle), t_low - 0.01), 2)
    # MEDIUM membagi utility ACTIVE (median), harus > t_low.
    t_med = round(max(np.median(active), t_low + 0.01), 2)

    print("Distribusi utility validation:")
    print("  idle  : p10=%.3f p50=%.3f p90=%.3f" % tuple(np.percentile(idle, [10, 50, 90])))
    print("  active: p10=%.3f p50=%.3f p90=%.3f" % tuple(np.percentile(active, [10, 50, 90])))
    print()
    print("Threshold terkalibrasi:")
    print(f"  SKIP={t_skip:.2f}, LOW={t_low:.2f}, MEDIUM={t_med:.2f}")
    print(f"  balanced accuracy batas idle/active = {best[0][0]:.3f}")
    print(f"  idle accuracy={best[2]:.3f}, active accuracy={best[3]:.3f}")
    print()
    print("CLI:")
    print(f"  --thresholds SKIP={t_skip:.2f},LOW={t_low:.2f},MEDIUM={t_med:.2f}")


if __name__ == "__main__":
    main()
