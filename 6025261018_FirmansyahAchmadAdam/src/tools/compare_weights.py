"""Bandingkan kelayakan SKIP: bobot kode vs bobot proposal."""

Q, A, C = 0.51, 0.04, 0.13  # quality p50, age baru kirim, cost ~65ms/500ms

VARIAN = {
    "kode (m.30 q.15 a.20 f.25 c.10)": {
        "w": {"m": 0.30, "q": 0.15, "a": 0.20, "f": 0.25, "c": 0.10},
        "skip": 0.20,
    },
    "proposal (m.35 q.15 a.15 f.25 c.10)": {
        "w": {"m": 0.35, "q": 0.15, "a": 0.15, "f": 0.25, "c": 0.10},
        "skip": 0.25,
    },
}

print("%-40s %10s %10s %s" % ("varian", "U_min(f=.6)", "U_min(f=.9)", "SKIP saat f=0.6?"))
print("-" * 82)
for nama, cfg in VARIAN.items():
    w = cfg["w"]
    hasil = []
    for fb in (0.60, 0.90):
        u = w["q"] * Q + w["a"] * A + w["f"] * fb - w["c"] * C
        hasil.append(u)
    verdict = "MUNGKIN" if hasil[0] < cfg["skip"] else "mustahil"
    print("%-40s %10.4f %10.4f %s (ambang %.2f)" % (
        nama, hasil[0], hasil[1], verdict, cfg["skip"]))

print()
print("Catatan: feedback=0.60 adalah lantai saat num_objects==0,")
print("         feedback=0.90 adalah lantai saat request_refresh=true.")
