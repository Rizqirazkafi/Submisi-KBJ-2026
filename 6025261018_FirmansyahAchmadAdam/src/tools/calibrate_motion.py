# tools/calibrate_motion.py
# Kalibrasi motion_threshold dari trace video berlabel event.
# Tujuan: pisahkan distribusi motion IDLE vs ACTIVE secara data-driven.
#
# Menghitung mean(abs(diff)) pada ukuran analisis 640x360 dengan stride sesuai
# interval eksperimen. Threshold normalisasi diset ke p90 ACTIVE, sehingga
# motion score ~1 untuk gerak kuat; nilai ambang aksi tetap ditentukan policy.
#
import argparse
import json
import sys
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "edge"))
from camera_client import _extract_gray  # noqa: E402


def state_at(t, segs):
    for s in segs:
        if s["start"] <= t < s["end"]:
            return s["state"]
    return "idle"


def main():
    ap = argparse.ArgumentParser(description="Kalibrasi motion_threshold")
    ap.add_argument("--video", required=True)
    ap.add_argument("--meta", required=True)
    ap.add_argument("--interval", type=float, default=0.5)
    ap.add_argument("--max-frames", type=int, default=1000)
    args = ap.parse_args()

    meta = json.load(open(args.meta, encoding="utf-8"))
    cap = cv2.VideoCapture(args.video)
    fps = cap.get(cv2.CAP_PROP_FPS) or meta["fps"]
    stride = max(1, int(round(fps * args.interval)))

    vals = {"idle": [], "active": []}
    prev = None
    idx = 0
    n = 0
    while n < args.max_frames:
        cap.set(cv2.CAP_PROP_POS_FRAMES, idx)
        ok, frame = cap.read()
        if not ok:
            break
        gray = _extract_gray(frame_bgr=frame)
        if prev is not None:
            diff = float(np.mean(np.abs(gray.astype(np.int16) - prev.astype(np.int16))))
            vals[state_at(idx / fps, meta["segments"])].append(diff)
        prev = gray
        idx += stride
        n += 1
    cap.release()

    for state in ("idle", "active"):
        v = vals[state]
        print(f"{state:<7} n={len(v):<4} "
              f"p50={np.percentile(v,50):.3f} p90={np.percentile(v,90):.3f} "
              f"p95={np.percentile(v,95):.3f} max={max(v):.3f}")

    idle_p95 = float(np.percentile(vals["idle"], 95))
    active_p10 = float(np.percentile(vals["active"], 10))
    active_p90 = float(np.percentile(vals["active"], 90))
    midpoint = (idle_p95 + active_p10) / 2
    print(f"\nBatas separasi idle/active (midpoint): {midpoint:.3f}")
    print(f"Usulan motion_threshold (active p90) : {active_p90:.3f}")
    print(f"Dengan nilai ini: idle score p95={idle_p95/active_p90:.3f}, "
          f"active score p10={active_p10/active_p90:.3f}")


if __name__ == "__main__":
    main()
