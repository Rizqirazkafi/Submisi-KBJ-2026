#!/usr/bin/env python3
"""Sensitivity analysis: Run V0 on payloads 10032 and 20032 bits (+32 bits in-band side info proxy).

Compares resulting PSNR against baseline V0 at 10000/20000 bits and +20 bits (10020/20020)
across 5 images x 5 seeds. Saves results to results/side_info_sensitivity_32bit.csv.
"""

import csv
from pathlib import Path
import sys
import time
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR))

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.io_utils import imread_double

IMAGES = ["Airplane.bmp", "Baboon.bmp", "Barbara.bmp", "Boat.bmp", "Peppers.bmp"]
TEST_PAYLOADS = [10032, 20032]
SEEDS = [0, 1, 2, 3, 4]

def generate_msg(payload: int, seed: int, img_idx: int):
    combined_seed = int((seed * 1000003) ^ (img_idx * 1009) ^ int(payload)) & 0xFFFFFFFF
    rng = np.random.default_rng(combined_seed)
    pylod = int(np.ceil(payload / 4.0))
    return [
        rng.integers(0, 2, size=pylod + 2, dtype=np.int64).astype(np.float64)
        for _ in range(4)
    ]

def main():
    cfg_v0 = AblationConfig(layer_search="layer1")
    out_csv = ROOT_DIR / "results" / "side_info_sensitivity_32bit.csv"
    
    records = []
    print("=" * 80)
    print("RUNNING V0 ON PAYLOADS 10032 & 20032 (50 RUNS)")
    print("=" * 80)
    
    for payload in TEST_PAYLOADS:
        for img_idx, img_name in enumerate(IMAGES):
            img_path = ROOT_DIR / "data" / "standard5" / img_name
            I = imread_double(img_path)
            for seed in SEEDS:
                msg = generate_msg(payload, seed, img_idx)
                t0 = time.perf_counter()
                try:
                    perf, stego, side = embed_data(I, payload, msg=msg, config=cfg_v0, use_numba=True)
                    elapsed = time.perf_counter() - t0
                    cap = int(perf[0, 0])
                    ssim_val = float(perf[1, 0])
                    psnr_val = float(perf[2, 0])
                    success = (cap >= payload - 4)
                except Exception as ex:
                    elapsed = time.perf_counter() - t0
                    cap = 0
                    ssim_val = 0.0
                    psnr_val = 0.0
                    success = False
                
                records.append({
                    "image": img_name,
                    "payload": payload,
                    "seed": seed,
                    "capacity": cap,
                    "PSNR": psnr_val,
                    "SSIM": ssim_val,
                    "success": success,
                    "time": round(elapsed, 3),
                })
                print(f"{img_name:12s} | P={payload} | S={seed} | PSNR={psnr_val:.4f} dB | Cap={cap} | Success={success} | Time={elapsed:.2f}s", flush=True)

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "payload", "seed", "capacity", "PSNR", "SSIM", "success", "time"])
        writer.writeheader()
        writer.writerows(records)
    print(f"\nSaved {len(records)} records to {out_csv}")

    # Load baseline V0 (from results/proposed/V0_seed*.csv)
    v0_base = {}
    for s in SEEDS:
        fpath = ROOT_DIR / "results" / "proposed" / f"V0_seed{s}.csv"
        if fpath.exists():
            with open(fpath, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    k = (r["image"], int(r["payload_target"]), int(r["seed"]))
                    v0_base[k] = float(r["PSNR"])

    # Load +20 bit results (from results/side_info_sensitivity.csv)
    v0_20b = {}
    csv_20b = ROOT_DIR / "results" / "side_info_sensitivity.csv"
    if csv_20b.exists():
        with open(csv_20b, encoding="utf-8") as f:
            for r in csv.DictReader(f):
                k = (r["image"], int(r["payload"]), int(r["seed"]))
                v0_20b[k] = float(r["PSNR"])

    # Load +32 bit results
    v0_32b = {}
    for r in records:
        k = (r["image"], int(r["payload"]), int(r["seed"]))
        v0_32b[k] = float(r["PSNR"])

    print("\n" + "=" * 95)
    print("TABEL PERBANDINGAN DELTA PSNR PER SEL (10 SEL) UNTUK +20 BIT DAN +32 BIT")
    print("=" * 95)
    print(f"{'Image':12s} | {'Base (dB)':10s} | {'Delta +20b (mean +/- SD)':26s} | {'Delta +32b (mean +/- SD)':26s} | {'Rasio 32/20':10s}")
    print("-" * 95)

    all_d20 = []
    all_d32 = []
    
    for base_p, p20, p32 in [(10000, 10020, 10032), (20000, 20020, 20032)]:
        print(f"\n--- Base Payload {base_p} bit ---")
        for img in IMAGES:
            b_vals = [v0_base[(img, base_p, s)] for s in SEEDS]
            d20_vals = [v0_20b[(img, p20, s)] - v0_base[(img, base_p, s)] for s in SEEDS if (img, p20, s) in v0_20b]
            d32_vals = [v0_32b[(img, p32, s)] - v0_base[(img, base_p, s)] for s in SEEDS]
            
            all_d20.extend(d20_vals)
            all_d32.extend(d32_vals)
            
            m_b = np.mean(b_vals)
            m_20 = np.mean(d20_vals)
            s_20 = np.std(d20_vals, ddof=1)
            m_32 = np.mean(d32_vals)
            s_32 = np.std(d32_vals, ddof=1)
            
            ratio = (m_32 / m_20) if abs(m_20) > 1e-6 else float("nan")
            print(f"{img:12s} | {m_b:10.4f} | {m_20:+.5f} +/- {s_20:.5f} dB | {m_32:+.5f} +/- {s_32:.5f} dB | {ratio:8.2f}x")

    print("\n" + "=" * 95)
    print("ANALISIS AGREGAT & LINIERITAS PENALTI SIDE INFO")
    print("=" * 95)
    
    # 10k summary
    d20_10k = all_d20[:25]
    d32_10k = all_d32[:25]
    # 20k summary
    d20_20k = all_d20[25:]
    d32_20k = all_d32[25:]
    
    print(f"Payload 10k:")
    print(f"  Delta +20 bit : {np.mean(d20_10k):+.5f} +/- {np.std(d20_10k, ddof=1):.5f} dB (SD), SE = {np.std(d20_10k, ddof=1)/np.sqrt(25):.5f} dB")
    print(f"  Delta +32 bit : {np.mean(d32_10k):+.5f} +/- {np.std(d32_10k, ddof=1):.5f} dB (SD), SE = {np.std(d32_10k, ddof=1)/np.sqrt(25):.5f} dB")
    ratio_10k = np.mean(d32_10k) / np.mean(d20_10k)
    print(f"  Rasio kenaikan penalti (32 bit / 20 bit) : {ratio_10k:.2f}x (teori linier: {32/20:.2f}x)")

    print(f"\nPayload 20k:")
    print(f"  Delta +20 bit : {np.mean(d20_20k):+.5f} +/- {np.std(d20_20k, ddof=1):.5f} dB (SD), SE = {np.std(d20_20k, ddof=1)/np.sqrt(25):.5f} dB")
    print(f"  Delta +32 bit : {np.mean(d32_20k):+.5f} +/- {np.std(d32_20k, ddof=1):.5f} dB (SD), SE = {np.std(d32_20k, ddof=1)/np.sqrt(25):.5f} dB")
    ratio_20k = np.mean(d32_20k) / np.mean(d20_20k)
    print(f"  Rasio kenaikan penalti (32 bit / 20 bit) : {ratio_20k:.2f}x (teori linier: {32/20:.2f}x)")

    print(f"\nKeseluruhan (n=50):")
    print(f"  Delta +20 bit : {np.mean(all_d20):+.5f} +/- {np.std(all_d20, ddof=1):.5f} dB (SD), SE = {np.std(all_d20, ddof=1)/np.sqrt(50):.5f} dB")
    print(f"  Delta +32 bit : {np.mean(all_d32):+.5f} +/- {np.std(all_d32, ddof=1):.5f} dB (SD), SE = {np.std(all_d32, ddof=1)/np.sqrt(50):.5f} dB")
    ratio_all = np.mean(all_d32) / np.mean(all_d20)
    print(f"  Rasio keseluruhan : {ratio_all:.2f}x (teori linier: {32/20:.2f}x)")

if __name__ == "__main__":
    main()
