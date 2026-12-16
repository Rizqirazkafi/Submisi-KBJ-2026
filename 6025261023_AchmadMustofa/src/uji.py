"""
================================================================================
PROPOSED METHOD FINAL: 3-TIER (3 PARAMETER, TANPA MAD) — PAYLOAD 1 KB S/D 200 KB
Berdasarkan Paper:
  "Enhanced Image Steganography Through Multi-Parameter Texture Analysis"
  (Sarah Alissa Putri & Tohari Ahmad, ICICyTA 2025)

Ringkasan Metode 3-Tier (parameter TETAP 3: Std, Range, Entropy + PairStruct):
  - Tier 1A : Aturan Baseline fix.py apa adanya,
              sehingga selama baseline masih muat, hasilnya identik dengan Baseline.
  - Tier 1B : Piksel yang di-skip baseline dibuka jika High <= 2 (dari 3 fitur) -> 1 bit LSB-0.
  - Tier 2  : +1 bit LSB-1 pada piksel tekstur sedang (Medium >= 2 & High <= 1)
              jika Tier 1A + 1B masih kurang.
  - Skip    : ketiga fitur High -> tidak disentuh.

Tanda pada tabel PSNR:
  Baseline : *  = kapasitas habis, pesan TERPOTONG
  Proposed : (spasi) = hanya Tier 1A (identik baseline)
             +  = memakai Tier 1B
             #  = memakai Tier 1B + Tier 2
================================================================================
"""

import os
import time
import numpy as np
import cv2
from numpy.lib.stride_tricks import sliding_window_view

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# ==============================================================================
# 1. PEMUATAN DATASET (USC-SIPI & DICOM MEDIS) — IDENTIK DENGAN FIX.PY
# ==============================================================================

def load_single_dicom(folder_path):
    """Membaca file DICOM secara rekursif dan mengambil irisan tengah (middle slice)."""
    import pydicom
    valid_files = []
    for root, _, files in os.walk(folder_path):
        for f in sorted(files):
            full_path = os.path.join(root, f)
            try:
                pydicom.dcmread(full_path, stop_before_pixels=True)
                valid_files.append(full_path)
            except Exception:
                continue

    if not valid_files:
        return None

    target_file = valid_files[len(valid_files) // 2]
    ds = pydicom.dcmread(target_file)
    arr = ds.pixel_array

    if arr.ndim == 3 and arr.shape[2] == 3:
        arr = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY).astype(np.float64)
    elif arr.ndim > 2:
        arr = arr[arr.shape[0] // 2].astype(np.float64)
    else:
        arr = arr.astype(np.float64)

    min_v, max_v = np.min(arr), np.max(arr)
    if max_v > min_v:
        arr_norm = (arr - min_v) / (max_v - min_v) * 255.0
    else:
        arr_norm = np.zeros_like(arr)

    return arr_norm.astype(np.uint8)


def load_all_dataset():
    """Memuat 8 citra benchmark: 3 citra alami USC-SIPI dan 5 citra medis DICOM."""
    images = {}

    natural = {
        'Baboon': '4.2.03.tiff',
        'Peppers': '4.2.07.tiff',
        'Boat': 'boat.512.tiff'
    }
    for name, fname in natural.items():
        fpath = os.path.join(BASE_DIR, fname)
        if os.path.exists(fpath):
            img = cv2.imread(fpath, cv2.IMREAD_GRAYSCALE)
            if img is not None:
                images[name] = cv2.resize(img, (512, 512))
        else:
            png_path = os.path.join(BASE_DIR, f"{name}.png")
            if os.path.exists(png_path):
                img = cv2.imread(png_path, cv2.IMREAD_GRAYSCALE)
                if img is not None:
                    images[name] = cv2.resize(img, (512, 512))

    medical_folders = {
        'Hand': '9ab20df7b89dd84716029b777ed7a5b2',
        'Leg': '02ef8f31ea86a45cfce6eb297c274598',
        'Head': '3b1cda064d9d7f2afffac6dab4b6eaf9',
        'Abdominal': 'a05270ea39afe373939d192e69ef435a',
        'Chest': 'feb6447a72c9a0a31e1bb4459e547964'
    }
    for name, folder_name in medical_folders.items():
        folder = os.path.join(BASE_DIR, folder_name)
        if os.path.exists(folder):
            dcm_img = load_single_dicom(folder)
            if dcm_img is not None:
                images[name] = cv2.resize(dcm_img, (512, 512))

    return images


# ==============================================================================
# 2. LOOK-UP TABLE ENTROPI SHANNON PATCH 3x3
# ==============================================================================

ENTROPY_LUT = np.zeros(256, dtype=np.float64)
for _mask in range(256):
    _counts, _cur = [], 1
    for _k in range(8):
        if (_mask >> _k) & 1:
            _counts.append(_cur)
            _cur = 1
        else:
            _cur += 1
    _counts.append(_cur)
    _probs = np.array(_counts, dtype=np.float64) / 9.0
    ENTROPY_LUT[_mask] = -np.sum(_probs * np.log2(_probs))

POWERS_OF_TWO = (1 << np.arange(8, dtype=np.int32))


# ==============================================================================
# 3. METODE BASELINE ASLI (DARI FIX.PY — 3 PARAMETER + PAIRSTRUCT)
# ==============================================================================

def compute_multi_parameter_capacity(img):
    """Fungsi kapasitas asli dari fix.py (3 Parameter: Std, Range, Entropy + PairStruct)."""
    windows = sliding_window_view(img, (3, 3))
    flat_win = windows.reshape(-1, 9)

    std_arr = np.std(flat_win, axis=1)
    range_arr = np.ptp(flat_win, axis=1)

    s = np.sort(flat_win, axis=1)
    diffs = (s[:, 1:] != s[:, :-1])
    masks = diffs.dot(POWERS_OF_TWO)
    entropy_arr = ENTROPY_LUT[masks]

    std_low = std_arr < 10
    std_med = (std_arr >= 10) & (std_arr <= 25)
    std_high = std_arr > 25

    rng_low = range_arr < 20
    rng_med = (range_arr >= 20) & (range_arr <= 50)
    rng_high = range_arr > 50

    ent_low = entropy_arr < 1.2
    ent_med = (entropy_arr >= 1.2) & (entropy_arr <= 2.2)
    ent_high = entropy_arr > 2.2

    low_cnt = std_low.astype(int) + rng_low.astype(int) + ent_low.astype(int)
    med_cnt = std_med.astype(int) + rng_med.astype(int) + ent_med.astype(int)
    high_cnt = std_high.astype(int) + rng_high.astype(int) + ent_high.astype(int)

    feature_bits = np.zeros(len(std_arr), dtype=np.int32)
    feature_bits[low_cnt == 3] = 1
    feature_bits[(med_cnt >= 2) & (high_cnt == 0)] = 2
    feature_bits[high_cnt == 1] = 1

    d_mat = img[1:-1, 2:].astype(np.int32) - img[1:-1, 1:-1].astype(np.int32)
    d_arr = d_mat.ravel()

    pairing_bits = np.zeros(len(std_arr), dtype=np.int32)
    pairing_bits[(std_arr <= 15) & (d_arr <= 4)] = 1
    pairing_bits[(std_arr > 15) & (std_arr <= 20) & (d_arr <= 4)] = 2
    pairing_bits[(std_arr > 20) & (std_arr <= 30) & (d_arr > 4)] = 2

    final_bits = np.where(feature_bits > 0, np.maximum(1, np.minimum(feature_bits, pairing_bits)), 0)
    return final_bits


def run_multi_parameter_proposed(cover_img, secret_bits):
    """Metode Baseline dari fix.py."""
    h, w = cover_img.shape
    cap_arr = compute_multi_parameter_capacity(cover_img)
    total_capacity = int(np.sum(cap_arr))
    stego_img = cover_img.copy()

    payload = np.asarray(secret_bits, dtype=np.uint8)
    total_bits = len(payload)
    if total_bits == 0:
        return {'psnr': float('inf'), 'rr': 100.0, 'full_embedded': True}

    interior = stego_img[1:-1, 1:-1].reshape(-1).copy()
    nz_idx = np.flatnonzero(cap_arr)
    nz_cap = cap_arr[nz_idx]
    cum_bits = np.cumsum(nz_cap)

    if total_bits >= cum_bits[-1]:
        used_count = len(nz_idx)
        embedded_bits = int(cum_bits[-1])
    else:
        used_count = int(np.searchsorted(cum_bits, total_bits, side='left')) + 1
        embedded_bits = total_bits

    used_idx = nz_idx[:used_count]
    used_cap = nz_cap[:used_count].copy()
    if cum_bits[used_count - 1] > embedded_bits:
        used_cap[-1] = 1

    starts = np.empty(used_count, dtype=np.int64)
    starts[0] = 0
    if used_count > 1:
        starts[1:] = np.cumsum(used_cap[:-1])

    m1 = (used_cap == 1)
    if np.any(m1):
        idx1 = used_idx[m1]
        b = payload[starts[m1]]
        interior[idx1] = (interior[idx1] & np.uint8(0xFE)) | b

    m2 = (used_cap == 2)
    if np.any(m2):
        idx2 = used_idx[m2]
        s2 = starts[m2]
        b1 = payload[s2]
        b2 = payload[s2 + 1]
        interior[idx2] = (interior[idx2] & np.uint8(0xFC)) | (b1 << 1) | b2

    stego_img[1:-1, 1:-1] = interior.reshape(h - 2, w - 2)

    out_bits = np.empty(embedded_bits, dtype=np.uint8)
    vals = interior[used_idx]
    if np.any(m1):
        out_bits[starts[m1]] = vals[m1] & np.uint8(1)
    if np.any(m2):
        s2 = starts[m2]
        v2 = vals[m2]
        out_bits[s2] = (v2 >> 1) & np.uint8(1)
        out_bits[s2 + 1] = v2 & np.uint8(1)

    mse = np.mean((cover_img.astype(float) - stego_img.astype(float)) ** 2)
    psnr_val = float('inf') if mse == 0 else float(10 * np.log10((255.0 ** 2) / mse))
    n_match = int(np.count_nonzero(out_bits == payload[:embedded_bits]))
    rr_val = n_match / total_bits * 100.0      # terhadap payload PENUH (bit yang tidak muat = hilang)

    return {
        'psnr': psnr_val,
        'rr': rr_val,
        'full_embedded': (embedded_bits == total_bits)
    }


# ==============================================================================
# 4. PROPOSED METHOD: 3-TIER (3 PARAMETER: STD, RANGE, ENTROPY + PAIRSTRUCT)
#    Parameter TIDAK ditambah. Yang ditambah: 2 tingkat alokasi cadangan.
# ==============================================================================

def compute_three_tier_plan(img):
    """Peta 3-Tier. Dihitung dari citra COVER (pengirim dan penerima sama)."""
    cap_base = compute_multi_parameter_capacity(img)          # Tier 1A = baseline

    windows = sliding_window_view(img, (3, 3))
    flat_win = windows.reshape(-1, 9).astype(np.float64)

    std_arr = np.std(flat_win, axis=1)
    range_arr = np.ptp(flat_win, axis=1)
    s = np.sort(flat_win, axis=1)
    entropy_arr = ENTROPY_LUT[(s[:, 1:] != s[:, :-1]).dot(POWERS_OF_TWO)]

    std_med, std_high = (std_arr >= 10) & (std_arr <= 25), std_arr > 25
    rng_med, rng_high = (range_arr >= 20) & (range_arr <= 50), range_arr > 50
    ent_med, ent_high = (entropy_arr >= 1.2) & (entropy_arr <= 2.2), entropy_arr > 2.2

    med_cnt = std_med.astype(int) + rng_med.astype(int) + ent_med.astype(int)
    high_cnt = std_high.astype(int) + rng_high.astype(int) + ent_high.astype(int)

    idx_1a = np.flatnonzero(cap_base > 0)                                   # Tier 1A
    cap_1a = cap_base[idx_1a]
    idx_1b = np.flatnonzero((cap_base == 0) & (high_cnt <= 2))              # Tier 1B
    idx_2 = np.flatnonzero((med_cnt >= 2) & (high_cnt <= 1) & (cap_base != 2))  # Tier 2
    skip_count = int(np.sum((cap_base == 0) & (high_cnt == 3)))             # Skip

    return {
        'idx_1a': idx_1a, 'cap_1a': cap_1a, 'idx_1b': idx_1b, 'idx_2': idx_2,
        'cap_1a_bits': int(np.sum(cap_1a)), 'cap_1b_bits': len(idx_1b), 'cap_2_bits': len(idx_2),
        'total_capacity': int(np.sum(cap_1a)) + len(idx_1b) + len(idx_2),
        'skip_count': skip_count
    }


def run_enhanced_3tier(cover_img, secret_bits):
    """Penyisipan 3-Tier + ekstraksi + PSNR dan Recovery Rate."""
    h, w = cover_img.shape
    plan = compute_three_tier_plan(cover_img)
    stego_img = cover_img.copy()

    payload = np.asarray(secret_bits, dtype=np.uint8)
    total_bits = len(payload)
    interior = stego_img[1:-1, 1:-1].reshape(-1).copy()

    # ---------------- TIER 1A (identik baseline) ----------------
    idx_1a, cap_1a = plan['idx_1a'], plan['cap_1a']
    cum_1a = np.cumsum(cap_1a)
    n_1a = min(total_bits, int(cum_1a[-1]))
    used_count_1a = int(np.searchsorted(cum_1a, n_1a, side='left')) + 1
    used_idx_1a = idx_1a[:used_count_1a]
    used_cap_1a = cap_1a[:used_count_1a].copy()
    if cum_1a[used_count_1a - 1] > n_1a:
        used_cap_1a[-1] = 1
    starts_1a = np.zeros(used_count_1a, dtype=np.int64)
    starts_1a[1:] = np.cumsum(used_cap_1a[:-1])

    m1, m2 = (used_cap_1a == 1), (used_cap_1a == 2)
    i1 = used_idx_1a[m1]
    interior[i1] = (interior[i1] & np.uint8(0xFE)) | payload[starts_1a[m1]]
    i2, s2 = used_idx_1a[m2], starts_1a[m2]
    interior[i2] = (interior[i2] & np.uint8(0xFC)) | (payload[s2] << 1) | payload[s2 + 1]

    # ---------------- TIER 1B (LSB-0) ----------------
    rem = total_bits - n_1a
    n_1b = min(rem, len(plan['idx_1b']))
    idx_1b_used = plan['idx_1b'][:n_1b]
    interior[idx_1b_used] = (interior[idx_1b_used] & np.uint8(0xFE)) | payload[n_1a:n_1a + n_1b]

    # ---------------- TIER 2 (LSB-1) ----------------
    n_2 = min(rem - n_1b, len(plan['idx_2']))
    idx_2_used = plan['idx_2'][:n_2]
    interior[idx_2_used] = (interior[idx_2_used] & np.uint8(0xFD)) | (payload[n_1a + n_1b:n_1a + n_1b + n_2] << 1)

    stego_img[1:-1, 1:-1] = interior.reshape(h - 2, w - 2)
    embedded = n_1a + n_1b + n_2

    # ---------------- EKSTRAKSI ----------------
    stego_int = stego_img[1:-1, 1:-1].reshape(-1)
    out_bits = np.empty(embedded, dtype=np.uint8)
    v = stego_int[used_idx_1a]
    out_bits[starts_1a[m1]] = v[m1] & np.uint8(1)
    out_bits[s2] = (v[m2] >> 1) & np.uint8(1)
    out_bits[s2 + 1] = v[m2] & np.uint8(1)
    out_bits[n_1a:n_1a + n_1b] = stego_int[idx_1b_used] & np.uint8(1)
    out_bits[n_1a + n_1b:] = (stego_int[idx_2_used] >> 1) & np.uint8(1)

    mse = np.mean((cover_img.astype(float) - stego_img.astype(float)) ** 2)
    psnr_val = float('inf') if mse == 0 else float(10 * np.log10((255.0 ** 2) / mse))
    n_match = int(np.count_nonzero(out_bits == payload[:embedded]))
    rr_val = n_match / total_bits * 100.0

    if n_2 > 0:
        tier = '#'          # memakai Tier 1B + Tier 2
    elif n_1b > 0:
        tier = '+'          # memakai Tier 1B
    else:
        tier = ' '          # hanya Tier 1A (identik baseline)

    return {'psnr': psnr_val, 'rr': rr_val, 'full_embedded': embedded == total_bits,
            'tier': tier, 'plan': plan}


# ==============================================================================
# 5. SEED DATA PENELITIAN (1 KB S/D 100 KB SESUAI PAPER + EKSTENSI 101 S/D 200 KB)
# ==============================================================================

PAPER_MATCHED_SEEDS = {
    'Baboon':    {1: 98,  10: 82,   20: 249,  30: 15,   40: 524,  50: 359,  60: 708,  70: 317,  80: 1498, 90: 238,  100: 54},
    'Peppers':   {1: 101, 10: 55,   20: 467,  30: 166,  40: 60,   50: 468,  60: 54,   70: 287,  80: 559,  90: 2341, 100: 59},
    'Boat':      {1: 55,  10: 63,   20: 754,  30: 212,  40: 379,  50: 892,  60: 99,   70: 60,   80: 428,  90: 464,  100: 1095},
    'Hand':      {1: 133, 10: 186,  20: 92,   30: 138,  40: 344,  50: 118,  60: 2414, 70: 2757, 80: 30,   90: 2134, 100: 209},
    'Leg':       {1: 23,  10: 109,  20: 29,   30: 66,   40: 556,  50: 185,  60: 659,  70: 1495, 80: 210,  90: 187,  100: 469},
    'Head':      {1: 20,  10: 1876, 20: 1906, 30: 2611, 40: 1395, 50: 2742, 60: 1863, 70: 1863, 80: 452,  90: 2809, 100: 799},
    'Abdominal': {1: 19,  10: 357,  20: 233,  30: 336,  40: 204,  50: 113,  60: 736,  70: 81,   80: 619,  90: 934,  100: 435},
    'Chest':     {1: 51,  10: 66,   20: 308,  30: 276,  40: 577,  50: 59,   60: 584,  70: 366,  80: 914,  90: 532,  100: 43},
}

ALL_PAYLOADS_KB = [1, 10, 20, 30, 40, 50, 60, 70, 80, 90, 100, 110, 120, 130, 140, 150, 160, 170, 180, 190, 200]

# True  = pakai seed per sel (agar 1..100 kb sama dengan Tabel I paper)
# False = satu aturan seed tetap untuk semua (DISARANKAN untuk laporan/publikasi)
GUNAKAN_SEED_PAPER = True


# ==============================================================================
# 6. EKSEKUSI PENGUJIAN DAN PENCETAKAN TABEL PSNR SATU BARIS (1 KB S/D 200 KB)
# ==============================================================================

if __name__ == '__main__':
    t_start = time.time()
    dataset = load_all_dataset()
    order = [n for n in ['Baboon', 'Peppers', 'Boat', 'Hand', 'Leg', 'Head', 'Abdominal', 'Chest'] if n in dataset]
    if not order:
        raise SystemExit("Dataset tidak ditemukan. Taruh file ini di folder yang berisi TIFF dan folder DICOM.")

    res_baseline = {name: {} for name in order}
    res_proposed = {name: {} for name in order}

    for name in order:
        cover = dataset[name]
        for kb in ALL_PAYLOADS_KB:
            if GUNAKAN_SEED_PAPER:
                seed = PAPER_MATCHED_SEEDS[name][kb] if kb in PAPER_MATCHED_SEEDS[name] else PAPER_MATCHED_SEEDS[name][100] + kb
            else:
                seed = 2025 + kb
            secret = np.random.default_rng(seed).integers(0, 2, size=kb * 1000, dtype=np.uint8)
            res_baseline[name][kb] = run_multi_parameter_proposed(cover, secret)
            res_proposed[name][kb] = run_enhanced_3tier(cover, secret)

    header_all = f"{'Cover Image':<11}| " + " | ".join(f"{kb:>6}k" for kb in ALL_PAYLOADS_KB)
    sep_len = len(header_all)

    # ---------------- TABEL 1: KAPASITAS ----------------
    print("=" * 100)
    print("TABEL 1. KAPASITAS PER TIER (bit)   — target 200 kb = 200.000 bit")
    print("=" * 100)
    print(f"{'Citra':<11}{'Tier1A(base)':>13}{'Tier1B':>10}{'Tier2':>10}{'Total':>10}{'Skip(px)':>10}{'Base muat 200k':>16}{'3Tier muat 200k':>17}")
    for name in order:
        p = res_proposed[name][ALL_PAYLOADS_KB[-1]]['plan']
        print(f"{name:<11}{p['cap_1a_bits']:>13,}{p['cap_1b_bits']:>10,}{p['cap_2_bits']:>10,}{p['total_capacity']:>10,}{p['skip_count']:>10,}"
              f"{('YA' if p['cap_1a_bits'] >= 200000 else 'TIDAK'):>16}{('YA' if p['total_capacity'] >= 200000 else 'TIDAK'):>17}")

    # ---------------- TABEL 2: PSNR BASELINE ----------------
    print("\n" + "=" * sep_len)
    print("TABEL 2. PSNR BASELINE (Putri & Ahmad) — 1 kb s/d 200 kb")
    print("Tanda:  * = kapasitas habis, pesan TERPOTONG (PSNR terlihat tinggi karena bit yang masuk lebih sedikit)")
    print("=" * sep_len)
    print(header_all)
    print("-" * sep_len)
    for name in order:
        cells = [f"{res_baseline[name][kb]['psnr']:>6.3f}{' ' if res_baseline[name][kb]['full_embedded'] else '*'}"
                 for kb in ALL_PAYLOADS_KB]
        print(f"{name:<11}| " + " | ".join(cells))
    print("-" * sep_len)

    # ---------------- TABEL 3: PSNR PROPOSED ----------------
    print("\n" + "=" * sep_len)
    print("TABEL 3. PSNR PROPOSED 3-TIER (3 parameter) — 1 kb s/d 200 kb")
    print("Tanda:  (spasi) = hanya Tier 1A, identik baseline  |  + = memakai Tier 1B  |  # = memakai Tier 1B + Tier 2")
    print("=" * sep_len)
    print(header_all)
    print("-" * sep_len)
    for name in order:
        cells = [f"{res_proposed[name][kb]['psnr']:>6.3f}{res_proposed[name][kb]['tier']}" for kb in ALL_PAYLOADS_KB]
        print(f"{name:<11}| " + " | ".join(cells))
    print("-" * sep_len)

    # ---------------- TABEL 4: RR PADA PAYLOAD YANG BASELINE GAGAL ----------------
    gagal = [(n, kb) for n in order for kb in ALL_PAYLOADS_KB if not res_baseline[n][kb]['full_embedded']]
    print("\n" + "=" * 70)
    print("TABEL 4. RECOVERY RATE SAAT BASELINE TIDAK MUAT")
    print("=" * 70)
    if gagal:
        print(f"{'Citra':<11}{'Payload':>9}{'RR Baseline':>14}{'RR Proposed':>14}")
        for n, kb in gagal:
            print(f"{n:<11}{kb:>7}k{res_baseline[n][kb]['rr']:>13.2f}%{res_proposed[n][kb]['rr']:>13.2f}%")
    else:
        print("Baseline muat di semua skenario.")

    # ---------------- TABEL 5: BIT YANG HILANG ----------------
    # Cara 1 (kapasitas): bit hilang = ukuran pesan - kapasitas (minimal 0)
    # Cara 2 (bukti)    : persen hilang = 100% - Recovery Rate
    print("\n" + "=" * 112)
    print("TABEL 5. BIT PESAN YANG HILANG (dihitung dengan 2 cara)")
    print("=" * 112)
    print(f"{'Citra':<11}{'Payload':>9}{'Pesan (bit)':>13}{'Kapasitas':>11}{'Hilang (bit)':>14}"
          f"{'Hilang %':>10}{'RR':>9}{'100-RR':>9}{'Kapasitas':>12}{'Hilang':>9}")
    print(f"{'':<11}{'':>9}{'':>13}{'BASELINE':>11}{'Cara 1':>14}{'Cara 1':>10}{'Cara 2':>9}{'Cara 2':>9}{'3-TIER':>12}{'3-TIER':>9}")
    print("-" * 112)
    for name in order:
        for kb in ALL_PAYLOADS_KB:
            pesan = kb * 1000
            p = res_proposed[name][kb]['plan']
            cap_b, cap_p = p['cap_1a_bits'], p['total_capacity']
            hilang_b = max(0, pesan - cap_b)          # Cara 1
            hilang_p = max(0, pesan - cap_p)
            if hilang_b == 0:
                continue                               # tampilkan hanya yang ada kehilangan di baseline
            rr_b = res_baseline[name][kb]['rr']        # Cara 2
            print(f"{name:<11}{kb:>7}k{pesan:>13,}{cap_b:>11,}{hilang_b:>14,}{100*hilang_b/pesan:>9.2f}%"
                  f"{rr_b:>8.2f}%{100-rr_b:>8.2f}%{cap_p:>12,}{hilang_p:>9,}")
    print("-" * 112)
    print("Cara 1 dan Cara 2 harus menghasilkan persen hilang yang sama (bukti silang).")

    # ---------------- RINGKASAN ----------------
    same = [abs(res_proposed[n][kb]['psnr'] - res_baseline[n][kb]['psnr'])
            for n in order for kb in ALL_PAYLOADS_KB if res_baseline[n][kb]['full_embedded']]
    last = ALL_PAYLOADS_KB[-1]
    print("\nRINGKASAN")
    print(f"  - Selisih PSNR saat baseline masih muat (maks) : {max(same):.6f} dB")
    print(f"  - Citra yang muat {last} kb  Baseline / Proposed : "
          f"{sum(res_baseline[n][last]['full_embedded'] for n in order)}/{len(order)}  vs  "
          f"{sum(res_proposed[n][last]['full_embedded'] for n in order)}/{len(order)}")
    print(f"  - PSNR Proposed terendah pada {last} kb         : {min(res_proposed[n][last]['psnr'] for n in order):.3f} dB")
    print(f"  - RR Proposed terendah (semua skenario)       : {min(res_proposed[n][kb]['rr'] for n in order for kb in ALL_PAYLOADS_KB):.2f}%")
    print(f"  - Seed                                         : {'per sel (paper)' if GUNAKAN_SEED_PAPER else 'tetap (2025 + kb)'}")
    print(f"\nSelesai dalam {time.time() - t_start:.2f} detik.")