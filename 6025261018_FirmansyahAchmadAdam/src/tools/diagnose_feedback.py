"""Kenapa FeedbackNeed tidak pernah turun? Ukur dari respons server nyata."""

import io

import requests
from PIL import Image

URL = "http://100.119.141.40:8000/infer"
SRC = Image.open("test_images/sample_5.jpg").convert("RGB")

print("model conf maksimum yang pernah dicapai: ~0.63")
print("median conf (frame berisi deteksi)     : ~0.29")
print()
print("FeedbackNeed = 1 - max_conf  ->  dengan conf 0.29 hasilnya 0.71")
print("Artinya formula ini mengasumsikan model bisa mencapai conf ~1.0.")
print()

rows = []
for size, q in [((640, 360), 70), ((426, 240), 40), ((1280, 720), 85)]:
    img = SRC.resize(size, Image.LANCZOS)
    buf = io.BytesIO()
    img.save(buf, "JPEG", quality=q)
    r = requests.post(
        URL,
        files={"file": ("f.jpg", buf.getvalue(), "image/jpeg")},
        data={"mode": "probe", "resolution": "probe", "t_send_client": "probe"},
        timeout=60,
    )
    fb = r.json()["feedback"]
    need = max(0.0, 1.0 - fb["max_conf"])
    if fb["num_objects"] == 0:
        need = max(need, 0.60)
    if fb["changed"]:
        need = max(need, 0.80)
    if fb["request_refresh"]:
        need = 1.0
    rows.append((size, fb["max_conf"], fb["num_objects"], need))

print("%-12s %8s %5s %10s" % ("resolusi", "max_conf", "obj", "Feedback"))
for size, conf, n, need in rows:
    print("%-12s %8.3f %5d %10.3f" % ("%dx%d" % size, conf, n, need))

print()
print("Lantai U dengan feedback=0.71 (bukan 0.50):")
u = 0.30 * 0.0 + 0.15 * 0.51 + 0.20 * 0.04 + 0.25 * 0.71 - 0.10 * 0.13
print("  U_min = %.3f  ->  %s" % (u, "SKIP mungkin" if u < 0.20 else "SKIP MUSTAHIL"))
print()
print("KESIMPULAN: SKIP terhalang bukan oleh ambang, tapi oleh FeedbackNeed")
print("yang tidak pernah turun karena confidence model rendah secara intrinsik.")
