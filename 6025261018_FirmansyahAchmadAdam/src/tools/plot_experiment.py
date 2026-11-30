# tools/plot_experiment.py
# Buat grafik dan tabel siap Bab 4 dari metrics_per_run.csv.
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ARMS = ["fixed", "motion", "nofb", "utility"]
NETS = ["normal", "delay", "limited", "loss"]
COLORS = {"fixed": "#777777", "motion": "#e67e22", "nofb": "#3498db", "utility": "#2ecc71"}
LABELS = {"fixed": "Fixed", "motion": "Motion-only", "nofb": "AITS tanpa feedback", "utility": "AITS-Edge"}


def grouped_bar(d, metric, ylabel, title, out, percent=False):
    fig, ax = plt.subplots(figsize=(10, 5))
    x = np.arange(len(NETS))
    width = 0.19
    for i, arm in enumerate(ARMS):
        sub = d[d.arm == arm].set_index("network").reindex(NETS)
        vals = sub[metric].to_numpy(dtype=float, copy=True)
        if percent:
            vals *= 100
        ax.bar(x + (i - 1.5) * width, vals, width, label=LABELS[arm], color=COLORS[arm])
    ax.set_xticks(x, [n.capitalize() for n in NETS])
    ax.set_ylabel(ylabel)
    ax.set_title(title)
    ax.grid(axis="y", alpha=.25)
    ax.legend(ncol=2)
    fig.tight_layout()
    fig.savefig(out, dpi=200)
    plt.close(fig)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--csv", required=True)
    ap.add_argument("--out-dir", required=True)
    args = ap.parse_args()
    out = Path(args.out_dir); out.mkdir(parents=True, exist_ok=True)
    raw = pd.read_csv(args.csv)

    # Mean per arm x network; standar deviasi ada di tabel terpisah.
    num = raw.select_dtypes(include="number").columns
    mean = raw.groupby(["arm", "network"])[num].mean().reset_index()
    std = raw.groupby(["arm", "network"])[num].std().reset_index()
    mean.to_csv(out / "table_mean.csv", index=False)
    std.to_csv(out / "table_std.csv", index=False)

    grouped_bar(mean, "decision_accuracy", "Akurasi keputusan (%)",
                "Ketepatan Aksi terhadap Ground Truth Event", out / "decision_accuracy.png", True)
    grouped_bar(mean, "send_ratio", "Frame terkirim (%)",
                "Rasio Transmisi Frame", out / "send_ratio.png", True)
    grouped_bar(mean, "total_bytes", "Total data (byte)",
                "Biaya Komunikasi", out / "total_bytes.png")
    grouped_bar(mean, "rtt_p95_ms", "RTT p95 (ms)",
                "Tail Latency pada Kondisi Jaringan", out / "rtt_p95.png")
    grouped_bar(mean, "deadline_miss_rate", "Deadline miss (%)",
                "Deadline-Miss Rate (batas 1000 ms)", out / "deadline_miss.png", True)
    grouped_bar(mean, "event_recall", "Event recall (%)",
                "Recall Event Aktif", out / "event_recall.png", True)

    # Tabel ringkas Markdown-friendly (nilai mean saja).
    sel = mean[["arm", "network", "send_ratio", "decision_accuracy", "idle_accuracy",
                "active_accuracy", "event_recall", "total_bytes", "rtt_p95_ms",
                "jitter_mean_ms", "deadline_miss_rate"]].copy()
    for c in ["send_ratio", "decision_accuracy", "idle_accuracy", "active_accuracy",
              "event_recall", "deadline_miss_rate"]:
        sel[c] = (sel[c] * 100).round(1)
    sel.to_csv(out / "table_chapter4.csv", index=False)
    print(f"Grafik/tabel disimpan: {out}")

if __name__ == "__main__":
    main()
