"""Cek kelayakan aksi SKIP secara analitis (tanpa menjalankan eksperimen)."""

WEIGHTS = {"motion": 0.30, "quality": 0.15, "age": 0.20, "feedback": 0.25, "cost": 0.10}
THRESH_KODE = {"SKIP": 0.20, "LOW": 0.45, "MEDIUM": 0.70}
THRESH_PROPOSAL = {"SKIP": 0.25, "LOW": 0.45, "MEDIUM": 0.65}

# Nilai komponen saat kondisi paling "tidak layak kirim":
#   motion = 0        (tidak ada gerakan)
#   quality = 0.51    (p50 var Laplacian data uji / quality_ref 3400)
#   age = 0.04        (baru saja kirim, 0.2s / age_max 5s)
#   feedback = 0.50   (cold start: nilai netral terendah yang mungkin)
#   cost = 0.13       (~65ms / rtt_ref 500ms)
BEST_CASE = {"motion": 0.0, "quality": 0.51, "age": 0.04, "feedback": 0.50, "cost": 0.13}

u_min = (WEIGHTS["motion"] * BEST_CASE["motion"]
         + WEIGHTS["quality"] * BEST_CASE["quality"]
         + WEIGHTS["age"] * BEST_CASE["age"]
         + WEIGHTS["feedback"] * BEST_CASE["feedback"]
         - WEIGHTS["cost"] * BEST_CASE["cost"])

print("U minimum yang mungkin dicapai = %.4f" % u_min)
print()
for nama, thr in (("kode", THRESH_KODE), ("proposal", THRESH_PROPOSAL)):
    print("%-9s ambang SKIP=%.2f -> %s" % (
        nama, thr["SKIP"],
        "SKIP MUNGKIN" if u_min < thr["SKIP"] else "SKIP MUSTAHIL (selisih %.3f)" % (u_min - thr["SKIP"])))

print()
print("Sumbangan tiap komponen pada kondisi minimum:")
for k, w in WEIGHTS.items():
    sign = "-" if k == "cost" else "+"
    print("  %s %.2f * %.2f = %s%.4f" % (sign, w, BEST_CASE[k], sign, w * BEST_CASE[k]))

print()
print("Agar U_min < 0.20, bobot feedback harus turun ke:")
for fb_w in (0.25, 0.20, 0.15, 0.10):
    u = (0.30 * 0 + 0.15 * 0.51 + 0.20 * 0.04 + fb_w * 0.50 - 0.10 * 0.13)
    print("  w_feedback=%.2f -> U_min=%.3f %s" % (fb_w, u, "OK" if u < 0.20 else "-"))
