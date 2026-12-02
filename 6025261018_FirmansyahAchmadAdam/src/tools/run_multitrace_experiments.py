# tools/run_multitrace_experiments.py
# Runner pengujian multi-video trace untuk validitas eksternal tesis.
# Mendukung: trace_eval, trace_dense, trace_sparse, trace_dynamic_light.
# Auto-start cloud server jika belum aktif.
import argparse
import os
import subprocess
import sys
import time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
CLOUD = ROOT / "cloud"
VIDEOS_DIR = ROOT / "edge" / "videos"
LOGS_DIR = ROOT / "edge" / "logs"
PY_VENV = CLOUD / ".venv" / "Scripts" / "python.exe"
PY = str(PY_VENV) if PY_VENV.exists() else sys.executable

CLOUD_URL = "http://127.0.0.1:8000"

TRACES = {
    "dense": {"video": VIDEOS_DIR / "trace_dense.mp4", "meta": VIDEOS_DIR / "trace_dense.json"},
    "sparse": {"video": VIDEOS_DIR / "trace_sparse.mp4", "meta": VIDEOS_DIR / "trace_sparse.json"},
    "dynamic_light": {"video": VIDEOS_DIR / "trace_dynamic_light.mp4", "meta": VIDEOS_DIR / "trace_dynamic_light.json"},
    "eval": {"video": VIDEOS_DIR / "trace_eval.mp4", "meta": VIDEOS_DIR / "trace_eval.json"},
}


def is_cloud_ready():
    try:
        r = requests.get(f"{CLOUD_URL}/health", timeout=1.5)
        return r.status_code == 200
    except Exception:
        return False


def start_cloud_server():
    print("[CLOUD] Server belum aktif. Menyalakan FastAPI di port 8000...")
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    proc = subprocess.Popen(
        [PY, "-m", "uvicorn", "server:app", "--host", "127.0.0.1", "--port", "8000"],
        cwd=str(CLOUD),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        creationflags=flags,
    )
    for _ in range(30):
        if is_cloud_ready():
            print("[CLOUD] Server siap menerima koneksi.")
            return proc
        time.sleep(1)
    proc.terminate()
    raise RuntimeError("Gagal menyalakan cloud server dalam 30 detik.")


def main():
    ap = argparse.ArgumentParser(description="Runner pengujian multi-trace video tesis")
    ap.add_argument("--trace", choices=list(TRACES.keys()) + ["all"], default="all",
                    help="pilih trace tertentu atau 'all' untuk semua trace baru (dense, sparse, dynamic_light)")
    ap.add_argument("--reps", type=int, default=1)
    ap.add_argument("--count", type=int, default=80)
    ap.add_argument("--interval", type=float, default=0.5)
    ap.add_argument("--pin-cpu", type=int, default=1, help="batasi core (default 1)")
    args = ap.parse_args()

    if args.trace == "all":
        selected = ["dense", "sparse", "dynamic_light"]
    else:
        selected = [args.trace]

    print("=" * 70)
    print("RUNNER MULTI-TRACE TESIS AITS-EDGE")
    print(f"Trace yang akan diuji : {', '.join(selected)}")
    print(f"Parameter             : {args.reps} rep x 4 arm x 4 jaringan (pin_cpu={args.pin_cpu})")
    print("=" * 70)

    server_proc = None
    if not is_cloud_ready():
        server_proc = start_cloud_server()
    else:
        print("[CLOUD] Cloud server sudah aktif di http://127.0.0.1:8000.")

    try:
        for name in selected:
            info = TRACES[name]
            out_dir = LOGS_DIR / f"experiment_{name}"
            out_dir.mkdir(parents=True, exist_ok=True)

            print(f"\n" + "-" * 70)
            print(f">>> MEMULAI TRACE: {name.upper()} <<<")
            print(f"    Video : {info['video'].name}")
            print(f"    Output: {out_dir}")
            print("-" * 70)

            cmd = [
                PY, str(ROOT / "tools" / "run_experiment.py"),
                "--video", str(info["video"]),
                "--meta", str(info["meta"]),
                "--out-dir", str(out_dir),
                "--reps", str(args.reps),
                "--count", str(args.count),
                "--interval", str(args.interval),
                "--pin-cpu", str(args.pin_cpu),
                "--cloud", CLOUD_URL,
            ]
            subprocess.run(cmd, check=True)
            print(f">>> SELESAI TRACE: {name.upper()} <<<\n")

        print("=" * 70)
        print("SEMUA PENGUJIAN MULTI-TRACE SELESAI DENGAN SUKSES!")
        print("=" * 70)
    except KeyboardInterrupt:
        print("\nDihentikan pengguna.")
    except subprocess.CalledProcessError as e:
        print(f"\n[ERROR] Eksekusi run gagal: {e}")
    finally:
        if server_proc:
            print("\n[CLOUD] Menghentikan cloud server...")
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_proc.kill()
            print("[CLOUD] Cloud server dinonaktifkan.")


if __name__ == "__main__":
    main()
