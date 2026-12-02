# tools/make_trace.py
# Membuat trace video sintetis TERKONTROL + label event sebagai ground truth
# keputusan transmisi.
#
# Kenapa sintetis: penelitian ini menguji KEPUTUSAN TRANSMISI (kapan kirim,
# seberapa besar), bukan akurasi YOLO. Dengan trace terkontrol, kebenaran
# keputusan bisa didefinisikan secara objektif:
#
#   segmen IDLE  -> tidak ada objek bergerak  -> idealnya SKIP atau LOW
#   segmen AKTIF -> objek bergerak/masuk      -> idealnya MEDIUM atau HIGH
#
# Dengan begitu kita bisa menghitung "decision accuracy": berapa persen frame
# yang aksinya sesuai kelas yang diharapkan.
#
# Output:
#   videos/<nama>.mp4    -- video trace
#   videos/<nama>.json   -- metadata: fps, durasi, segmen event
#
# Pakai:
#   python tools/make_trace.py --out-dir videos --name trace_v1 --minutes 20
#
import argparse
import json
import os
import random

import cv2
import numpy as np


def background(w, h, rng):
    """Latar menyerupai lantai/tempat sampah: gradien + tekstur halus."""
    yy = np.linspace(0, 1, h, dtype=np.float32)[:, None]
    base = np.zeros((h, w, 3), np.float32)
    base[:, :, 0] = 70 + 40 * yy     # B
    base[:, :, 1] = 78 + 35 * yy     # G
    base[:, :, 2] = 84 + 30 * yy     # R
    # tekstur halus supaya var(Laplacian) tidak nol (realistis)
    noise = rng.normal(0, 6, (h, w, 3)).astype(np.float32)
    img = np.clip(base + noise, 0, 255).astype(np.uint8)
    # bayangan area tong sampah
    cv2.ellipse(img, (int(w * 0.62), int(h * 0.72)), (int(w * 0.16), int(h * 0.13)),
                0, 0, 360, (48, 52, 58), -1)
    return img


def draw_object(img, cx, cy, size, kind, rng):
    """Gambar objek 'sampah' sederhana dengan warna & bentuk berbeda."""
    if kind == 0:      # botol (hijau)
        cv2.rectangle(img, (cx - size // 4, cy - size // 2),
                      (cx + size // 4, cy + size // 2), (60, 170, 70), -1)
        cv2.rectangle(img, (cx - size // 10, cy - size // 2 - size // 6),
                      (cx + size // 10, cy - size // 2), (40, 140, 50), -1)
    elif kind == 1:    # kaleng (abu metalik)
        cv2.ellipse(img, (cx, cy), (size // 3, size // 2), 0, 0, 360, (170, 175, 180), -1)
        cv2.ellipse(img, (cx, cy - size // 3), (size // 3, size // 8), 0, 0, 360,
                    (200, 205, 210), -1)
    elif kind == 2:    # kertas (putih)
        pts = np.array([[cx - size // 3, cy - size // 3],
                        [cx + size // 3, cy - size // 4],
                        [cx + size // 4, cy + size // 3],
                        [cx - size // 4, cy + size // 3]], np.int32)
        cv2.fillPoly(img, [pts], (225, 228, 232))
    else:              # kantong plastik (biru)
        cv2.ellipse(img, (cx, cy), (size // 2, size // 2), 0, 0, 360, (190, 130, 60), -1)
    return img


def build(minutes, fps, w, h, seed, idle_range=(6, 12), active_range=(3, 6)):
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)

    bg = background(w, h, nrng)
    total_frames = int(minutes * 60 * fps)

    segments = []
    t = 0.0
    while t < minutes * 60:
        idle = rng.uniform(*idle_range)
        act = rng.uniform(*active_range)
        segments.append({"start": round(t, 3), "end": round(t + idle, 3), "state": "idle"})
        t += idle
        if t >= minutes * 60:
            break
        segments.append({"start": round(t, 3), "end": round(t + act, 3), "state": "active"})
        t += act

    return bg, segments, total_frames


def render(out_path, bg, segments, fps, w, h, seed):
    rng = random.Random(seed + 1)
    fourcc = cv2.VideoWriter_fourcc(*"mp4v")
    vw = cv2.VideoWriter(out_path, fourcc, fps, (w, h))
    if not vw.isOpened():
        raise SystemExit(f"Gagal membuka VideoWriter: {out_path}")

    total = int(segments[-1]["end"] * fps)
    si = 0
    obj = None   # state objek yang sedang bergerak
    nrng = np.random.default_rng(seed + 2)

    for k in range(total):
        t = k / fps
        while si < len(segments) - 1 and t >= segments[si]["end"]:
            si += 1
        seg = segments[si]

        frame = bg.copy()

        if seg["state"] == "active":
            if obj is None:
                obj = {
                    "kind": rng.randint(0, 3),
                    # Objek besar + lintasan cepat agar perubahan area cukup
                    # terlihat oleh mean(abs(diff)) pada analisis 640x360.
                    "size": rng.randint(220, 360),
                    "x0": rng.randint(int(w * 0.02), int(w * 0.12)),
                    "x1": rng.randint(int(w * 0.78), int(w * 0.95)),
                    "y": rng.randint(int(h * 0.38), int(h * 0.68)),
                    "t0": seg["start"],
                    "dur": seg["end"] - seg["start"],
                }
            p = min(1.0, max(0.0, (t - obj["t0"]) / max(1e-6, obj["dur"])))
            cx = int(obj["x0"] + (obj["x1"] - obj["x0"]) * p)
            cy = obj["y"] + int(8 * np.sin(p * 6.28))
            frame = draw_object(frame, cx, cy, obj["size"], obj["kind"], rng)
        else:
            obj = None
            # IDLE benar-benar frame identik. Noise per-frame pada codec sintetis
            # akan mendominasi mean(abs(diff)) dan menghasilkan motion palsu.
            # Noise sensor nyata diuji terpisah lewat webcam/video lapangan.

        vw.write(frame)

    vw.release()
    return total


def main():
    ap = argparse.ArgumentParser(description="Buat trace video + label event")
    ap.add_argument("--out-dir", default="videos")
    ap.add_argument("--name", default="trace_v1")
    ap.add_argument("--minutes", type=float, default=20.0)
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--seed", type=int, default=42)
    ap.add_argument("--idle-min", type=float, default=6.0)
    ap.add_argument("--idle-max", type=float, default=12.0)
    ap.add_argument("--active-min", type=float, default=3.0)
    ap.add_argument("--active-max", type=float, default=6.0)
    args = ap.parse_args()

    os.makedirs(args.out_dir, exist_ok=True)
    video_path = os.path.join(args.out_dir, f"{args.name}.mp4")
    meta_path = os.path.join(args.out_dir, f"{args.name}.json")

    bg, segments, _ = build(args.minutes, args.fps, args.width, args.height, args.seed,
                            (args.idle_min, args.idle_max),
                            (args.active_min, args.active_max))
    total = render(video_path, bg, segments, args.fps, args.width, args.height, args.seed)

    meta = {
        "name": args.name,
        "video": os.path.basename(video_path),
        "fps": args.fps,
        "width": args.width,
        "height": args.height,
        "frames": total,
        "duration_s": round(total / args.fps, 3),
        "segments": segments,
        "expected_action": {"idle": ["SKIP", "LOW"], "active": ["MEDIUM", "HIGH"]},
    }
    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2)

    n_idle = sum(1 for s in segments if s["state"] == "idle")
    n_act = sum(1 for s in segments if s["state"] == "active")
    print(f"Video   : {video_path} ({total} frame, {meta['duration_s']}s)")
    print(f"Metadata: {meta_path}")
    print(f"Segmen  : {n_idle} idle, {n_act} active")


if __name__ == "__main__":
    main()
