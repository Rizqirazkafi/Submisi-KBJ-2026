# tools/resume_experiment_pi.py
# Runner otomatis untuk melanjutkan 49 run tersisa pada experiment_pi/ (P1).
# Profil: 1-core / 1-thread (pin-cpu 1), 5 repetisi x 4 arm x 4 jaringan = 80 run.
import os
import subprocess
import sys
import time
from pathlib import Path
import requests

ROOT = Path(__file__).resolve().parents[1]
CLOUD = ROOT / "cloud"
EDGE = ROOT / "edge"
TOOLS = ROOT / "tools"
PY_VENV = CLOUD / ".venv" / "Scripts" / "python.exe"
PY = str(PY_VENV) if PY_VENV.exists() else sys.executable

CLOUD_URL = "http://127.0.0.1:8000"


def is_cloud_ready():
    try:
        r = requests.get(f"{CLOUD_URL}/health", timeout=1.5)
        return r.status_code == 200
    except Exception:
        return False


def start_cloud_server():
    print("[P1] Menyalakan cloud server FastAPI (port 8000)...")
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
            print("[P1] Cloud server berhasil berjalan dan merespons /health.")
            return proc
        time.sleep(1)
    proc.terminate()
    raise RuntimeError("Gagal menyalakan cloud server dalam 30 detik.")


def main():
    print("=" * 70)
    print("P1 RUNNER: Melanjutkan Eksperimen Fisik Hardware Edge (experiment_pi)")
    print("Target: 80 total run (5 rep x 4 arm x 4 jaringan, CPU pinned to 1 core)")
    print("=" * 70)

    server_proc = None
    if not is_cloud_ready():
        server_proc = start_cloud_server()
    else:
        print("[P1] Cloud server sudah aktif di http://127.0.0.1:8000.")

    cmd = [
        PY,
        str(TOOLS / "run_experiment.py"),
        "--video", str(EDGE / "videos" / "trace_eval.mp4"),
        "--meta", str(EDGE / "videos" / "trace_eval.json"),
        "--out-dir", str(EDGE / "logs" / "experiment_pi"),
        "--reps", "5",
        "--count", "120",
        "--interval", "0.5",
        "--pin-cpu", "1",
        "--cloud", CLOUD_URL,
    ]

    try:
        print("\n[P1] Memulai eksekusi tools/run_experiment.py...")
        subprocess.run(cmd, cwd=str(ROOT), check=True)
    except KeyboardInterrupt:
        print("\n[P1] Dihentikan oleh pengguna.")
    except subprocess.CalledProcessError as e:
        print(f"\n[P1] Terjadi error pada eksekusi eksperimen: {e}")
    finally:
        if server_proc:
            print("\n[P1] Menghentikan cloud server...")
            server_proc.terminate()
            try:
                server_proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                server_proc.kill()
            print("[P1] Cloud server dinonaktifkan.")


if __name__ == "__main__":
    main()
