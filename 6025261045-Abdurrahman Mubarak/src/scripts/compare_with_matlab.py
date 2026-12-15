#!/usr/bin/env python3
"""Compare Python implementation directly against MATLAB golden stego and PVOperformance.mat.

Verifies pixel-for-pixel identity (262,144 pixels) between Python output and MATLAB output.
"""

from pathlib import Path
import sys
import numpy as np
import scipy.io

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR))

from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double, imcpsnr, ssim_matlab
from run_experiments import load_matlab_test_multi_msgs

def main():
    golden_dir = ROOT_DIR / "tests" / "golden"
    code_dir = ROOT_DIR / "data" / "standard5"
    
    stego_mat_path = golden_dir / "golden_full_stego.mat"
    pvo_perf_path = code_dir / "PVOperformance.mat"
    rng_msgs_path = golden_dir / "golden_rng_msgs.mat"
    
    print("=" * 85)
    print("VERIFIKASI BIT-IDENTIK: PYTHON vs MATLAB ASLI (R2025b)")
    print("=" * 85)
    print("Memeriksa kesamaan citra stego piksel-per-piksel (512 x 512 = 262.144 piksel)...")
    print("-" * 85)
    
    if not stego_mat_path.exists():
        print(f"Error: {stego_mat_path} tidak ditemukan!")
        return

    golden_stego = scipy.io.loadmat(stego_mat_path)
    rng_msgs = scipy.io.loadmat(rng_msgs_path)
    test_msgs = load_matlab_test_multi_msgs(golden_dir)
    
    test_cases = [
        ("Barbara.bmp", 10000, "stego_barb_10k", [m.reshape(-1) for m in rng_msgs["msgs_single_10k"][0]]),
        ("Airplane.bmp", 10000, "stego_air_10k", test_msgs[(0, 0)]),
        ("Airplane.bmp", 20000, "stego_air_20k", test_msgs[(0, 1)]),
        ("Boat.bmp", 20000, "stego_boat_20k", test_msgs[(3, 1)]),
    ]
    
    print(f"{'Citra':12s} | {'Payload':7s} | {'PSNR Python':12s} | {'Kapasitas':10s} | {'Cocok Piksel':22s} | {'Status'}")
    print("-" * 85)
    
    all_pass = True
    for img_name, payload, mat_key, msg_arg in test_cases:
        img_path = code_dir / img_name
        I = imread_double(img_path)
        perf, stego_py, side = embed_data(I, payload, msg=msg_arg, use_numba=True)
        rec, _ = extract_data(stego_py, side, use_numba=True)
        
        stego_mat = golden_stego[mat_key]
        
        # Pixel-by-pixel match
        total_pixels = I.size
        matching_pixels = int(np.sum(stego_py == stego_mat))
        is_exact = np.array_equal(stego_py, stego_mat)
        is_rec = np.array_equal(rec, I)
        
        if is_exact and is_rec:
            status = "BIT-IDENTIK [PASS]"
        else:
            status = "TIDAK COCOK [FAIL]"
            all_pass = False
            
        psnr_val = float(perf[2, 0])
        cap_val = int(perf[0, 0])
        match_str = f"{matching_pixels:,} / {total_pixels:,}"
        print(f"{img_name:12s} | {payload:5d} b | {psnr_val:8.4f} dB  | {cap_val:6d} b   | {match_str:22s} | {status}")
        
    print("-" * 85)
    
    # Check PVOperformance.mat directly
    if pvo_perf_path.exists():
        pvo_mat = scipy.io.loadmat(pvo_perf_path)["results"][0, 0].reshape(-1)
        # Barbara 10k: [bpp, maxbpp, cap, ssim, psnr, n*]
        mat_cap = int(pvo_mat[2])
        mat_ssim = float(pvo_mat[3])
        mat_psnr = float(pvo_mat[4])
        mat_n = int(pvo_mat[5])
        
        I_barb = imread_double(code_dir / "Barbara.bmp")
        msg_barb = [m.reshape(-1) for m in rng_msgs["msgs_single_10k"][0]]
        perf_b, _, _ = embed_data(I_barb, 10000, msg=msg_barb, use_numba=True)
        
        py_cap = int(perf_b[0, 0])
        py_ssim = float(perf_b[1, 0])
        py_psnr = float(perf_b[2, 0])
        py_n = int(perf_b[3, 0])
        
        print("\nPerbandingan Langsung Terhadap File Rekaman MATLAB Asli (PVOperformance.mat):")
        print(f"  - Kapasitas : MATLAB = {mat_cap} bit | Python = {py_cap} bit (Selisih: {py_cap - mat_cap})")
        print(f"  - PSNR      : MATLAB = {mat_psnr:.6f} dB | Python = {py_psnr:.6f} dB (Selisih: {abs(py_psnr - mat_psnr):.2e} dB)")
        print(f"  - SSIM      : MATLAB = {mat_ssim:.6f}    | Python = {py_ssim:.6f}    (Selisih: {abs(py_ssim - mat_ssim):.2e})")
        print(f"  - n*        : MATLAB = {mat_n}          | Python = {py_n}          (Cocok: {mat_n == py_n})")
    
    print("=" * 85)
    if all_pass:
        print("KESIMPULAN: Implementasi Python terverifikasi 100% BIT-IDENTIK dengan MATLAB!")
    else:
        print("KESIMPULAN: Ditemukan perbedaan antara Python dan MATLAB.")
    print("=" * 85)

if __name__ == "__main__":
    main()
