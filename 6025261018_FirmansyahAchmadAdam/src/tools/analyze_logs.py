# tools/analyze_logs.py
# Analisis log untuk TESIS.
#
# File yang didukung:
#   edge/edge_rtt_log.csv       -> primary metric: rtt_ms  (clock edge, VALID di setup 2 mesin)
#   cloud/logs/requests_log.csv -> primary metric: server_proc_ms / infer_ms (clock cloud, VALID)
#
# Format CSV terdeteksi otomatis berdasarkan jumlah kolom.
# Kolom latency_ms_total di requests_log.csv (format skripsi) TIDAK valid
# untuk tesis 2-mesin karena clock edge ≠ clock cloud; abaikan untuk analisis tesis.
#
import argparse
from pathlib import Path
import re

import pandas as pd
import matplotlib.pyplot as plt


def parse_interval(res_label: str) -> float | None:
    m = re.search(r"_i(\d+)ms", res_label)
    if m:
        return int(m.group(1)) / 1000.0
    m = re.search(r"_i(\d+(\.\d+)?)s", res_label)
    if m:
        return float(m.group(1))
    return None


def _safe_numeric(df, col: str) -> pd.Series:
    return pd.to_numeric(df[col], errors="coerce")


def load_logs(csv_path: Path) -> tuple[pd.DataFrame, str]:
    """
    Auto-detect format CSV dan return (df, primary_metric).
    """
    df = pd.read_csv(csv_path)

    cols = set(df.columns)

    # edge_rtt_log.csv: 11 kolom (termasuk timestamp_utc)
    if "timestamp_utc" in cols and "rtt_ms" in cols:
        for c in ["rtt_ms", "server_proc_ms", "infer_ms", "encode_ms", "e2e_ms"]:
            if c in df.columns:
                df[c] = _safe_numeric(df, c)
        df["interval_s"] = df["resolution"].apply(parse_interval)
        return df, "rtt_ms"

    # cloud requests_log.csv: 8 atau 10 kolom
    if {"resolution"}.issubset(cols):
        for c in ["server_proc_ms", "infer_ms", "latency_ms_total", "payload_bytes"]:
            if c in df.columns:
                df[c] = _safe_numeric(df, c)
        df["interval_s"] = df["resolution"].apply(parse_interval)
        # Prioritas metrik cloud-side
        if "server_proc_ms" in cols:
            return df, "server_proc_ms"
        if "infer_ms" in cols:
            return df, "infer_ms"
        return df, "latency_ms_total"

    raise SystemExit(f"Format CSV tidak dikenali: {list(df.columns)}")


def make_summary(df: pd.DataFrame, metric: str) -> pd.DataFrame:
    """Ringkasan per resolution menggunakan kolom metric."""
    if metric not in df.columns:
        raise SystemExit(f"Kolom metrik '{metric}' tidak ada di CSV.")

    vals = df[metric].dropna()
    if vals.empty:
        raise SystemExit(f"Tidak ada data valid di kolom '{metric}'.")

    gp = df.groupby("resolution")[metric]

    def q(p):
        return lambda x: x.quantile(p)

    summary = gp.agg(
        n="count",
        mean_ms="mean",
        std_ms="std",
        min_ms="min",
        max_ms="max",
        p50=lambda x: x.quantile(0.50),
        p95=lambda x: x.quantile(0.95),
        p99=lambda x: x.quantile(0.99),
    ).reset_index()

    summary.columns = [
        "resolution", "n", "mean_ms", "std_ms", "min_ms", "max_ms",
        "p50_ms", "p95_ms", "p99_ms",
    ]
    summary["interval_s"] = summary["resolution"].apply(parse_interval)
    return summary.sort_values("interval_s").reset_index(drop=True)


def _plot(df: pd.DataFrame, metric: str, outdir: Path):
    outdir.mkdir(parents=True, exist_ok=True)

    # 1. Summary table
    summary = make_summary(df, metric)
    pd.set_option("display.float_format", lambda v: f"{v:.2f}")
    print("\n=== Summary per resolution ===")
    print(summary.drop(columns=["interval_s"]).to_string(index=False))

    summary_csv = outdir / "summary_by_resolution.csv"
    summary.to_csv(summary_csv, index=False)
    print(f"Summary CSV: {summary_csv}")

    # 2. Line plot: mean ± std vs interval
    fig, ax = plt.subplots(figsize=(8, 5))
    ax.errorbar(
        summary["interval_s"], summary["mean_ms"],
        yerr=summary["std_ms"],
        marker="o", linewidth=2, capsize=4, color="tab:blue",
        label=f"{metric} mean ± std"
    )
    for _, row in summary.iterrows():
        ax.text(row["interval_s"] + 0.01, row["mean_ms"] + 1,
                row["resolution"], fontsize=7, color="tab:blue")
    ax.set_xlabel("Interval antar kirim (detik)")
    ax.set_ylabel(f"{metric} (ms)")
    ax.set_title(f"Pengaruh interval pengiriman terhadap {metric}")
    ax.grid(True, alpha=0.4)
    ax.legend()
    fig.tight_layout()
    fig.savefig(outdir / "latency_vs_interval.png", dpi=200)
    plt.close(fig)

    # 3. Boxplot per resolution
    fig, ax = plt.subplots(figsize=(10, 5))
    data, labels = [], []
    for res, sub in df.groupby("resolution"):
        v = sub[metric].dropna()
        if len(v):
            data.append(v.values)
            labels.append(res)
    if data:
        try:
            ax.boxplot(data, tick_labels=labels, showfliers=False)
        except TypeError:
            # matplotlib < 3.9 memakai argumen 'labels'
            ax.boxplot(data, labels=labels, showfliers=False)
        ax.set_xlabel("Resolution / label skenario")
        ax.set_ylabel(f"{metric} (ms)")
        ax.set_title(f"Sebaran {metric} per skenario")
        plt.xticks(rotation=45, ha="right")
        fig.tight_layout()
        fig.savefig(outdir / f"{metric}_boxplot.png", dpi=200)
        plt.close(fig)

    # 4. Tail latency: p50 / p95 / p99 vs interval
    fig, ax = plt.subplots(figsize=(7, 4))
    ax.plot(summary["interval_s"], summary["p50_ms"], marker="o",
            label="p50 (median)", linewidth=2)
    ax.plot(summary["interval_s"], summary["p95_ms"], marker="s",
            label="p95", linewidth=2)
    ax.plot(summary["interval_s"], summary["p99_ms"], marker="^",
            label="p99 (tail)", linewidth=2)
    ax.set_xlabel("Interval (detik)")
    ax.set_ylabel(f"{metric} (ms)")
    ax.set_title("Tail latency per interval pengiriman")
    ax.legend()
    ax.grid(True, alpha=0.4)
    fig.tight_layout()
    fig.savefig(outdir / "tail_latency.png", dpi=200)
    plt.close(fig)

    print(f"\nGrafik disimpan di: {outdir}")


# -----------------------------------------------------------
def main():
    parser = argparse.ArgumentParser(
        description="Analisis log edge-cloud tesis "
                    "(edge_rtt_log.csv atau cloud/logs/requests_log.csv)"
    )
    parser.add_argument(
        "--csv",
        type=str,
        default="edge/edge_rtt_log.csv",
        help="Path file CSV. edge_rtt_log.csv -> metric=rtt_ms (tesis 2-mesin). "
             "cloud/logs/requests_log.csv -> metric=server_proc_ms.",
    )
    parser.add_argument(
        "--out-dir",
        type=str,
        default="logs/plots",
        help="Folder output grafik dan ringkasan",
    )
    parser.add_argument(
        "--metric",
        choices=["rtt_ms", "server_proc_ms", "infer_ms", "encode_ms", "e2e_ms",
                 "latency_ms_total"],
        default=None,
        help="Kolom metrik yang dianalisis. Default: auto-detect.",
    )
    args = parser.parse_args()

    csv_path = Path(args.csv)
    if not csv_path.exists():
        raise SystemExit(f"File log tidak ditemukan: {csv_path}")

    outdir = Path(args.out_dir)
    outdir.mkdir(parents=True, exist_ok=True)

    df, auto_metric = load_logs(csv_path)
    metric = args.metric or auto_metric

    if metric not in df.columns:
        raise SystemExit(f"Kolom '{metric}' tidak ada. Kolom tersedia: {list(df.columns)}")

    print(f"File      : {csv_path}")
    print(f"Metrik    : {metric}")
    print(f"Baris     : {len(df)}")

    _plot(df, metric, outdir)


if __name__ == "__main__":
    main()

