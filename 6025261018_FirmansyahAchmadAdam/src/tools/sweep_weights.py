# tools/sweep_weights.py
# Grid search bobot & threshold AITS-Edge secara LOKAL (tanpa SSH/cloud).
#
# Pipeline simulasi per konfigurasi:
#   1. urutan gambar dari edge/test_images (acak dengan seed tetap)
#   2. grayscale asli -> UtilityEngine.decide (engine & analisis riil)
#   3. encode JPEG sesuai aksi (PIL riil) -> payload_bytes riil
#   4. RTT server dimodelkan: rtt_base + alpha*kb + noise
#   5. feedback server dimodelkan dari NAMA FILE:
#      'organik'/'non'/'nonorganik' di nama file -> dianggap terdeteksi (1 objek),
#      selain itu -> 0 objek. (proxy kasar; evaluasi akurat butuh YOLO + GT)
#
# Metrik per konfigurasi:
#   send_ratio  = frame terkirim / total
#   bytes_total = total byte terkirim
#   est_rtt_p95 = p95 RTT model
#   recall_proxy= objek terdeteksi / objek proxy (skip tanpa deteksi -> FN)
#   score       = recall_proxy / (1 + bytes_total/1e6)   (makin hemat makin tinggi)
#
import argparse
import csv
import itertools
import os
import random
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "edge"))

from PIL import Image  # noqa: E402
import numpy as np  # noqa: E402
from adaptive import ACTIONS, UtilityEngine  # noqa: E402
from camera_client import parse_resolution, prepare_image_from_file  # noqa: E402


# ---------- model proxy server ----------

def load_gt_proxy(gt_csv):
    """
    Ground truth proxy untuk sweep: {basename: jumlah objek}.
    Nilai berasal dari ground_truth/ground_truth.csv (kolom organik+non_organik).
    """
    out = {}
    if gt_csv and Path(gt_csv).exists():
        with Path(gt_csv).open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                frame = Path(str(row.get("frame", ""))).name
                n = int(row.get("organik", 0) or 0) + int(row.get("non_organik", 0) or 0)
                out[frame] = n
    return out


def proxy_ground_truth(path: Path, gt_map: dict) -> int:
    """Jumlah objek proxy: dari GT bila ada, fallback heuristik nama file."""
    name = Path(path).name
    if name in gt_map:
        return gt_map[name]
    low = name.lower().replace("-", "").replace("_", "")
    for kw in ("organik", "nonorganik", "non", "anor", "sampah", "trash"):
        if kw in low:
            return 1
    return 0


def model_rtt_ms(payload_bytes: int, rtt_base_ms: float, alpha_ms_per_kb: float,
                 rng: random.Random) -> float:
    kb = payload_bytes / 1024.0
    base = rtt_base_ms + alpha_ms_per_kb * kb
    return base * rng.uniform(0.85, 1.30)


# cache (path, res, quality) -> panjang byte JPEG, digray, dan GT proxy.
# Ukuran payload tidak bergantung pada bobot/threshold, jadi cukup dihitung sekali.
_ENCODE_CACHE = {}
_GRAY_CACHE = {}


def get_encoded_size(path: Path, res_label: str, quality: int) -> int:
    key = (str(path), res_label, quality)
    if key not in _ENCODE_CACHE:
        _, size = parse_resolution(res_label)
        _ENCODE_CACHE[key] = len(prepare_image_from_file(path, size, quality))
    return _ENCODE_CACHE[key]


def get_gray(path: Path):
    key = str(path)
    if key not in _GRAY_CACHE:
        _GRAY_CACHE[key] = np.asarray(Image.open(path).convert("L"), dtype=np.uint8)
    return _GRAY_CACHE[key]



def run_simulation(images, weights, thresholds, params, args, gt_map,
                   rng_seed=42):
    """
    Jalankan satu konfigurasi pada seluruh daftar gambar (satu putaran).
    return: dict metrik
    """
    rng = random.Random(rng_seed)
    engine = UtilityEngine(weights=weights, thresholds=thresholds, params=params)

    n_total = 0
    n_sent = 0
    n_skip = 0
    bytes_total = 0
    rtts = []
    gt_objects = 0
    detected_objects = 0
    action_counts = {k: 0 for k in ACTIONS}

    now = 0.0
    for path in images:
        n_total += 1
        now += args.interval
        n_gt = proxy_ground_truth(path, gt_map)
        gt_objects += n_gt

        gray = get_gray(path)
        action, _state = engine.decide(gray, now=now)
        action_counts[action] = action_counts.get(action, 0) + 1

        if action == "SKIP":
            n_skip += 1
            # proxy: tidak kirim -> tidak ada deteksi (jika GT positif -> FN)
            continue

        conf = ACTIONS[action]
        nbytes = get_encoded_size(path, conf["res"], conf["quality"])
        bytes_total += nbytes
        n_sent += 1

        rtt = model_rtt_ms(nbytes, args.rtt_base, args.alpha_kb, rng)
        rtts.append(rtt)

        # server terdeteksi bila GT positif (proxy) -> hitung recall proxy
        if n_gt > 0:
            detected_objects += 1

        # feedback: pakai GT proxy sebagai sinyal server (closed-loop)
        engine.set_feedback({"feedback": {
            "max_conf": 0.75 if n_gt > 0 else 0.30,
            "num_objects": n_gt,
            "changed": False,
            "request_refresh": (n_gt == 0 and rng.random() < 0.25),
        }})
        engine.record_send(now, rtt)

    send_ratio = n_sent / n_total if n_total else 0.0
    recall_proxy = detected_objects / gt_objects if gt_objects else 0.0
    rtts_sorted = sorted(rtts)
    p95 = rtts_sorted[min(len(rtts_sorted) - 1, int(0.95 * len(rtts_sorted)))] \
        if rtts_sorted else 0.0
    score = recall_proxy / (1.0 + bytes_total / 1e6) if n_sent else 0.0

    return {
        "n_total": n_total,
        "n_sent": n_sent,
        "n_skip": n_skip,
        "send_ratio": round(send_ratio, 3),
        "bytes_total": bytes_total,
        "bytes_per_sent": round(bytes_total / n_sent, 1) if n_sent else 0.0,
        "rtt_p95_ms": round(p95, 2),
        "recall_proxy": round(recall_proxy, 3),
        "score": round(score, 4),
        "act_SKIP": action_counts["SKIP"],
        "act_LOW": action_counts["LOW"],
        "act_MEDIUM": action_counts["MEDIUM"],
        "act_HIGH": action_counts["HIGH"],
    }


def build_grid(args):
    """Kombinasi bobot (dinormalisasi agar total 1) x threshold."""
    grids = []
    for w_m, w_q, w_a, w_f, w_c in itertools.product(
            args.w_motion, args.w_quality, args.w_age, args.w_feedback, args.w_cost):
        total = w_m + w_q + w_a + w_f + w_c
        if total <= 0:
            continue
        for t_s, t_l, t_m in itertools.product(args.t_skip, args.t_low, args.t_medium):
            if not (0 <= t_s < t_l < t_m <= 1.0):
                continue
            grids.append((
                {"motion": w_m / total, "quality": w_q / total, "age": w_a / total,
                 "feedback": w_f / total, "cost": w_c / total},
                {"SKIP": t_s, "LOW": t_l, "MEDIUM": t_m},
            ))
    return grids


def main():
    ap = argparse.ArgumentParser(
        description="Sweep bobot & threshold AITS-Edge secara lokal (simulasi)")
    ap.add_argument("--dir", default="edge/test_images")
    ap.add_argument("--ground-truth", default="ground_truth/ground_truth.csv",
                    help="CSV GT untuk recall proxy (organik+non_organik per frame)")
    ap.add_argument("--interval", type=float, default=1.0)
    ap.add_argument("--rtt-base", type=float, default=60.0,
                    help="RTT dasar model (ms) untuk payload 0 KB")
    ap.add_argument("--alpha-kb", type=float, default=0.35,
                    help="tambahan RTT per KB payload (ms)")
    ap.add_argument("--reps", type=int, default=2,
                    help="pengulangan simulasi per konfigurasi (variasi acak RTT)")
    ap.add_argument("--out", default="logs/sweep_results.csv")

    ap.add_argument("--w-motion", type=float, nargs="+",
                    default=[0.15, 0.30, 0.45])
    ap.add_argument("--w-quality", type=float, nargs="+",
                    default=[0.05, 0.15])
    ap.add_argument("--w-age", type=float, nargs="+",
                    default=[0.10, 0.20])
    ap.add_argument("--w-feedback", type=float, nargs="+",
                    default=[0.15, 0.25, 0.35])
    ap.add_argument("--w-cost", type=float, nargs="+",
                    default=[0.05, 0.10, 0.20])

    ap.add_argument("--t-skip", type=float, nargs="+", default=[0.15, 0.25])
    ap.add_argument("--t-low", type=float, nargs="+", default=[0.40, 0.50])
    ap.add_argument("--t-medium", type=float, nargs="+", default=[0.65, 0.75])

    ap.add_argument("--top", type=int, default=15, help="tampilkan N terbaik")
    args = ap.parse_args()

    img_dir = ROOT / args.dir
    files = sorted(img_dir.glob("*.jpg")) + sorted(img_dir.glob("*.png"))
    if not files:
        raise SystemExit(f"Tidak ada gambar di {img_dir}")

    grids = build_grid(args)
    gt_map = load_gt_proxy(ROOT / args.ground_truth)
    print(f"Gambar           : {len(files)}")
    print(f"GT proxy         : {len(gt_map)} frame "
          f"({sum(gt_map.values())} objek)")
    print(f"Total konfigurasi: {len(grids)}")
    print(f"Repetisi         : {args.reps}")
    print("Menjalankan sweep ...\n")

    rows = []
    t0 = time.time()
    for idx, (weights, thresholds) in enumerate(grids, 1):
        # rata-rata metric antar-repetisi
        agg = {}
        for rep in range(args.reps):
            m = run_simulation(files, weights, thresholds, None, args, gt_map,
                               rng_seed=1000 + rep)
            for k, v in m.items():
                agg.setdefault(k, []).append(v)

        row = {
            "w_motion": round(weights["motion"], 3),
            "w_quality": round(weights["quality"], 3),
            "w_age": round(weights["age"], 3),
            "w_feedback": round(weights["feedback"], 3),
            "w_cost": round(weights["cost"], 3),
            "t_skip": thresholds["SKIP"],
            "t_low": thresholds["LOW"],
            "t_medium": thresholds["MEDIUM"],
        }
        for k, vals in agg.items():
            row[k] = round(sum(vals) / len(vals), 3)
        rows.append(row)

        if idx % 25 == 0 or idx == len(grids):
            print(f"  [{idx}/{len(grids)}] {time.time()-t0:.1f}s")

    out_path = ROOT / args.out
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    print(f"\nHasil lengkap: {out_path}")

    rows_sorted = sorted(rows, key=lambda r: (-r["score"], r["bytes_total"]))
    print(f"\n=== TOP {args.top} (score = recall_proxy / (1 + MB)) ===")
    hdr = ("rank wm    wq    wa    wf    wc    | tS    tL    tM    | "
           "send%  bytes   p95ms  recall score")
    print(hdr)
    print("-" * len(hdr))
    for rank, r in enumerate(rows_sorted[: args.top], 1):
        print(f"{rank:>4} {r['w_motion']:.2f}  {r['w_quality']:.2f}  "
              f"{r['w_age']:.2f}  {r['w_feedback']:.2f}  {r['w_cost']:.2f} | "
              f"{r['t_skip']:.2f}  {r['t_low']:.2f}  {r['t_medium']:.2f} | "
              f"{r['send_ratio']*100:5.1f} {r['bytes_total']:>7.0f} "
              f"{r['rtt_p95_ms']:>6.1f} {r['recall_proxy']:>6.2f} {r['score']:>6.4f}")


if __name__ == "__main__":
    main()

