"""Ringkas dan bandingkan arm eksperimen AITS-Edge (fixed/motion/nofb/utility)."""

import argparse
from pathlib import Path

import pandas as pd


def summarize(path: Path) -> dict:
    d = pd.read_csv(path)
    sent = d[pd.to_numeric(d["sent"], errors="coerce").fillna(0).astype(int) == 1].copy()
    rtt = pd.to_numeric(sent["rtt_ms"], errors="coerce").dropna()
    payload = pd.to_numeric(sent["payload_bytes"], errors="coerce").fillna(0)
    counts = d["action"].value_counts().to_dict()
    return {
        "arm": path.stem,
        "frames": len(d),
        "sent": len(sent),
        "skipped": len(d) - len(sent),
        "send_ratio": len(sent) / len(d) if len(d) else 0.0,
        "total_bytes": int(payload.sum()),
        "mean_bytes_sent": payload.mean() if len(payload) else 0.0,
        "rtt_mean_ms": rtt.mean() if len(rtt) else float("nan"),
        "rtt_p95_ms": rtt.quantile(0.95) if len(rtt) else float("nan"),
        "rtt_p99_ms": rtt.quantile(0.99) if len(rtt) else float("nan"),
        "act_skip": counts.get("SKIP", 0),
        "act_low": counts.get("LOW", 0),
        "act_medium": counts.get("MEDIUM", 0),
        "act_high": counts.get("HIGH", 0),
        "act_fixed": counts.get("FIXED", 0),
    }


def main():
    ap = argparse.ArgumentParser(description="Bandingkan CSV arm eksperimen")
    ap.add_argument("paths", nargs="+", help="CSV tiap arm")
    ap.add_argument("--out", default="logs/arms/summary.csv")
    args = ap.parse_args()

    rows = [summarize(Path(p)) for p in args.paths]
    out = pd.DataFrame(rows).sort_values("arm")
    Path(args.out).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.out, index=False)

    show = out.copy()
    show["send_ratio"] = (show["send_ratio"] * 100).map(lambda v: f"{v:.1f}%")
    for c in ["mean_bytes_sent", "rtt_mean_ms", "rtt_p95_ms", "rtt_p99_ms"]:
        show[c] = show[c].map(lambda v: f"{v:.1f}")
    print(show.to_string(index=False))
    print(f"\nDisimpan: {args.out}")


if __name__ == "__main__":
    main()
