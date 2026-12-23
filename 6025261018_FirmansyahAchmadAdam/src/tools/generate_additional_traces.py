# tools/generate_additional_traces.py
# Membuat 3 trace video tambahan untuk memperluas cakupan evaluasi tesis:
# 1. trace_dense: aktivitas tinggi (jam sibuk / pembuangan frekuen)
# 2. trace_sparse: aktivitas rendah (area sepi / periode idle panjang)
# 3. trace_dynamic_light: variasi pencahayaan (robustness terhadap bayangan/cahaya)
import argparse
import json
import math
import os
import random
import sys
import time
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
VIDEOS_DIR = ROOT / "edge" / "videos"


def draw_trash_object(img, cx, cy, size, kind):
    """Menggambar objek sampah sintetis realistis."""
    w, h = img.shape[1], img.shape[0]
    cx = max(size, min(w - size, cx))
    cy = max(size, min(h - size, cy))

    if kind == 0:  # Botol plastik hijau
        cv2.rectangle(img, (cx - size // 4, cy - size // 2),
                      (cx + size // 4, cy + size // 2), (55, 160, 65), -1)
        cv2.rectangle(img, (cx - size // 10, cy - size // 2 - size // 6),
                      (cx + size // 10, cy - size // 2), (35, 130, 45), -1)
    elif kind == 1:  # Kaleng minuman metalik
        cv2.ellipse(img, (cx, cy), (size // 3, size // 2), 0, 0, 360, (170, 175, 180), -1)
        cv2.ellipse(img, (cx, cy - size // 3), (size // 3, size // 8), 0, 0, 360, (205, 210, 215), -1)
    elif kind == 2:  # Kertas kardus cokelat
        pts = np.array([[cx - size // 3, cy - size // 3],
                        [cx + size // 3, cy - size // 4],
                        [cx + size // 4, cy + size // 3],
                        [cx - size // 4, cy + size // 3]], np.int32)
        cv2.fillPoly(img, [pts], (80, 120, 165))
    else:  # Kantong kresek biru
        cv2.ellipse(img, (cx, cy), (size // 2, size // 2), 0, 0, 360, (185, 125, 55), -1)
    return img


def create_base_background(w, h, rng):
    """Latar lantai tempat sampah dengan tekstur gradien."""
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    base = np.zeros((h, w, 3), np.float32)
    base[:, :, 0] = 70 + 40 * yy
    base[:, :, 1] = 78 + 35 * yy
    base[:, :, 2] = 84 + 30 * yy
    noise = rng.normal(0, 6, (h, w, 3)).astype(np.float32)
    img = np.clip(base + noise, 0, 255).astype(np.uint8)
    cv2.ellipse(img, (int(w * 0.62), int(h * 0.72)), (int(w * 0.16), int(h * 0.13)),
                0, 0, 360, (48, 52, 58), -1)
    return img


def generate_trace(name, duration_s, fps, w, h, idle_range, active_range, seed, dynamic_light=False):
    out_mp4 = VIDEOS_DIR / f"{name}.mp4"
    out_json = VIDEOS_DIR / f"{name}.json"
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)

    bg_base = create_base_background(w, h, nrng)

    # 1. Susun segmen event
    segments = []
    t = 0.0
    while t < duration_s:
        idle = rng.uniform(*idle_range)
        act = rng.uniform(*active_range)
        segments.append({"start": round(t, 3), "end": round(t + idle, 3), "state": "idle"})
        t += idle
        if t >= duration_s:
            break
        segments.append({"start": round(t, 3), "end": round(t + act, 3), "state": "active"})
        t += act

    # 2. Render video frame by frame
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    vw = cv2.VideoWriter(str(out_mp4), fourcc, fps, (w, h))
    if not vw.isOpened():
        raise SystemExit(f"Gagal membuka VideoWriter: {out_mp4}")

    total_frames = int(segments[-1]["end"] * fps)
    si = 0
    obj = None

    for k in range(total_frames):
        t_curr = k / fps
        while si < len(segments) - 1 and t_curr >= segments[si]["end"]:
            si += 1
        seg = segments[si]

        # Efek variasi cahaya dinamis (jika diaktifkan)
        if dynamic_light:
            light_mult = 1.0 + 0.12 * math.sin(2 * math.pi * t_curr / 20.0)
            frame = np.clip(bg_base.astype(np.float32) * light_mult, 0, 255).astype(np.uint8)
        else:
            frame = bg_base.copy()

        if seg["state"] == "active":
            if obj is None:
                obj = {
                    "kind": rng.randint(0, 3),
                    "size": rng.randint(220, 360),
                    "x0": rng.randint(int(w * 0.05), int(w * 0.15)),
                    "x1": rng.randint(int(w * 0.75), int(w * 0.90)),
                    "y": rng.randint(int(h * 0.40), int(h * 0.65)),
                    "t0": seg["start"],
                    "dur": seg["end"] - seg["start"],
                }
            progress = min(1.0, max(0.0, (t_curr - obj["t0"]) / max(1e-6, obj["dur"])))
            cx = int(obj["x0"] + (obj["x1"] - obj["x0"]) * progress)
            cy = obj["y"] + int(8 * math.sin(progress * 6.28))
            frame = draw_trash_object(frame, cx, cy, obj["size"], obj["kind"])
        else:
            obj = None

        vw.write(frame)

    vw.release()

    meta = {
        "name": name,
        "video": f"{name}.mp4",
        "fps": fps,
        "width": w,
        "height": h,
        "frames": total_frames,
        "duration_s": round(total_frames / fps, 3),
        "segments": segments,
        "expected_action": {"idle": ["SKIP", "LOW"], "active": ["MEDIUM", "HIGH"]},
    }
    out_json.write_text(json.dumps(meta, indent=2), encoding="utf-8")

    n_idle = sum(1 for s in segments if s["state"] == "idle")
    n_act = sum(1 for s in segments if s["state"] == "active")
    print(f"[OK] {name}: {out_mp4.name} ({total_frames} frames, {meta['duration_s']}s) -> {n_idle} idle, {n_act} active")


def main():
    print("=" * 70)
    print("MEMBUAT 3 TRACE VIDEO TAMBAHAN UNTUK PENGUJIAN MENYELURUH TESIS")
    print("=" * 70)
    VIDEOS_DIR.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # 1. Trace Dense: Aktivitas Tinggi (Jam Sibuk)
    # 2 menit, idle pendek (3-6s), event aktif sering (3-6s)
    generate_trace("trace_dense", duration_s=110, fps=30, w=1280, h=720,
                   idle_range=(3.0, 6.0), active_range=(3.0, 6.0), seed=101)

    # 2. Trace Sparse: Aktivitas Rendah (Area Sepi / Malam Hari)
    # 2.5 menit, idle panjang (12-25s), event aktif jarang (2-4s)
    generate_trace("trace_sparse", duration_s=130, fps=30, w=1280, h=720,
                   idle_range=(12.0, 25.0), active_range=(2.5, 4.5), seed=202)

    # 3. Trace Dynamic Light: Pergeseran Cahaya & Bayangan
    # 2 menit, variasi pencahayaan sinusoidal, idle 6-12s, active 3-5s
    generate_trace("trace_dynamic_light", duration_s=110, fps=30, w=1280, h=720,
                   idle_range=(6.0, 12.0), active_range=(3.0, 5.0), seed=303, dynamic_light=True)

    dt = time.time() - t0
    print("=" * 70)
    print(f"Selesai membuat 3 trace tambahan dalam {dt:.1f} detik.")


if __name__ == "__main__":
    main()
