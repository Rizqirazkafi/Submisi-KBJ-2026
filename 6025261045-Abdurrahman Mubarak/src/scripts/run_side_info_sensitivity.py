#!/usr/bin/env python3
"""Sensitivity analysis: Run V0 on payloads 10020 and 20020 bits (+20 bits in-band side info proxy).

Compares resulting PSNR against baseline V0 at 10000 and 20000 bits across 5 images x 5 seeds.
Saves results to results/side_info_sensitivity.csv without modifying any existing result files.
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
BASE_PAYLOADS = [10000, 20000]
TEST_PAYLOADS = [10020, 20020]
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
    out_csv = ROOT_DIR / "results" / "side_info_sensitivity.csv"
    
    records = []
    print("=" * 80)
    print("RUNNING V0 ON PAYLOADS 10020 & 20020 (50 RUNS)")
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
                    success = (cap >= payload - 4)  # 4 * (ceil(P/4) - 1)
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

    # Save to CSV
    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["image", "payload", "seed", "capacity", "PSNR", "SSIM", "success", "time"])
        writer.writeheader()
        writer.writerows(records)
    print(f"\nSaved {len(records)} records to {out_csv}")

    # Comparison against baseline V0 (from results/proposed/V0_seed*.csv)
    # Load baseline V0
    v0_base = {}
    for s in SEEDS:
        fpath = ROOT_DIR / "results" / "proposed" / f"V0_seed{s}.csv"
        if fpath.exists():
            with open(fpath, encoding="utf-8") as f:
                for r in csv.DictReader(f):
                    k = (r["image"], int(r["payload_target"]), int(r["seed"]))
                    v0_base[k] = float(r["PSNR"])

    print("\n" + "=" * 80)
    print("PERBANDINGAN PSNR: V0 (Payload + 20 bit) vs V0 (Baseline)")
    print("=" * 80)
    
    deltas_10k = []
    deltas_20k = []
    
    for base_p, test_p, deltas_list in [(10000, 10020, deltas_10k), (20000, 20020, deltas_20k)]:
        print(f"\n--- Payload {test_p} bit vs {base_p} bit ---")
        print(f"{'Image':12s} | {'PSNR Base (mean)':18s} | {'PSNR +20b (mean)':18s} | {'Delta PSNR (mean +/- std)':25s}")
        print("-" * 80)
        for img in IMAGES:
            base_psnrs = [v0_base.get((img, base_p, s), float("nan")) for s in SEEDS]
            test_psnrs = [r["PSNR"] for r in records if r["image"] == img and r["payload"] == test_p]
            
            diffs = [t - b for t, b in zip(test_psnrs, base_psnrs) if not np.isnan(b) and t > 0]
            deltas_list.extend(diffs)
            
            b_m = np.mean(base_psnrs)
            t_m = np.mean(test_psnrs)
            d_m = np.mean(diffs) if diffs else 0.0
            d_s = np.std(diffs, ddof=1) if len(diffs) > 1 else 0.0
            print(f"{img:12s} | {b_m:10.4f} dB        | {t_m:10.4f} dB        | {d_m:+.5f} +/- {d_s:.5f} dB")

    all_d = deltas_10k + deltas_20k
    print("\n" + "=" * 80)
    print("RINGKASAN BIAYA IN-BAND +20 BIT (ESTIMASI SENSITIVITAS)")
    print("=" * 80)
    print(f"Rata-rata penurunan PSNR pada 10.020 vs 10.000 bit: {np.mean(deltas_10k):+.5f} dB (order of magnitude ~{abs(np.mean(deltas_10k)):.5f} dB)")
    print(f"Rata-rata penurunan PSNR pada 20.020 vs 20.000 bit: {np.mean(deltas_20k):+.5f} dB (order of magnitude ~{abs(np.mean(deltas_20k)):.5f} dB)")
    print(f"Rata-rata keseluruhan (n={len(all_d)}): {np.mean(all_d):+.5f} +/- {np.std(all_d, ddof=1):.5f} dB")

if __name__ == "__main__":
    main()
