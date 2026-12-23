# tools/metrics_report.py
# Evaluasi keputusan transmisi AITS-Edge terhadap ground truth event trace.
#
# Tidak bergantung pada akurasi YOLO. Yang dinilai:
#   - Decision accuracy: IDLE -> {SKIP,LOW}; ACTIVE -> {MEDIUM,HIGH}
#   - Event recall: berapa event aktif yang minimal sekali dikirim MED/HIGH
#   - Reaction delay: waktu dari event aktif mulai sampai MED/HIGH pertama
#   - Send ratio & total bytes
#   - RTT p50/p95/p99 & jitter
#   - Staleness (selang antar frame terkirim)
#   - Deadline miss rate (e2e_ms > deadline)
#
# Catatan metodologi:
#   - Hanya segmen aktif yang BENAR-BENAR tercakup data yang dihitung.
#   - eval_start_s memungkinkan pemisahan kalibrasi vs evaluasi pada trace yang sama.
#
import argparse
import json
from pathlib import Path

import numpy as np
import pandas as pd


def load_meta(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def state_at(t_s, segments):
    for s in segments:
        if s["start"] <= t_s < s["end"]:
            return s["state"]
    return segments[-1]["state"] if segments else "unknown"


def _correct(action, state, expected):
    # Baseline FIXED selalu mengirim: benar untuk ACTIVE (event tidak terlewat),
    # salah untuk IDLE (boros). Metrik ini mengukur ketepatan level transmisi.
    if action == "FIXED":
        return state == "active"
    return action in expected.get(state, [])


def evaluate(csv_path: Path, meta: dict, interval_s: float, deadline_ms: float = None,
             eval_start_s: float = 0.0):
    d = pd.read_csv(csv_path)
    for col in ["video_ts_ms", "sent", "payload_bytes", "rtt_ms", "e2e_ms", "forced"]:
        if col in d:
            d[col] = pd.to_numeric(d[col], errors="coerce")

    if "video_ts_ms" not in d or d["video_ts_ms"].dropna().empty:
        # fallback log lama: frame_id * interval (kurang akurat bila ada overlap)
        d["video_ts_ms"] = (pd.to_numeric(d["frame_id"], errors="coerce") - 1) * interval_s * 1000

    if eval_start_s > 0:
        d = d[d["video_ts_ms"] >= eval_start_s * 1000].reset_index(drop=True)
        if d.empty:
            raise SystemExit(f"Tidak ada frame setelah eval_start_s={eval_start_s}: {csv_path}")

    duration = float(meta["duration_s"])
    d["video_t_s"] = (d["video_ts_ms"] / 1000.0) % duration
    d["gt_state"] = d["video_t_s"].map(lambda t: state_at(t, meta["segments"]))

    expected = meta.get("expected_action",
                        {"idle": ["SKIP", "LOW"], "active": ["MEDIUM", "HIGH"]})
    d["decision_correct"] = [_correct(a, s, expected)
                             for a, s in zip(d["action"], d["gt_state"])]

    sent = d[d["sent"].fillna(0).astype(int) == 1]
    rtt = sent["rtt_ms"].dropna()
    e2e = sent["e2e_ms"].dropna()
    payload = sent["payload_bytes"].fillna(0)

    jitter = rtt.diff().abs().mean() if len(rtt) > 1 else 0.0

    ts = pd.to_datetime(sent["timestamp_utc"], errors="coerce", utc=True).dropna()
    stale = ts.diff().dt.total_seconds().dropna() * 1000

    deadline = deadline_ms if deadline_ms is not None else interval_s * 1000.0
    miss = (e2e > deadline).mean() if len(e2e) else float("nan")

    # Hanya segmen aktif yang tercakup penuh oleh data.
    tmax = float(d["video_ts_ms"].max() / 1000.0) if len(d) else 0.0
    tmin = float(d["video_ts_ms"].min() / 1000.0) if len(d) else 0.0
    active_segs = [s for s in meta["segments"]
                   if s["state"] == "active" and s["start"] >= tmin and s["end"] <= tmax]

    event_hits, reaction = [], []
    for seg in active_segs:
        sub = d[(d["video_t_s"] >= seg["start"]) & (d["video_t_s"] < seg["end"])]
        if sub.empty:
            continue
        if "FIXED" in set(sub["action"]):
            hit = sub[sub["action"] == "FIXED"]
        else:
            hit = sub[sub["action"].isin(["MEDIUM", "HIGH"])]
        event_hits.append(not hit.empty)
        if not hit.empty:
            reaction.append(max(0.0, (float(hit.iloc[0]["video_t_s"]) - seg["start"]) * 1000.0))

    forced_series = pd.to_numeric(d.get("forced"), errors="coerce").fillna(0)
    counts = d["action"].value_counts().to_dict()

    return {
        "run": csv_path.stem,
        "frames": len(d),
        "sent": len(sent),
        "send_ratio": len(sent) / len(d) if len(d) else 0.0,
        "total_bytes": int(payload.sum()),
        "kbps_effective": (payload.sum() * 8 / 1000) / max(1e-9, len(d) * interval_s),
        "decision_accuracy": d["decision_correct"].mean() if len(d) else float("nan"),
        "idle_accuracy": d.loc[d["gt_state"] == "idle", "decision_correct"].mean(),
        "active_accuracy": d.loc[d["gt_state"] == "active", "decision_correct"].mean(),
        "active_events_covered": len(event_hits),
        "event_recall": np.mean(event_hits) if event_hits else float("nan"),
        "reaction_mean_ms": np.mean(reaction) if reaction else float("nan"),
        "reaction_p95_ms": np.percentile(reaction, 95) if reaction else float("nan"),
        "rtt_mean_ms": rtt.mean(),
        "rtt_p50_ms": rtt.quantile(0.50),
        "rtt_p95_ms": rtt.quantile(0.95),
        "rtt_p99_ms": rtt.quantile(0.99),
        "jitter_mean_ms": jitter,
        "staleness_mean_ms": stale.mean() if len(stale) else float("nan"),
        "staleness_p95_ms": stale.quantile(0.95) if len(stale) else float("nan"),
        "deadline_miss_rate": miss,
        "forced_count": int(forced_series.sum()),
        "act_skip": counts.get("SKIP", 0),
        "act_low": counts.get("LOW", 0),
        "act_medium": counts.get("MEDIUM", 0),
        "act_high": counts.get("HIGH", 0),
        "act_fixed": counts.get("FIXED", 0),
    }, d


def main():
    ap = argparse.ArgumentParser(description="Evaluasi keputusan vs ground truth event")
    ap.add_argument("csv", nargs="+", help="CSV log satu atau lebih run")
    ap.add_argument("--meta", required=True, help="JSON metadata trace")
    ap.add_argument("--interval", type=float, required=True)
    ap.add_argument("--deadline-ms", type=float, default=1000.0)
    ap.add_argument("--eval-start-s", type=float, default=0.0,
                    help="abaikan frame sebelum detik ini (pemisahan kalibrasi)")
    ap.add_argument("--out", default="logs/experiment/metrics.csv")
    args = ap.parse_args()

    meta = load_meta(args.meta)
    rows = []
    for p in args.csv:
        r, _ = evaluate(Path(p), meta, args.interval, args.deadline_ms, args.eval_start_s)
        rows.append(r)

    out = pd.DataFrame(rows)
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)

    show = out.copy()
    for c in ["send_ratio", "decision_accuracy", "idle_accuracy", "active_accuracy",
              "event_recall", "deadline_miss_rate"]:
        show[c] = show[c].map(lambda v: f"{100*v:.1f}%" if pd.notna(v) else "-")
    print(show.to_string(index=False))
    print(f"\nDisimpan: {args.out}")


if __name__ == "__main__":
    main()
