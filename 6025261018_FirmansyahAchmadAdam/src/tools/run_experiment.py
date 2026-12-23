# tools/run_experiment.py
# Runner eksperimen tesis: 4 arm x kondisi jaringan x repetisi.
#
# Arm:
#   fixed   -- baseline static
#   utility -- AITS-Edge penuh
#   motion  -- pembanding motion-only (RQ1)
#   nofb    -- ablation tanpa detection feedback (RQ2)
#
# Kondisi jaringan (via netem_proxy.py):
#   normal  -- tanpa shaping
#   delay   -- RTT tambahan ~240ms + jitter
#   limited -- bandwidth 512kbps
#   loss    -- loss 5%
#
# Contoh cepat (1 rep, 40 frame, semua arm normal):
#   python tools/run_experiment.py --quick
#
# Eksperimen resmi:
#   python tools/run_experiment.py --reps 3 --count 120 --interval 0.5
#
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

import pandas as pd
import requests

ROOT = Path(__file__).resolve().parents[1]
EDGE = ROOT / "edge"
TOOLS = ROOT / "tools"
PY = sys.executable

ARMS = {
    "fixed": ["--mode", "fixed"],
    "utility": ["--mode", "adaptive"],
    "motion": ["--mode", "adaptive", "--policy", "motion"],
    "nofb": ["--mode", "adaptive", "--no-feedback"],
}

NETWORKS = {
    "normal": {"delay": 0, "jitter": 0, "bw": 0, "loss": 0.0},
    "delay": {"delay": 120, "jitter": 40, "bw": 0, "loss": 0.0},
    "limited": {"delay": 40, "jitter": 10, "bw": 512, "loss": 0.0},
    "loss": {"delay": 40, "jitter": 10, "bw": 0, "loss": 0.05},
}


def wait_health(url, timeout=60):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if requests.get(url, timeout=2).ok:
                return
        except Exception:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"Service tidak siap: {url}")


def start_proxy(port, cfg, upstream):
    cmd = [
        PY, str(TOOLS / "netem_proxy.py"),
        "--listen", str(port), "--upstream", upstream,
        "--delay-ms", str(cfg["delay"]), "--jitter-ms", str(cfg["jitter"]),
        "--bandwidth-kbps", str(cfg["bw"]), "--loss", str(cfg["loss"]),
    ]
    flags = subprocess.CREATE_NEW_PROCESS_GROUP if os.name == "nt" else 0
    p = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.DEVNULL,
                         stderr=subprocess.DEVNULL, creationflags=flags)
    wait_health(f"http://127.0.0.1:{port}/health", 30)
    return p


def run_one(arm, net, rep, args, proxy_url, out_dir):
    out = out_dir / f"{arm}__{net}__r{rep}.csv"
    if out.exists() and not args.force:
        try:
            existing = pd.read_csv(out)
            if len(existing) == args.count:
                print(f"[SKIP existing] {out.name}")
                return out
            print(f"[REPLACE incomplete] {out.name}: {len(existing)}/{args.count} frame")
            out.unlink()
        except Exception:
            print(f"[REPLACE invalid] {out.name}")
            out.unlink(missing_ok=True)

    label = f"{arm}_{net}_i{str(args.interval).replace('.', '_')}s_r{rep}"
    cmd = [
        PY, str(EDGE / "camera_client.py"),
        "--server_url", proxy_url + "/infer",
        "--source", "video", "--video", str(args.video),
        "--resolution", label,
        "--interval", str(args.interval), "--count", str(args.count),
        "--log", str(out),
        "--pin-cpu", str(args.pin_cpu),
    ] + ARMS[arm]

    print(f"[RUN] arm={arm:<7} net={net:<8} rep={rep} -> {out.name}")
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=str(EDGE), capture_output=True, text=True,
                          timeout=max(300, args.count * (args.interval + 5)))
    dt = time.time() - t0
    if proc.returncode != 0:
        print(proc.stdout[-2000:])
        print(proc.stderr[-2000:])
        raise RuntimeError(f"Run gagal: {arm}/{net}/r{rep}")
    summary = next((x for x in proc.stdout.splitlines() if "[SUMMARY]" in x), "")
    print(f"      {summary} ({dt:.1f}s)")
    return out


def main():
    ap = argparse.ArgumentParser(description="Runner eksperimen tesis AITS-Edge")
    ap.add_argument("--video", type=Path, default=EDGE / "videos" / "trace_v1.mp4")
    ap.add_argument("--meta", type=Path, default=EDGE / "videos" / "trace_v1.json")
    ap.add_argument("--out-dir", type=Path, default=EDGE / "logs" / "experiment")
    ap.add_argument("--cloud", default="http://127.0.0.1:8000")
    ap.add_argument("--reps", type=int, default=3)
    ap.add_argument("--count", type=int, default=120)
    ap.add_argument("--interval", type=float, default=0.5)
    ap.add_argument("--deadline-ms", type=float, default=1000.0,
                    help="batas deadline E2E untuk deadline-miss rate")
    ap.add_argument("--arms", nargs="+", choices=list(ARMS), default=list(ARMS))
    ap.add_argument("--networks", nargs="+", choices=list(NETWORKS), default=list(NETWORKS))
    ap.add_argument("--quick", action="store_true")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--pin-cpu", type=int, default=0,
                    help="batasi klien edge ke N core (profil Raspberry Pi: 1); 0 = semua core")
    args = ap.parse_args()
    args.video = args.video.resolve()
    args.meta = args.meta.resolve()
    args.out_dir = args.out_dir.resolve()

    if args.quick:
        args.reps, args.count, args.networks = 1, 40, ["normal"]

    if not args.video.exists() or not args.meta.exists():
        raise SystemExit("Video/meta trace tidak ditemukan. Jalankan tools/make_trace.py dulu.")
    args.out_dir.mkdir(parents=True, exist_ok=True)
    wait_health(args.cloud + "/health", 30)

    manifest = {
        "video": str(args.video), "meta": str(args.meta),
        "reps": args.reps, "count": args.count, "interval": args.interval,
        "deadline_ms": args.deadline_ms,
        "arms": args.arms, "networks": args.networks, "network_config": NETWORKS,
    }
    (args.out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    results = []
    base_port = 8020
    for ni, net in enumerate(args.networks):
        cfg = NETWORKS[net]
        port = base_port + ni
        proxy = start_proxy(port, cfg, args.cloud)
        try:
            proxy_url = f"http://127.0.0.1:{port}"
            for rep in range(1, args.reps + 1):
                for arm in args.arms:
                    results.append(run_one(arm, net, rep, args, proxy_url, args.out_dir))
        finally:
            proxy.terminate()
            try:
                proxy.wait(timeout=10)
            except subprocess.TimeoutExpired:
                proxy.kill()

    # Hitung metrik per run
    from metrics_report import evaluate, load_meta
    meta = load_meta(args.meta)
    rows = []
    for p in results:
        r, _ = evaluate(p, meta, args.interval, args.deadline_ms)
        parts = p.stem.split("__")
        r.update({"arm": parts[0], "network": parts[1], "rep": int(parts[2][1:])})
        rows.append(r)
    per_run = pd.DataFrame(rows)
    per_run.to_csv(args.out_dir / "metrics_per_run.csv", index=False)

    # Agregasi mean/std per arm x network
    numeric = [c for c in per_run.select_dtypes(include="number").columns if c != "rep"]
    agg = per_run.groupby(["arm", "network"])[numeric].agg(["mean", "std"])
    agg.columns = [f"{a}_{b}" for a, b in agg.columns]
    agg = agg.reset_index()
    agg.to_csv(args.out_dir / "metrics_aggregate.csv", index=False)

    print(f"\nSelesai: {len(results)} run")
    print(f"Per-run   : {args.out_dir / 'metrics_per_run.csv'}")
    print(f"Aggregate : {args.out_dir / 'metrics_aggregate.csv'}")


if __name__ == "__main__":
    main()
