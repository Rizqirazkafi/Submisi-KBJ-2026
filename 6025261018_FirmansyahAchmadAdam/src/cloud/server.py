# cloud/server.py
import io
import time
from threading import Lock

from fastapi import FastAPI, UploadFile, File, Form
from fastapi.responses import StreamingResponse
from PIL import Image, ImageDraw, ImageFont

from inference import run_inference_pil
import metrics

app = FastAPI()

latest_frame = None
latest_lock = Lock()

# --- Feedback state untuk mekanisme closed-loop AITS-Edge ---
_fb_lock = Lock()
_fb_state = {
    "classes": [],      # daftar kelas pada inferensi sebelumnya
    "count": 0,
    "max_conf": 0.0,
}
# Ambang untuk memutuskan server "butuh citra baru".
# Dikalibrasi dari distribusi confidence model pada data uji (tools/calibrate.py):
# conf semua deteksi p25=0.14, p50=0.16, p75=0.27, p90=0.45.
# Nilai lama 0.45 berada DI ATAS hampir seluruh confidence model, sehingga
# request_refresh selalu true -> FeedbackNeed jenuh -> aksi SKIP mustahil.
# p75 dipilih agar sinyal refresh benar-benar bervariasi: hanya ~25% deteksi
# terbaik yang dianggap cukup yakin untuk tidak meminta frame baru.
REFRESH_CONF_THRESHOLD = 0.27
REFRESH_COUNT_THRESHOLD = 2     # objek terlalu banyak -> occluded/kabur -> refresh


def annotate_frame(img: Image.Image, result: dict) -> bytes:
    """
    Menggambar bounding box dan label ORGANIK / NON ORGANIK
    berdasarkan result = {"detections": [...]} dari inference.py
    """
    annotated = img.copy()
    draw = ImageDraw.Draw(annotated)
    font = ImageFont.load_default()

    dets = result.get("detections") or []

    if not dets:
        # tulis supaya kelihatan overlay hidup
        text = "NO DETECTION"
        pad = 6
        x0, y0 = 0, 0
        x1b, y1b, x2b, y2b = draw.textbbox((0, 0), text, font=font)
        tw, th = x2b - x1b, y2b - y1b
        draw.rectangle([x0, y0, x0 + tw + 2 * pad, y0 + th + 2 * pad], fill="black")
        draw.text((x0 + pad, y0 + pad), text, font=font, fill="white")
    else:
        for det in dets:
            bbox = det.get("bbox")
            if not bbox or len(bbox) != 4:
                continue
            x1, y1, x2, y2 = map(int, bbox)

            cls_id = int(det.get("class_id", 0))
            raw_label = str(det.get("class_name", "sampah")).lower()
            conf = float(det.get("conf", 0.0))

            # --- MAPPING ORGANIK / NON ORGANIK ---
            # sesuaikan sesuai dataset-mu.
            # contoh:
            #   kalau class_name mengandung "organik" -> ORGANIK
            #   selain itu -> NON ORGANIK
            if "organik" in raw_label and "non" not in raw_label and "anor" not in raw_label:
                label_text = "ORGANIK"
                color = "green"
            elif "non" in raw_label or "anor" in raw_label:
                label_text = "NON ORGANIK"
                color = "red"
            else:
                # kalau cuma "sampah", pakai satu kelas saja; ubah kalau nanti multi-class
                label_text = "NON ORGANIK"
                color = "red"
            # --------------------------------------

            label_text = f"{label_text} {conf:.2f}"

            # box
            draw.rectangle([x1, y1, x2, y2], outline=color, width=4)

            # text background di atas box
            pad = 4
            x1b, y1b, x2b, y2b = draw.textbbox((0, 0), label_text, font=font)
            tw, th = x2b - x1b, y2b - y1b
            y_text_top = max(y1 - th - 2 * pad, 0)
            draw.rectangle(
                [x1, y_text_top, x1 + tw + 2 * pad, y_text_top + th + 2 * pad],
                fill=color,
            )
            draw.text((x1 + pad, y_text_top + pad), label_text, font=font, fill="black")

    buf = io.BytesIO()
    annotated.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@app.get("/health")
def health():
    return {"ok": True}


def build_feedback(result: dict) -> dict:
    """
    Ringkasan hasil deteksi yang dikirim balik ke edge (closed-loop).

    max_conf   : confidence tertinggi pada frame ini
    num_objects: jumlah objek terdeteksi
    changed    : apakah himpunan kelas berubah dibanding inferensi sebelumnya
    request_refresh : apakah server minta edge mengirim citra baru segera
    """
    global _fb_state

    dets = result.get("detections") or []
    classes = sorted(str(d.get("class_name", "")) for d in dets)
    max_conf = max((float(d.get("conf", 0.0)) for d in dets), default=0.0)
    n = len(dets)

    with _fb_lock:
        prev_classes = list(_fb_state["classes"])
        changed = bool(prev_classes) and classes != prev_classes
        prev_count = _fb_state["count"]

        # Server minta refresh bila:
        #  - ada deteksi tapi semua confidence rendah (ragu)
        #  - ada deteksi namun confidence turun dibanding frame sebelumnya
        #  - jumlah objek berubah banyak (kemungkinan frame kabur/tertutup)
        low_conf = (n > 0 and max_conf < REFRESH_CONF_THRESHOLD)
        conf_drop = (n > 0 and max_conf + 0.15 < _fb_state["max_conf"])
        count_jump = abs(n - prev_count) >= REFRESH_COUNT_THRESHOLD
        request_refresh = bool(low_conf or conf_drop or count_jump)

        _fb_state = {"classes": classes, "count": n, "max_conf": max_conf}

    return {
        "max_conf": round(max_conf, 4),
        "num_objects": n,
        "classes": classes,
        "changed": changed,
        "request_refresh": request_refresh,
    }


@app.post("/infer")
async def infer(
    file: UploadFile = File(...),
    mode: str = Form("snapshot"),
    resolution: str = Form("unknown"),
    t_send_client: str = Form(""),
):
    t_recv_server = time.perf_counter()

    raw = await file.read()
    img = Image.open(io.BytesIO(raw)).convert("RGB")

    # inference
    t_start_infer = time.perf_counter()
    result = run_inference_pil(img)
    t_done_infer = time.perf_counter()
    infer_ms = (t_done_infer - t_start_infer) * 1000.0
    print("[DEBUG] result from model:", result)

    # feedback closed-loop untuk frame berikutnya di edge
    feedback = build_feedback(result)

    # anotasi setelah infer; t_done_infer dihitung ulang agar mencakup anotasi
    try:
        annotated_bytes = annotate_frame(img, result)
    except Exception as e:
        print("[WARN] anotasi gagal:", e)
        annotated_bytes = raw

    global latest_frame
    with latest_lock:
        latest_frame = annotated_bytes

    t_resp_server = time.perf_counter()
    t_done_infer = t_resp_server  # anotasi selesai == server siap respons
    # Catatan metodologi: hanya selisih clock pada MESIN YANG SAMA yang valid.
    # RTT end-to-end diukur di edge (lihat camera_client.py), karena clock
    # laptop edge dan PC cloud tidak tersinkronisasi.
    server_proc_ms = (t_resp_server - t_recv_server) * 1000.0

    try:
        metrics.log_row(
            mode,
            resolution,
            len(raw),
            t_send_client,
            t_recv_server,
            t_done_infer,
            t_resp_server,
            server_proc_ms,
            infer_ms,
        )
        # simpan deteksi per-frame untuk evaluator (ground truth)
        metrics.log_detections(t_send_client or f"{t_recv_server:.6f}",
                               result.get("detections"))
    except Exception as e:
        print("[WARN] gagal log:", e)

    return {
        "ok": True,
        "mode": mode,
        "resolution": resolution,
        "server_proc_ms": server_proc_ms,
        "infer_ms": infer_ms,
        "feedback": feedback,
        "result": result,
    }


def mjpeg_generator(boundary: str):
    global latest_frame
    while True:
        frame = None
        with latest_lock:
            if latest_frame is not None:
                frame = latest_frame

        if frame is not None:
            header = (
                f"--{boundary}\r\n"
                f"Content-Type: image/jpeg\r\n"
                f"Content-Length: {len(frame)}\r\n\r\n"
            ).encode()
            yield header + frame + b"\r\n"

        time.sleep(0.1)


@app.get("/video")
async def video_stream():
    boundary = "frame"
    return StreamingResponse(
        mjpeg_generator(boundary),
        media_type=f"multipart/x-mixed-replace; boundary={boundary}",
    )
