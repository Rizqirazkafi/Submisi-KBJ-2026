"""
LIHAT PIKSEL (8 GAMBAR): menampilkan 9 angka patch 3x3 dari setiap gambar,
lalu menghitung sigma, R, dan H langkah demi langkah (sama seperti hitung manual).

Gambar dimuat dengan fungsi load_all_dataset() dari kode penelitianmu,
jadi Baboon, Peppers, Boat (USC-SIPI) dan Hand, Leg, Head, Abdominal, Chest (DICOM)
dibaca persis sama seperti saat eksperimen (grayscale 8 bit, 512 x 512).

Cara pakai:
  1. Taruh file ini di folder yang sama dengan proposed_3tier_versi_anda.py dan dataset.
  2. Atur PILIH_GAMBAR, BARIS, KOLOM, DETAIL di bawah.
  3. Jalankan:  python lihat_piksel.py
"""
import numpy as np
from uji import load_all_dataset

# ----------------------------------------------------------------- ATUR DI SINI
PILIH_GAMBAR = "SEMUA"      # "SEMUA" untuk 8 gambar, atau satu nama: "Baboon", "Hand", dst.
BARIS, KOLOM = 200, 300     # posisi piksel tengah (1 sampai 510), sama untuk semua gambar
DETAIL = True               # True = tampilkan langkah hitung lengkap, False = ringkasan saja
# -----------------------------------------------------------------------------


def kelas(v, a, b):
    return "Low" if v < a else ("Medium" if v <= b else "High")


def hitung(nama, img, i, j, detail=True):
    patch = img[i - 1:i + 2, j - 1:j + 2].astype(int)
    x = patch.flatten()
    mu = x.mean()
    kuadrat = (x - mu) ** 2
    sig = float(np.sqrt(kuadrat.sum() / 9))
    R = int(x.max() - x.min())
    nilai, jumlah = np.unique(x, return_counts=True)
    p = jumlah / 9
    H = float(-(p * np.log2(p)).sum())
    ks, kr, kh = kelas(sig, 10, 25), kelas(R, 20, 50), kelas(H, 1.2, 2.2)

    print("\n" + "=" * 62)
    print(f" {nama.upper()}  -  baris {i}, kolom {j}  (piksel tengah = {patch[1, 1]})")
    print("=" * 62)
    for row in patch:
        print("   " + "  ".join(f"{v:4d}" for v in row))
    print("9 angkanya:", ", ".join(str(v) for v in x))

    if detail:
        print("\n--- Standar deviasi (sigma) ---")
        print(f"Jumlah = {x.sum()}   ->   rata-rata (mu) = {x.sum()} / 9 = {mu:.2f}")
        print(f"{'x':>5} {'x - mu':>9} {'(x - mu)^2':>12}")
        for v, k in zip(x, kuadrat):
            print(f"{v:>5} {v - mu:>9.2f} {k:>12.2f}")
        print(f"Jumlah kuadrat = {kuadrat.sum():.2f}")
        print(f"Varians = {kuadrat.sum():.2f} / 9 = {kuadrat.sum() / 9:.2f}")
        print(f"sigma = akar({kuadrat.sum() / 9:.2f}) = {sig:.2f}  -> {ks}")

        print("\n--- Range (R) ---")
        print(f"R = {x.max()} - {x.min()} = {R}  -> {kr}")

        print("\n--- Entropi (H) ---")
        print(f"{'nilai':>6} {'muncul':>7} {'p':>6} {'-p*log2(p)':>11}")
        for v, c in zip(nilai, jumlah):
            print(f"{v:>6} {c:>7} {f'{c}/9':>6} {-(c / 9) * np.log2(c / 9):>11.4f}")
        print(f"H = {H:.3f}  -> {kh}")

    print(f"\nHasil: sigma = {sig:.2f} ({ks}), R = {R} ({kr}), H = {H:.3f} ({kh})")
    return dict(nama=nama, tengah=int(patch[1, 1]), sig=sig, R=R, H=H, k=(ks, kr, kh))


if __name__ == "__main__":
    imgs = load_all_dataset()
    if not imgs:
        raise SystemExit("Tidak ada gambar yang termuat. Cek folder dataset.")

    if PILIH_GAMBAR != "SEMUA":
        if PILIH_GAMBAR not in imgs:
            raise SystemExit(f"{PILIH_GAMBAR} tidak ditemukan. Yang ada: {', '.join(imgs)}")
        imgs = {PILIH_GAMBAR: imgs[PILIH_GAMBAR]}

    if not (1 <= BARIS <= 510 and 1 <= KOLOM <= 510):
        raise SystemExit("BARIS dan KOLOM harus 1 sampai 510 (piksel tepi tidak punya 8 tetangga).")

    hasil = [hitung(n, im, BARIS, KOLOM, DETAIL) for n, im in imgs.items()]

    print("\n" + "=" * 62)
    print(f" RINGKASAN SEMUA GAMBAR (baris {BARIS}, kolom {KOLOM})")
    print("=" * 62)
    print(f"{'Gambar':<11}{'Tengah':>7}{'sigma':>8}{'R':>6}{'H':>7}   Kelas (sigma, R, H)")
    for r in hasil:
        print(f"{r['nama']:<11}{r['tengah']:>7}{r['sig']:>8.2f}{r['R']:>6}{r['H']:>7.3f}   {', '.join(r['k'])}")
    print("\nBatas: sigma 10/25, R 20/50, H 1,2/2,2  (di bawah = Low, di antara = Medium, di atas = High)")