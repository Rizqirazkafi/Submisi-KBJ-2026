import argparse
import sys
import time
from pathlib import Path

import paramiko
import yaml
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]  # root project, satu tingkat di atas tools/


def load_config(path: Path) -> dict:
    if not path.exists():
        raise SystemExit(f"scenarios.yaml tidak ditemukan: {path}")
    with path.open("r", encoding="utf-8") as f:
        cfg = yaml.safe_load(f)
    return cfg


def connect_ssh(ssh_cfg: dict) -> paramiko.SSHClient:
    host = ssh_cfg["host"]
    username = ssh_cfg["username"]
    password = ssh_cfg.get("password")
    key_filename = ssh_cfg.get("key_filename")

    client = paramiko.SSHClient()
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    print(f"[SSH] connect ke {username}@{host} ...")
    client.connect(
        hostname=host,
        username=username,
        password=password,
        key_filename=key_filename,
    )
    print("[SSH] connected")
    return client


def run_remote_scenario(client: paramiko.SSHClient, cfg: dict, scenario: dict):
    edge_cfg = cfg.get("edge", cfg.get("pi", {}))
    project_root = edge_cfg["project_root"]
    venv_activate = edge_cfg["venv_activate"]
    server_url = cfg["server"]["url"]

    resolution = scenario["resolution"]
    interval = scenario["interval"]
    count = scenario["count"]
    mode = scenario.get("mode", "fixed")   # fixed = baseline, adaptive = AITS-Edge

    # command yang akan dijalankan di laptop edge
    # pakai bash -lc supaya bisa source venv
    inner = (
        f"cd {project_root} && "
        f"source {venv_activate} && "
        f"python camera_client.py "
        f"--server_url {server_url} "
        f"--resolution {resolution} "
        f"--interval {interval} "
        f"--count {count} "
        f"--mode {mode}"
    )

    remote_cmd = f"bash -lc '{inner}'"

    print(f"\n[SCENARIO] {scenario['name']}")
    print(f"[SCENARIO] remote cmd: {remote_cmd}")

    stdin, stdout, stderr = client.exec_command(remote_cmd)

    # stream output edge (laptop Ubuntu) ke layar Windows
    while True:
        line = stdout.readline()
        if not line:
            if stdout.channel.exit_status_ready():
                break
            time.sleep(0.1)
            continue
        sys.stdout.write("[EDGE] " + line)
        sys.stdout.flush()

    err = stderr.read().decode().strip()
    if err:
        print("[EDGE-ERR]", err)

    print(f"[SCENARIO] {scenario['name']} selesai di edge")


def download_edge_log(client: paramiko.SSHClient, cfg: dict, local_path: Path):
    """Unduh edge_rtt_log.csv dari laptop Ubuntu setelah skenario selesai."""
    edge_cfg = cfg.get("edge", cfg.get("pi", {}))
    remote_path = f"{edge_cfg['project_root'].rstrip('/')}/edge_rtt_log.csv"
    local_path.parent.mkdir(parents=True, exist_ok=True)

    print(f"[SFTP] {remote_path} -> {local_path}")
    sftp = client.open_sftp()
    try:
        sftp.get(remote_path, str(local_path))
    except FileNotFoundError:
        raise SystemExit(
            f"Log RTT belum ada di edge: {remote_path}. "
            "Pastikan camera_client.py versi tesis sudah dipakai."
        )
    finally:
        sftp.close()



def analyze_edge_scenario(csv_path: Path, res_label: str, count: int):
    """Analisis RTT edge untuk N request terakhir pada skenario ini."""
    if not csv_path.exists():
        raise SystemExit(f"File log edge tidak ditemukan: {csv_path}")

    df = pd.read_csv(csv_path)
    required = {"resolution", "rtt_ms"}
    missing = required - set(df.columns)
    if missing:
        raise SystemExit(f"Kolom edge hilang: {missing}")

    df["rtt_ms"] = pd.to_numeric(df["rtt_ms"], errors="coerce")
    sub = df[df["resolution"] == res_label].dropna(subset=["rtt_ms"]).copy()
    if count > 0:
        sub = sub.tail(count)

    if sub.empty:
        print(f"[ANALYSIS] Tidak ada data edge untuk resolution={res_label}")
        return

    lat = sub["rtt_ms"]
    print(f"\n[ANALYSIS EDGE] resolution = {res_label}")
    print(f"  n          : {len(lat)}")
    print(f"  mean RTT   : {lat.mean():.2f} ms")
    print(f"  std RTT    : {lat.std():.2f} ms")
    print(f"  min RTT    : {lat.min():.2f} ms")
    print(f"  p95 RTT    : {lat.quantile(0.95):.2f} ms")
    print(f"  p99 RTT    : {lat.quantile(0.99):.2f} ms")
    print(f"  max RTT    : {lat.max():.2f} ms")


def main():
    parser = argparse.ArgumentParser(
        description="Jalankan skenario di laptop Ubuntu edge via SSH dan analisis RTT"
    )
    parser.add_argument(
        "--config", type=str, default="scenarios.yaml",
        help="Path ke file scenarios.yaml",
    )
    parser.add_argument(
        "--csv", type=str, default="cloud/logs/requests_log.csv",
        help="Path log cloud di Windows (opsional; bukan metrik RTT utama)",
    )
    parser.add_argument(
        "--edge-csv", type=str, default="edge/edge_rtt_log.csv",
        help="Path salinan log RTT edge di Windows",
    )
    args = parser.parse_args()

    cfg_path = ROOT / args.config
    cloud_csv_path = ROOT / args.csv
    edge_csv_path = ROOT / args.edge_csv

    cfg = load_config(cfg_path)
    scenarios = cfg.get("scenarios") or []
    if not scenarios:
        raise SystemExit("Tidak ada 'scenarios' di scenarios.yaml")

    client = connect_ssh(cfg["ssh"])
    try:
        for sc in scenarios:
            run_remote_scenario(client, cfg, sc)
            download_edge_log(client, cfg, edge_csv_path)
            analyze_edge_scenario(edge_csv_path, sc["resolution"], sc["count"])

            if cloud_csv_path.exists():
                print(f"[INFO] Log cloud tersedia: {cloud_csv_path}")
            print("\n[INFO] Tekan Enter untuk lanjut ke skenario berikutnya, atau Ctrl+C untuk berhenti.")
            input()
    finally:
        client.close()
        print("[SSH] connection closed")


if __name__ == "__main__":
    main()

