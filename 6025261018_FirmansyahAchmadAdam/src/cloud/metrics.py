import csv, os

LOG_DIR = os.path.join(os.path.dirname(__file__), "logs")
os.makedirs(LOG_DIR, exist_ok=True)
LOG_FILE = os.path.join(LOG_DIR, "requests_log.csv")
DET_FILE = os.path.join(LOG_DIR, "detections_log.csv")

DET_HEADER = ["frame", "class_id", "class_name", "conf", "x1", "y1", "x2", "y2"]

HEADER = [
    "mode", "resolution", "payload_bytes",
    "t_send_client", "t_recv_server", "t_done_infer", "t_resp_server",
    "latency_ms_total", "server_proc_ms", "infer_ms",
]

# --- Migrasi 8 -> 10 kolom ---------------------------------------------
# Format skripsi (8 kolom) tidak punya server_proc_ms & infer_ms.
# Tesis menambahkan 2 kolom di atas agar bisa memisahkan waktu murni cloud.
# latency_ms_total tetap ditulis tapi diisi durasi server (bukan end-to-end).
LEGACY_HEADER = HEADER[:8]


def _ensure_header():
    """Pastikan file CSV ada dan headernya sesuai format tesis (10 kolom)."""
    if not os.path.exists(LOG_FILE):
        with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(HEADER)
        return

    try:
        with open(LOG_FILE, "r", newline="", encoding="utf-8") as f:
            first = f.readline().strip()
    except OSError:
        return

    if not first:
        with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(HEADER)
        return

    if first.split(",") == LEGACY_HEADER:
        # file skripsi: pindahkan ke arsip, mulai file baru dengan header lengkap
        legacy_path = os.path.join(LOG_DIR, "requests_log_legacy_8col.csv")
        try:
            os.replace(LOG_FILE, legacy_path)
            print(f"[metrics] Format lama 8 kolom diarsipkan ke: {legacy_path}")
        except OSError as e:
            print(f"[metrics] WARN gagal mengarsipkan log lama: {e}")
        with open(LOG_FILE, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(HEADER)


_ensure_header()


def log_row(mode, resolution, payload_bytes, t_send_client,
            t_recv_server, t_done_infer, t_resp_server,
            server_proc_ms="", infer_ms=""):
    """
    server_proc_ms : durasi server memproses request (DIUKUR DI CLOUD, clock sama)
    infer_ms       : durasi inference YOLO (DIUKUR DI CLOUD, clock sama)

    PENTING: pada setup 2 mesin (laptop edge + PC cloud) clock tidak tersinkron,
    sehingga TIDAK ADA latensi end-to-end yang valid dari sisi cloud.
    Analisis tesis memakai rtt_ms dari edge/edge_rtt_log.csv (camera_client.py).
    Kolom di sini untuk komponen waktu murni cloud.
    """
    # latency_ms_total: durasi server (recv->resp, clock cloud). Catatan: nilai ini
    # BUKAN latensi end-to-end pada setup 2 mesin (clock edge ≠ clock cloud).
    # Kolom ini tetap ada untuk kompatibilitas format skripsi lama.
    latency_ms = ""
    if isinstance(t_recv_server, (int, float)) and isinstance(t_resp_server, (int, float)):
        latency_ms = (t_resp_server - t_recv_server) * 1000.0

    def _fmt(v):
        if isinstance(v, (int, float)):
            return f"{v:.6f}" if abs(v) < 1e5 else f"{v:.2f}"
        return ""

    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        csv.writer(f).writerow([
            mode, resolution, payload_bytes,
            _fmt(t_send_client),
            f"{t_recv_server:.6f}",
            f"{t_done_infer:.6f}",
            f"{t_resp_server:.6f}",
            f"{latency_ms:.2f}" if latency_ms != "" else "",
            f"{server_proc_ms:.2f}" if isinstance(server_proc_ms, (int, float)) else "",
            f"{infer_ms:.2f}" if isinstance(infer_ms, (int, float)) else "",
        ])


def log_detections(frame, detections):
    """
    Simpan deteksi per frame ke detections_log.csv (untuk evaluator).
    frame: identifier dari edge (UTC timestamp atau nama file).
    detections: list dict {class_id, class_name, conf, bbox}
    """
    if not os.path.exists(DET_FILE):
        with open(DET_FILE, "w", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(DET_HEADER)

    with open(DET_FILE, "a", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        for d in detections or []:
            bbox = d.get("bbox") or [None, None, None, None]
            w.writerow([
                frame,
                d.get("class_id", ""),
                d.get("class_name", ""),
                f"{float(d.get('conf', 0.0)):.4f}",
                f"{float(bbox[0]):.1f}" if bbox[0] is not None else "",
                f"{float(bbox[1]):.1f}" if bbox[1] is not None else "",
                f"{float(bbox[2]):.1f}" if bbox[2] is not None else "",
                f"{float(bbox[3]):.1f}" if bbox[3] is not None else "",
            ])

