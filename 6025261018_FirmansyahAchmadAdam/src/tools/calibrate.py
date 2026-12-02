# tools/calibrate.py
# Kalibrasi parameter AITS-Edge dari data nyata (bukan angka tebakan).
#
# Mengukur dua hal yang membuat utility jenuh:
#   1. quality_score = var(Laplacian) / quality_ref  -> butuh quality_ref
#   2. FeedbackNeed  -> bergantung REFRESH_CONF_THRESHOLD di cloud/server.py
#
# Output: tabel persentil + usulan nilai parameter, siap disalin ke
#         edge/adaptive.py (DEFAULT_PARAMS) dan cloud/server.py.
#
# Pakai:
#   python tools/calibrate.py --dir edge/test_images --model cloud/models/es-yolov8.pt
#
import argparse
import glob
import json
import os
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "edge"))

from adaptive import _laplacian_variance  # noqa: E402  (rumus sama persis dgn engine)

RESOLUTIONS = {"320p": (426, 240), "640p": (640, 360), "1280p": (1280, 720)}


def pct(vals, q):
    return float(np.percentile(vals, q)) if vals else float("nan")


def summarize(name, vals, extra=""):
    if not vals:
        print(f"{name:<18} (tidak ada data)")
        return
    print(f"{name:<18} n={len(vals):<4} "
          f"min={min(vals):>10.2f}  p10={pct(vals,10):>10.2f}  "
          f"p50={pct(vals,50):>10.2f}  p90={pct(vals,90):>10.2f}  "
          f"max={max(vals):>10.2f}  {extra}")


def main():
    ap = argparse.ArgumentParser(description="Kalibrasi quality_ref & refresh threshold")
    ap.add_argument("--dir", default="edge/test_images", help="folder gambar uji")
    ap.add_argument("--model", default="cloud/models/es-yolov8.pt")
    ap.add_argument("--conf", type=float, default=0.10, help="conf YOLO (samakan dgn inference.py)")
    ap.add_argument("--out", default="", help="simpan hasil ke JSON")
    args = ap.parse_args()

    files = sorted(glob.glob(os.path.join(args.dir, "*.jpg")) +
                   glob.glob(os.path.join(args.dir, "*.png")))
    if not files:
        raise SystemExit(f"Folder gambar kosong: {args.dir}")
    print(f"Gambar    : {len(files)} file dari {args.dir}")

    # ---------- 1. Laplacian variance per resolusi ----------
    lap_by_res = {}
    for label, size in RESOLUTIONS.items():
        vals = []
        for f in files:
            img = Image.open(f).convert("L").resize(size, Image.LANCZOS)
            vals.append(_laplacian_variance(np.asarray(img, dtype=np.uint8)))
        lap_by_res[label] = vals
        summarize(f"var(Laplacian) {label}", vals)

    # ---------- 2. Confidence YOLO ----------
    print("\nMemuat model YOLO ...")
    from ultralytics import YOLO

    model_path = Path(args.model)
    if not model_path.is_absolute():
        # terima path relatif ke cwd (cloud/) maupun ke root Tesis/
        for cand in (Path.cwd() / model_path, ROOT / model_path):
            if cand.exists():
                model_path = cand
                break
    if not model_path.exists():
        raise SystemExit(f"Model tidak ditemukan: {model_path}")

    model = YOLO(str(model_path))

    confs, counts = [], []
    for f in files:
        img = Image.open(f).convert("RGB")
        r = model(img, verbose=False, conf=args.conf, iou=0.5)[0]
        c = [float(b.conf[0]) for b in r.boxes]
        confs.append(max(c) if c else 0.0)
        counts.append(len(c))

    print()
    summarize("max_conf per frame", confs)
    print(f"frame tanpa deteksi : {sum(1 for c in counts if c == 0)}/{len(counts)}")
    print(f"objek per frame     : {sum(counts)} total, "
          f"rata-rata {np.mean(counts):.2f}")

    det_confs = [c for c in confs if c > 0]
    if det_confs:
        print(f"conf (hanya frame berisi deteksi): "
              f"p10={pct(det_confs,10):.3f} p50={pct(det_confs,50):.3f} "
              f"p90={pct(det_confs,90):.3f}")

    # ---------- 3. Usulan nilai ----------
    # quality_ref: pakai p90 var(Laplacian) pada 640p (resolusi kerja utama).
    # Tujuan: frame tajam -> ~1.0, frame biasa -> 0.3-0.6, blur -> <0.2.
    # Kalau pakai nilai lama (100) semua frame jenuh di 1.0.
    ref_vals = lap_by_res["640p"]
    q_ref = pct(ref_vals, 90)

    # refresh threshold: harus berada DI TENGAH distribusi conf agar sinyal
    # "butuh frame baru" benar-benar bervariasi (tidak selalu true / selalu false).
    # Pakai median conf frame berisi deteksi: ~separuh deteksi dianggap cukup yakin.
    # Alternatif konservatif: p10 (hanya deteksi paling ragu yang memicu refresh).
    thr_med = round(float(np.median(det_confs)), 2) if det_confs else 0.30
    thr_p10 = round(pct(det_confs, 10), 2) if det_confs else 0.10
    thr = max(0.05, min(0.90, thr_med))

    print("\n=== USULAN PARAMETER ===")
    print(f"quality_ref (640p p90)                 : {q_ref:.1f}   (lama: 100.0)")
    print(f"REFRESH_CONF_THRESHOLD (conf p50)      : {thr}   (lama: 0.45)")
    print(f"  alternatif konservatif (conf p10)    : {thr_p10}")

    # Prediksi: apakah SKIP mungkin? Hitung U minimum teoretis.
    w = {"motion": 0.30, "quality": 0.15, "age": 0.20, "feedback": 0.25, "cost": 0.10}
    q_typ = min(1.0, pct(ref_vals, 50) / q_ref)      # frame biasa
    fb_typ = 0.60                                     # num_objects==0 -> floor 0.60
    cost = 0.13                                       # ~65ms / 500ms
    u_min = w["quality"] * q_typ + w["age"] * 0.04 + w["feedback"] * fb_typ - w["cost"] * cost
    print(f"\nPerkiraan U minimum (motion=0, quality p50={q_typ:.2f}, "
          f"feedback={fb_typ:.2f}): {u_min:.3f}")
    print(f"Ambang SKIP proposal=0.25 / kode=0.20 -> "
          f"{'SKIP MUNGKIN muncul' if u_min < 0.20 else 'SKIP TETAP TIDAK MUNGKIN'}")

    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump({
                "n_images": len(files),
                "laplacian_var": {k: {"p10": pct(v, 10), "p50": pct(v, 50),
                                      "p90": pct(v, 90), "max": max(v)}
                                  for k, v in lap_by_res.items()},
                "max_conf": {"p10": pct(confs, 10), "p50": pct(confs, 50),
                             "p90": pct(confs, 90), "max": max(confs)},
                "proposed": {"quality_ref": round(q_ref, 2),
                             "REFRESH_CONF_THRESHOLD": thr},
                "predicted_u_min": round(u_min, 4),
            }, f, indent=2)
        print(f"\nDisimpan: {args.out}")


if __name__ == "__main__":
    main()
