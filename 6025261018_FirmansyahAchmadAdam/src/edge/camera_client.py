# edge/camera_client.py
# Edge client untuk TESIS: laptop Ubuntu 1 core / 1 thread.
#
# Dua mode:
#   --mode fixed     : perilaku lama (resolusi & interval tetap) -> baseline skripsi
#   --mode adaptive  : AITS-Edge; utility per frame -> aksi SKIP/LOW/MEDIUM/HIGH
#                      (lihat edge/adaptive.py)
#
# Metrik waktu (di edge, clock tunggal):
#   encode_ms : baca + resize + encode JPEG
#   rtt_ms    : HTTP request->response SAJA
#   e2e_ms    : encode mulai -> response diterima (= encode_ms + rtt_ms)
#
# Sumber gambar:
#   --source images  : folder test_images/ (deterministik)
#   --source webcam  : webcam (index --camera)
#
import argparse
import csv
import glob
import io
import os
import random
import sys
import time
from datetime import datetime, timezone

import requests

try:
    from PIL import Image
except ImportError:
    Image = None

try:
    import cv2
except ImportError:
    cv2 = None

try:
    import numpy as np
except ImportError:
    np = None

# adaptive.py ada di folder yang sama
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from adaptive import ACTIONS, UtilityEngine  # noqa: E402

RTT_LOG = os.path.join(os.path.dirname(os.path.abspath(__file__)), "edge_rtt_log.csv")
RTT_HEADER = [
    "timestamp_utc", "frame_id", "mode", "resolution", "action", "sent",
    "payload_bytes", "quality", "encode_ms", "rtt_ms", "e2e_ms",
    "server_proc_ms", "infer_ms", "max_conf", "num_objects",
    "utility", "motion", "quality_score", "age", "feedback", "cost", "status",
    "sent_res", "policy", "forced", "video_ts_ms",
]


def log_rtt_row(row, path=None):
    """Catat hasil 1 keputusan (kirim atau SKIP) ke CSV di sisi edge."""
    path = path or RTT_LOG
    exists = os.path.exists(path)
    parent = os.path.dirname(os.path.abspath(path))
    if parent:
        os.makedirs(parent, exist_ok=True)
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        if not exists:
            w.writerow(RTT_HEADER)
        w.writerow(row)


def _num(v):
    """Format float aman untuk CSV."""
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return f"{v:.2f}"
    return ""


ANALYSIS_SIZE = (640, 360)  # ukuran kanonik untuk Motion & Quality


def _extract_gray(path=None, frame_bgr=None):
    """
    Ambil citra grayscale untuk analisis utilitas.

    PENTING (metodologi): frame selalu dinormalkan ke ANALYSIS_SIZE sebelum
    diukur. Tanpa ini, var(Laplacian) berubah hanya karena resolusi sumber
    (p50: 951 @320p vs 127 @1280p), sehingga komponen Quality tidak lagi
    sebanding antar skenario dan bobot utility kehilangan makna.

    Sumber images : pakai PIL (tanpa cv2).
    Sumber webcam/video : pakai cv2.
    """
    if np is None:
        raise SystemExit("NumPy tidak terpasang. Jalankan: pip install numpy")
    if frame_bgr is not None:
        gray = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY)
        if (gray.shape[1], gray.shape[0]) != ANALYSIS_SIZE:
            gray = cv2.resize(gray, ANALYSIS_SIZE, interpolation=cv2.INTER_AREA)
        return gray
    # PIL: konversi ke L (luminance) + normalisasi ukuran
    gray = Image.open(path).convert("L").resize(ANALYSIS_SIZE, Image.LANCZOS)
    return np.asarray(gray, dtype=np.uint8)


RESOLUTIONS = {
    # label  : (width, height)
    "320p": (426, 240),
    "640p": (640, 360),
    "1280p": (1280, 720),
}


def parse_resolution(label):
    """
    Terima label bebas dari scenarios.yaml, contoh '640p_i1s' atau '640p'.
    Ukuran diambil dari token resolusi di dalam label (label bebas diawali
    baseline_/adaptive_, cth 'baseline_320p_i0_5s'); label utuh dikirim
    ke server untuk pengelompokan CSV.
    """
    label = str(label).lower()
    for key in ("1280p", "640p", "320p"):
        if key in label:
            return key, RESOLUTIONS[key]
    return "640p", RESOLUTIONS["640p"]  # fallback aman


def load_images(dir_path):
    files = glob.glob(os.path.join(dir_path, "*.jpg")) + glob.glob(os.path.join(dir_path, "*.png"))
    if not files:
        raise SystemExit(f"Folder gambar kosong: {dir_path}")
    files.sort()
    random.shuffle(files)
    return files


def prepare_image_from_file(path, size, quality):
    """Baca file, resize (PIL) bila perlu, lalu encode JPEG."""
    if Image is None:
        raise SystemExit("Pillow tidak terpasang. Jalankan: pip install pillow")

    img = Image.open(path).convert("RGB")
    if size is not None:
        img = img.resize(size, Image.LANCZOS)

    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=quality)
    return buf.getvalue()


def read_video_frame(cap, stride, loop):
    """
    Baca 1 frame edge dari video, dengan melewati (stride-1) frame di antaranya
    supaya laju scene setara kamera nyata (stride = fps_video * interval).

    return: (ok, frame_bgr)
    """
    ok, frame = cap.read()
    if not ok:
        if not loop:
            return False, None
        cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
        ok, frame = cap.read()
        if not ok:
            return False, None

    for _ in range(max(0, stride - 1)):
        if not cap.grab():
            if loop:
                cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                cap.grab()
                continue
            break
    return True, frame


def send_frame(url, img_bytes, mode, resolution, ts_iso, timeout):
    files = {"file": ("frame.jpg", img_bytes, "image/jpeg")}
    data = {
        "mode": mode,
        "resolution": resolution,
        "t_send_client": ts_iso,
    }
    return requests.post(url, files=files, data=data, timeout=timeout)



def main():
    ap = argparse.ArgumentParser(description="Edge client (laptop Ubuntu 1-core) -> cloud /infer")
    ap.add_argument("--server_url", required=True, help="contoh: http://192.168.18.4:8000/infer")
    ap.add_argument("--resolution", default="640p",
                    help="label resolusi; prefiks 320p/640p/1280p menentukan ukuran "
                         "(boleh suffiks skenario, cth: 640p_i1s)")
    ap.add_argument("--interval", type=float, default=1.0,
                    help="detik antar frame (start-to-start). Mode adaptive: laju capture.")
    ap.add_argument("--count", type=int, default=0, help="jumlah frame; 0 = tak hingga")
    ap.add_argument("--source", choices=["images", "webcam", "video"], default="images")
    ap.add_argument("--dir", default="test_images", help="folder gambar (--source images)")
    ap.add_argument("--camera", type=int, default=0, help="index webcam (--source webcam)")
    ap.add_argument("--video", default="", help="path file video (--source video)")
    ap.add_argument("--loop", action="store_true",
                    help="putar ulang video dari awal saat habis (--source video)")
    ap.add_argument("--quality", type=int, default=85, help="kualitas JPEG (mode fixed)")
    ap.add_argument("--timeout", type=float, default=30.0)
    ap.add_argument("--show-json", action="store_true")

    # --- AITS-Edge adaptive ---
    ap.add_argument("--mode", choices=["fixed", "adaptive"], default="fixed",
                    help="fixed = baseline (resolusi/quality tetap); "
                         "adaptive = AITS-Edge (utility -> SKIP/LOW/MEDIUM/HIGH)")
    ap.add_argument("--weights", type=str, default="",
                    help="override bobot utility, cth: motion=0.3,feedback=0.4")
    ap.add_argument("--thresholds", type=str, default="",
                    help="override ambang aksi, cth: SKIP=0.2,LOW=0.45,MEDIUM=0.7")
    ap.add_argument("--force-interval", type=float, default=5.0,
                    help="anti-starvation: paksa MEDIUM jika belum kirim (detik)")
    ap.add_argument("--policy", choices=["utility", "motion"], default="utility",
                    help="utility = AITS-Edge penuh; motion = pembanding motion-only (RQ1)")
    ap.add_argument("--no-feedback", action="store_true",
                    help="ablation RQ2: abaikan detection feedback dari cloud")
    ap.add_argument("--log", default="",
                    help="path CSV log RTT (default: edge_rtt_log.csv di folder script)")
    ap.add_argument("--pin-cpu", type=int, default=0,
                    help="batasi proses ke N core (profil Raspberry Pi: 1); 0 = semua core")
    args = ap.parse_args()

    if args.pin_cpu > 0:
        # Emulasi kemampuan edge kelas Raspberry Pi pada mesin multicore.
        import psutil
        cores = sorted(psutil.Process().cpu_affinity())[:args.pin_cpu]
        psutil.Process().cpu_affinity(cores)
        print(f"[pin-cpu] proses dibatasi ke {len(cores)} core: {cores}")

    def _parse_kv(s):
        out = {}
        for part in (s or "").split(","):
            part = part.strip()
            if not part:
                continue
            k, _, v = part.partition("=")
            out[k.strip()] = float(v)
        return out

    _res_size = parse_resolution(args.resolution)[1]
    mode = {"images": "snapshot", "webcam": "webcam", "video": "video"}[args.source]
    log_path = args.log or RTT_LOG

    engine = None
    if args.mode == "adaptive":
        params = {
            "force_interval_s": args.force_interval,
            "policy": args.policy,
            "use_feedback": not args.no_feedback,
        }
        engine = UtilityEngine(
            weights=_parse_kv(args.weights) or None,
            thresholds=_parse_kv(args.thresholds) or None,
            params=params,
        )

    cap = None
    files = None
    video_stride = 1          # --source video: jumlah frame video per 1 frame edge
    video_fps = 0.0
    if args.source == "images":
        files = load_images(args.dir)
    else:
        if cv2 is None:
            raise SystemExit("OpenCV tidak terpasang. Jalankan: pip install opencv-python")
        if args.source == "video":
            if not args.video:
                raise SystemExit("Isi --video PATH, contoh: --source video --video sampah.mp4 --loop")
            cap = cv2.VideoCapture(args.video)
            if not cap.isOpened():
                raise SystemExit(f"File video tidak bisa dibuka: {args.video}")
            video_fps = cap.get(cv2.CAP_PROP_FPS) or 0.0
            if video_fps <= 0:
                video_fps = 30.0
            # Agar laju scene setara kamera nyata: 1 frame edge = interval detik video.
            video_stride = max(1, int(round(video_fps * args.interval)))
        else:
            cap = cv2.VideoCapture(args.camera)
            if not cap.isOpened():
                raise SystemExit(f"Webcam index {args.camera} tidak bisa dibuka")
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, _res_size[0])
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, _res_size[1])

    total = args.count if args.count > 0 else float("inf")
    print(f"Target      : {args.server_url}")
    print(f"Edge        : laptop (1 core / 1 thread)")
    print(f"Mode        : {args.mode}; source={mode}; "
          f"res={args.resolution} {_res_size[0]}x{_res_size[1]}; interval={args.interval}s")
    print(f"Count       : {args.count or 'infinite'}; quality={args.quality}")
    if engine is not None:
        print(f"Weights     : {engine.weights}")
        print(f"Thresholds  : {engine.thresholds}")
        print(f"Actions     : {ACTIONS}")
    print(f"RTT log     : {log_path}")
    print()

    n_frames = 0
    n_sent = 0
    n_skipped = 0
    i = 0
    next_due = time.perf_counter()  # jadwal frame (start-to-start)
    try:
        while n_frames < total:
            t_start = time.perf_counter()
            now = time.monotonic()
            ts_utc = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%fZ")

            # --- ambil frame mentah ---
            video_ts_ms = ""
            try:
                if args.source == "images":
                    path = files[i % len(files)]
                    label = os.path.basename(path)
                    frame_bgr = None
                else:
                    label = "webcam" if args.source == "webcam" else os.path.basename(args.video)
                    if args.source == "video":
                        # posisi waktu di dalam video (detik) -> untuk memetakan
                        # keputusan ke label event ground truth.
                        pos = cap.get(cv2.CAP_PROP_POS_MSEC) or 0.0
                        video_ts_ms = pos
                        ok, frame_bgr = read_video_frame(cap, video_stride, args.loop)
                    else:
                        video_ts_ms = ""
                        ok, frame_bgr = cap.read()
                    if not ok:
                        raise RuntimeError(f"Gagal baca frame {args.source}")
            except Exception as e:
                print(f"[{time.strftime('%H:%M:%S')}] capture ERR: {e}")
                next_due += args.interval
                sleep_s = next_due - time.perf_counter()
                if sleep_s > 0:
                    time.sleep(sleep_s)
                else:
                    next_due = time.perf_counter()
                i += 1
                continue

            # --- tentukan aksi (adaptive) atau konfigurasi tetap (fixed) ---
            state = {}
            frame_id = n_frames + 1
            if engine is not None:
                try:
                    gray = _extract_gray(path if frame_bgr is None else None, frame_bgr)
                except Exception as e:
                    print(f"[{time.strftime('%H:%M:%S')}] analisis ERR: {e}")
                    gray = None
                action, state = engine.decide(gray, now=now)
                frame_id = engine.frame_id
                if action == "SKIP":
                    n_skipped += 1
                    log_rtt_row([
                        ts_utc, frame_id, mode, args.resolution, "SKIP", 0,
                        0, 0, "", "", "", "", "", "", "",
                        _num(state["utility"]), _num(state["motion"]),
                        _num(state["quality"]), _num(state["age"]),
                        _num(state["feedback"]), _num(state["cost"]), "skip", "",
                        args.policy, int(bool(state.get("forced"))),
                        _num(video_ts_ms) if video_ts_ms != "" else "",
                    ], path=log_path)
                    print(f"[{time.strftime('%H:%M:%S')}] f{frame_id} SKIP  "
                          f"U={state['utility']:.3f} (m={state['motion']:.2f} "
                          f"q={state['quality']:.2f} a={state['age']:.2f} "
                          f"fb={state['feedback']:.2f} c={state['cost']:.2f})")
                    n_frames += 1
                    i += 1
                    next_due += args.interval
                    sleep_s = next_due - time.perf_counter()
                    if sleep_s > 0:
                        time.sleep(sleep_s)
                    else:
                        next_due = time.perf_counter()
                    continue

                conf = ACTIONS[action]
                use_res = conf["res"]
                use_quality = conf["quality"]
            else:
                action = "FIXED"
                use_res = args.resolution
                use_quality = args.quality

            _, size = parse_resolution(use_res)

            # --- encode payload ---
            try:
                if frame_bgr is None:
                    img_bytes = prepare_image_from_file(path, size, use_quality)
                else:
                    if cv2 is None:
                        raise RuntimeError("cv2 diperlukan untuk sumber webcam")
                    fr = cv2.resize(frame_bgr, size, interpolation=cv2.INTER_AREA)
                    ok_e, buf = cv2.imencode(
                        ".jpg", fr, [int(cv2.IMWRITE_JPEG_QUALITY), use_quality]
                    )
                    if not ok_e:
                        raise RuntimeError("Gagal encode JPEG")
                    img_bytes = buf.tobytes()
            except Exception as e:
                print(f"[{time.strftime('%H:%M:%S')}] encode ERR: {e}")
                next_due += args.interval
                sleep_s = next_due - time.perf_counter()
                if sleep_s > 0:
                    time.sleep(sleep_s)
                else:
                    next_due = time.perf_counter()
                i += 1
                continue

            t_encode = time.perf_counter()

            # --- kirim ke cloud ---
            try:
                r = send_frame(args.server_url, img_bytes, mode, use_res,
                               ts_utc, args.timeout)
            except requests.exceptions.RequestException as e:
                print(f"[{time.strftime('%H:%M:%S')}] f{frame_id} {label} -> ERR: {e}")
                if engine is not None:
                    engine.record_send(now, engine.params["rtt_ref_ms"])
                next_due += args.interval
                sleep_s = next_due - time.perf_counter()
                if sleep_s > 0:
                    time.sleep(sleep_s)
                else:
                    next_due = time.perf_counter()
                i += 1
                continue

            t_recv = time.perf_counter()
            e2e_ms = (t_recv - t_start) * 1000.0
            encode_ms = (t_encode - t_start) * 1000.0
            rtt_ms = e2e_ms - encode_ms

            payload = None
            server_proc_ms = ""
            infer_ms = ""
            max_conf = ""
            num_objects = ""
            status = r.status_code
            try:
                payload = r.json()
                status = "ok" if payload.get("ok") else str(r.status_code)
                server_proc_ms = payload.get("server_proc_ms") or ""
                infer_ms = payload.get("infer_ms") or ""
                fb = payload.get("feedback") or {}
                max_conf = fb.get("max_conf", "")
                num_objects = fb.get("num_objects", "")
                if engine is not None:
                    engine.set_feedback(payload)   # <-- loop tertutup
            except Exception:
                pass

            if engine is not None:
                engine.record_send(now, rtt_ms)

            log_rtt_row([
                ts_utc, frame_id, mode, args.resolution, action, 1,
                len(img_bytes), use_quality,
                f"{encode_ms:.2f}", f"{rtt_ms:.2f}", f"{e2e_ms:.2f}",
                _num(server_proc_ms), _num(infer_ms), _num(max_conf), _num(num_objects),
                _num(state.get("utility", "")), _num(state.get("motion", "")),
                _num(state.get("quality", "")), _num(state.get("age", "")),
                _num(state.get("feedback", "")), _num(state.get("cost", "")),
                status, use_res,
                args.policy, int(bool(state.get("forced"))),
                _num(video_ts_ms) if video_ts_ms != "" else "",
            ], path=log_path)

            line = (
                f"[{time.strftime('%H:%M:%S')}] f{frame_id} {action:<6} {label} -> {r.status_code}, "
                f"rtt={rtt_ms:.1f}ms, e2e={e2e_ms:.1f}ms, enc={encode_ms:.1f}ms, "
                f"bytes={len(img_bytes)}"
            )
            if state:
                line += f", U={state['utility']:.3f}"
            if isinstance(server_proc_ms, (int, float)):
                line += f", srv={server_proc_ms:.1f}ms"
            if isinstance(infer_ms, (int, float)):
                line += f", inf={infer_ms:.1f}ms"
            if isinstance(num_objects, int):
                line += f", obj={num_objects}"
            print(line)
            if args.show_json and payload is not None:
                print(payload)

            n_sent += 1
            n_frames += 1
            i += 1

            # Jadwal frame berikutnya (start-to-start)
            next_due += args.interval
            sleep_s = next_due - time.perf_counter()
            if sleep_s > 0:
                time.sleep(sleep_s)
            else:
                late_ms = -sleep_s * 1000.0
                print(f"  [WARN] overlap {late_ms:.0f}ms: pemrosesan > interval "
                      f"{args.interval}s; jadwal di-reset.")
                next_due = time.perf_counter()
    except KeyboardInterrupt:
        print("\nDihentikan oleh pengguna.")
    finally:
        print(f"\n[SUMMARY] frame={n_frames} terkirim={n_sent} skip={n_skipped}")
        if cap is not None:
            cap.release()


if __name__ == "__main__":
    main()
