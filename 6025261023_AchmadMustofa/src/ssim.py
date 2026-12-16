"""
HITUNG PSNR + SSIM untuk metode acuan (baseline) dan 3T-ACE.

Script ini memakai fungsi dari proposed_3tier_versi_anda.py TANPA mengubah file itu.
Seed, payload, dan dataset sama persis dengan eksperimen utama, jadi PSNR-nya harus sama
dengan hasil.txt; yang baru hanya kolom SSIM.

Cara pakai:
  1. Taruh file ini di folder yang sama dengan proposed_3tier_versi_anda.py dan dataset.
  2. Jalankan:  python hitung_ssim.py
  3. Hasil dicetak ke layar dan disimpan ke hasil_ssim.csv
"""
import csv
import inspect
import re
import time
import numpy as np
from skimage.metrics import structural_similarity

import uji as P

# ---------------------------------------------------------------- ATUR DI SINI
PAYLOADS_KB = [1, 50, 100, 140, 150, 170, 190, 200]   # boleh diganti P.ALL_PAYLOADS_KB untuk semua payload
# -----------------------------------------------------------------------------


def _with_stego(func):
    """Salin fungsi asli, lalu tambahkan citra stego ke dictionary hasilnya."""
    src = inspect.getsource(func)
    src = re.sub(r"return \{", "return {'stego': stego_img, ", src)
    ns = dict(vars(P))
    exec(src, ns)
    return ns[func.__name__]


baseline_run = _with_stego(P.run_multi_parameter_proposed)
tace_run = _with_stego(P.run_enhanced_3tier)


def ssim(cover, stego):
    return float(structural_similarity(cover, stego, data_range=255))


def secret_for(name, kb):
    if P.GUNAKAN_SEED_PAPER:
        seeds = P.PAPER_MATCHED_SEEDS[name]
        seed = seeds[kb] if kb in seeds else seeds[100] + kb
    else:
        seed = 2025 + kb
    return np.random.default_rng(seed).integers(0, 2, size=kb * 1000, dtype=np.uint8)


if __name__ == "__main__":
    t0 = time.time()
    data = P.load_all_dataset()
    order = [n for n in ["Baboon", "Peppers", "Boat", "Hand", "Leg", "Head", "Abdominal", "Chest"] if n in data]
    if not order:
        raise SystemExit("Dataset tidak ditemukan.")

    rows = []
    for name in order:
        cover = data[name]
        for kb in PAYLOADS_KB:
            s = secret_for(name, kb)
            b = baseline_run(cover, s)
            t = tace_run(cover, s)
            rows.append(dict(image=name, kb=kb,
                             psnr_base=b["psnr"], ssim_base=ssim(cover, b["stego"]), full_base=b["full_embedded"],
                             psnr_3t=t["psnr"], ssim_3t=ssim(cover, t["stego"]), rr_3t=t["rr"]))

    print(f"Seed: {'per sel (paper)' if P.GUNAKAN_SEED_PAPER else 'tetap (2025 + kb)'}\n")
    print(f"{'Citra':<11}{'kb':>5} | {'PSNR acuan':>10} {'SSIM acuan':>11} | {'PSNR 3T':>9} {'SSIM 3T':>9}")
    print("-" * 64)
    for r in rows:
        mark = "*" if not r["full_base"] else " "
        print(f"{r['image']:<11}{r['kb']:>5} | {r['psnr_base']:>9.3f}{mark} {r['ssim_base']:>11.5f} | "
              f"{r['psnr_3t']:>9.3f} {r['ssim_3t']:>9.5f}")
    print("\n* = kapasitas metode acuan habis, pesan terpotong")

    s3 = [r["ssim_3t"] for r in rows]
    print(f"\nSSIM 3T-ACE terendah : {min(s3):.5f}")
    print(f"SSIM 3T-ACE rata-rata: {np.mean(s3):.5f}")

    with open("hasil_ssim.csv", "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader(); w.writerows(rows)
    print(f"\nTersimpan ke hasil_ssim.csv. Selesai dalam {time.time() - t0:.1f} detik.")