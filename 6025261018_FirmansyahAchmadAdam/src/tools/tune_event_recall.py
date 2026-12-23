# tools/tune_event_recall.py
# Kalibrasi ambang threshold AITS-Edge untuk mencapai Event Recall >= 90% (P2).
# Cepat dan ter-vektorisasi (numpy).
from pathlib import Path
import json
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
EXP_DIR = ROOT / "edge" / "logs" / "experiment"
META_PATH = ROOT / "edge" / "videos" / "trace_eval.json"


def state_at(t_s, segments):
    for s in segments:
        if s["start"] <= t_s < s["end"]:
            return s["state"]
    return segments[-1]["state"] if segments else "unknown"


def main():
    print("=" * 70, flush=True)
    print("P2: KALIBRASI AMBANG THRESHOLD UNTUK EVENT RECALL >= 90%", flush=True)
    print("=" * 70, flush=True)

    meta = json.load(open(META_PATH, encoding="utf-8"))
    duration = float(meta["duration_s"])
    files = list(EXP_DIR.glob("utility__*.csv"))
    if not files:
        raise SystemExit(f"Tidak ada log utility di {EXP_DIR}")

    # Pra-proses data ke numpy array untuk kecepatan maksimal
    runs = []
    for f in files:
        d = pd.read_csv(f)
        t_ms = d["video_ts_ms"].to_numpy(dtype=float)
        now_s = t_ms / 1000.0
        t_mod = now_s % duration
        gt_states = np.array([state_at(x, meta["segments"]) for x in t_mod])
        u = d["utility"].to_numpy(dtype=float)

        tmin = float(now_s.min())
        tmax = float(now_s.max())
        active_segs = [s for s in meta["segments"]
                       if s["state"] == "active" and s["start"] >= tmin and s["end"] <= tmax]

        runs.append({
            "now_s": now_s,
            "t_mod": t_mod,
            "gt_states": gt_states,
            "u": u,
            "active_segs": active_segs,
            "n": len(u)
        })

    def eval_cfg(t_skip, t_low, t_med):
        recalls = []
        accuracies = []
        sends = []

        for r in runs:
            now_s = r["now_s"]
            u = r["u"]
            gt = r["gt_states"]
            n = r["n"]

            actions = np.empty(n, dtype=object)
            last_send = -999.0

            # Cepat sequential logic
            for i in range(n):
                now = now_s[i]
                val = u[i]
                if (now - last_send) > 5.0:
                    actions[i] = "MEDIUM"
                    last_send = now
                elif val < t_skip:
                    actions[i] = "SKIP"
                elif val < t_low:
                    actions[i] = "LOW"
                    last_send = now
                elif val < t_med:
                    actions[i] = "MEDIUM"
                    last_send = now
                else:
                    actions[i] = "HIGH"
                    last_send = now

            # Decision accuracy
            correct = ((gt == "idle") & ((actions == "SKIP") | (actions == "LOW"))) | \
                      ((gt == "active") & ((actions == "MEDIUM") | (actions == "HIGH")))
            accuracies.append(np.mean(correct))

            # Send ratio
            sends.append(np.mean(actions != "SKIP"))

            # Event recall
            t_mod = r["t_mod"]
            hits = []
            for seg in r["active_segs"]:
                mask = (t_mod >= seg["start"]) & (t_mod < seg["end"])
                act_sub = actions[mask]
                hit = np.any((act_sub == "MEDIUM") | (act_sub == "HIGH"))
                hits.append(hit)
            if hits:
                recalls.append(np.mean(hits))

        return np.mean(recalls), np.mean(accuracies), np.mean(sends)

    # 1. Baseline saat ini
    cur_skip, cur_low, cur_med = 0.16, 0.19, 0.36
    cur_rec, cur_acc, cur_send = eval_cfg(cur_skip, cur_low, cur_med)
    print(f"\n[Konfigurasi Baseline Saat Ini]:", flush=True)
    print(f"  SKIP={cur_skip:.2f}, LOW={cur_low:.2f}, MEDIUM={cur_med:.2f}", flush=True)
    print(f"  -> Event Recall       : {cur_rec * 100:.1f}%", flush=True)
    print(f"  -> Decision Accuracy  : {cur_acc * 100:.1f}%", flush=True)
    print(f"  -> Frame Terkirim     : {cur_send * 100:.1f}%\n", flush=True)

    # 2. Grid search optimal
    print("Mengevaluasi kombinasi grid...", flush=True)
    best_config = None
    best_score = -1e9

    for t_skip in np.arange(0.10, 0.16, 0.01):
        for t_low in np.arange(0.12, 0.18, 0.01):
            if t_low <= t_skip:
                continue
            for t_med in np.arange(0.18, 0.32, 0.02):
                if t_med <= t_low:
                    continue
                rec, acc, send = eval_cfg(t_skip, t_low, t_med)
                if rec >= 0.90:
                    score = (acc * 1.5) - (send * 0.5)
                    if score > best_score:
                        best_score = score
                        best_config = (t_skip, t_low, t_med, rec, acc, send)

    if best_config:
        bs_skip, bs_low, bs_med, bs_rec, bs_acc, bs_send = best_config
        print("=" * 70, flush=True)
        print("REKOMENDASI OPTIMAL (EVENT RECALL >= 90% TERCAPAI):", flush=True)
        print("=" * 70, flush=True)
        print(f"  SKIP   : {bs_skip:.2f}  (sebelumnya {cur_skip:.2f})", flush=True)
        print(f"  LOW    : {bs_low:.2f}  (sebelumnya {cur_low:.2f})", flush=True)
        print(f"  MEDIUM : {bs_med:.2f}  (sebelumnya {cur_med:.2f})", flush=True)
        print(f"  ------------------------------------------------", flush=True)
        print(f"  -> Event Recall Baru  : {bs_rec * 100:.1f}%  (Naik dari {cur_rec * 100:.1f}%)", flush=True)
        print(f"  -> Decision Accuracy  : {bs_acc * 100:.1f}%", flush=True)
        print(f"  -> Frame Terkirim     : {bs_send * 100:.1f}%", flush=True)
        print("=" * 70, flush=True)
        print("\nKode drop-in untuk edge/adaptive.py:", flush=True)
        print(f'DEFAULT_THRESHOLDS = {{"SKIP": {bs_skip:.2f}, "LOW": {bs_low:.2f}, "MEDIUM": {bs_med:.2f}}}', flush=True)
    else:
        print("Tidak ada kandidat memenuhi >= 90%.", flush=True)


if __name__ == "__main__":
    main()
