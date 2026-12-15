"""Analyze confirmation experiments across 3 images, 10 lambdas, 3 seeds.

Computes:
1. PSNR table for Seed 0 and Seed 1-2 average (10 lambdas x 3 images).
2. Rules evaluation:
   Rule A: Baseline (0.40;0.40;0.20)
   Rule B: Fixed (0.40;0.20;0.40)
   Rule C: Adaptive lambda*(citra) selected from Seed 0
3. Gains:
   gain_B = PSNR(B) - PSNR(A)
   gain_C = PSNR(C) - PSNR(A)
   per seed (0, 1, 2) and out-of-message average (seed 1-2).
4. Descriptive criteria check:
   Rule labelled 'konsisten dengan temuan lama' if average gain >= 0.05 dB on >= 2 of 3 images.
   Else 'tidak konsisten'.
5. Rank of Baseline A among 10 lambdas per image.
6. Check whether argmax on seed 1 and seed 2 matches lambda*.
"""

from pathlib import Path
import csv
import json
import numpy as np

BASELINE_LAMBDA = "(0.40;0.40;0.20)"
RULE_B_LAMBDA = "(0.40;0.20;0.40)"
CONFIRM_IMAGES = ["5.2.08.bmp", "5.2.09.bmp", "5.2.10.bmp"]
LAMBDAS_10 = [
    "(1.00;0.00;0.00)",
    "(0.00;1.00;0.00)",
    "(0.00;0.00;1.00)",
    "(0.34;0.33;0.33)",
    "(0.50;0.30;0.20)",
    "(0.30;0.50;0.20)",
    "(0.30;0.20;0.50)",
    "(0.20;0.40;0.40)",
    "(0.40;0.20;0.40)",
    "(0.40;0.40;0.20)",
]


def main():
    csv_path = Path("results/confirm/confirm_lambda_all.csv")
    json_path = Path("results/confirm/lambda_star_confirm.json")

    if not csv_path.exists():
        raise FileNotFoundError(f"Missing {csv_path}")
    if not json_path.exists():
        raise FileNotFoundError(f"Missing {json_path}")

    with open(json_path, "r", encoding="utf-8") as f:
        lambda_star_info = json.load(f)

    data = {}
    with open(csv_path, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            img = r["citra"]
            lam = r["lambda"]
            seed = int(r["seed"])
            psnr = float(r["PSNR"])
            ssim = float(r["SSIM"])
            cap = int(r["kapasitas"])
            n_star = int(r["n_star"])
            t_star = int(r["t_star"])
            key = (img, lam, seed)
            data[key] = {
                "psnr": psnr,
                "ssim": ssim,
                "cap": cap,
                "n_star": n_star,
                "t_star": t_star,
            }

    print("=== HASIL EVALUASI KONFIRMATORI LAMBDA (3 CITRA X 10 LAMBDA X 3 SEED) ===\n")

    # 1. Tabel 10 lambda x 3 citra pada seed 0 dan rata-rata seed 1-2
    print("--- 1. TABEL PSNR: SEED 0 VS RATA-RATA SEED 1-2 ---")
    header = f"{'Lambda':<20} | {'5.2.08 (S0)':<11} {'5.2.08 (S1-2)':<13} | {'5.2.09 (S0)':<11} {'5.2.09 (S1-2)':<13} | {'5.2.10 (S0)':<11} {'5.2.10 (S1-2)':<13} | {'Mean S0':<9} {'Mean S1-2':<9}"
    print(header)
    print("-" * len(header))

    table_data = []
    for lam in LAMBDAS_10:
        row = {"lambda": lam}
        s0_vals = []
        s12_vals = []
        for img in CONFIRM_IMAGES:
            p0 = data[(img, lam, 0)]["psnr"]
            p1 = data[(img, lam, 1)]["psnr"]
            p2 = data[(img, lam, 2)]["psnr"]
            p12 = (p1 + p2) / 2.0
            row[f"{img}_s0"] = p0
            row[f"{img}_s12"] = p12
            s0_vals.append(p0)
            s12_vals.append(p12)
        row["mean_s0"] = np.mean(s0_vals)
        row["mean_s12"] = np.mean(s12_vals)
        table_data.append(row)
        print(
            f"{lam:<20} | {row['5.2.08.bmp_s0']:11.4f} {row['5.2.08.bmp_s12']:13.4f} | "
            f"{row['5.2.09.bmp_s0']:11.4f} {row['5.2.09.bmp_s12']:13.4f} | "
            f"{row['5.2.10.bmp_s0']:11.4f} {row['5.2.10.bmp_s12']:13.4f} | "
            f"{row['mean_s0']:9.4f} {row['mean_s12']:9.4f}"
        )

    # 2. Peringkat Baseline A per citra
    print("\n--- 2. PERINGKAT BASELINE A (0.40;0.40;0.20) DI ANTARA 10 KOMBINASI ---")
    for img in CONFIRM_IMAGES:
        for phase, seeds in [("Seed 0", [0]), ("Seed 1-2 (Rata-rata)", [1, 2])]:
            ranks = []
            for lam in LAMBDAS_10:
                p_avg = np.mean([data[(img, lam, s)]["psnr"] for s in seeds])
                ranks.append((lam, p_avg))
            ranks.sort(key=lambda x: x[1], reverse=True)
            rank_base = next(i + 1 for i, (l, _) in enumerate(ranks) if l == BASELINE_LAMBDA)
            base_psnr = next(p for l, p in ranks if l == BASELINE_LAMBDA)
            top_lambda, top_psnr = ranks[0]
            print(
                f"{img} [{phase}]: Peringkat {rank_base}/10 "
                f"(Baseline: {base_psnr:.4f} dB, Peringkat 1: {top_lambda} = {top_psnr:.4f} dB, "
                f"Diff = {top_psnr - base_psnr:+.4f} dB)"
            )

    # 3. Evaluasi Per Citra: lambda*, gain_B, gain_C
    print("\n--- 3. PERFORMA ATURAN A, B, C PER CITRA ---")
    summary_eval = []
    for img in CONFIRM_IMAGES:
        lam_star = lambda_star_info[img]["lambda_star"]
        # Seed 0
        pA_0 = data[(img, BASELINE_LAMBDA, 0)]["psnr"]
        pB_0 = data[(img, RULE_B_LAMBDA, 0)]["psnr"]
        pC_0 = data[(img, lam_star, 0)]["psnr"]
        gB_0 = pB_0 - pA_0
        gC_0 = pC_0 - pA_0

        # Seed 1
        pA_1 = data[(img, BASELINE_LAMBDA, 1)]["psnr"]
        pB_1 = data[(img, RULE_B_LAMBDA, 1)]["psnr"]
        pC_1 = data[(img, lam_star, 1)]["psnr"]
        gB_1 = pB_1 - pA_1
        gC_1 = pC_1 - pA_1

        # Seed 2
        pA_2 = data[(img, BASELINE_LAMBDA, 2)]["psnr"]
        pB_2 = data[(img, RULE_B_LAMBDA, 2)]["psnr"]
        pC_2 = data[(img, lam_star, 2)]["psnr"]
        gB_2 = pB_2 - pA_2
        gC_2 = pC_2 - pA_2

        # Seed 1-2 avg
        pA_12 = (pA_1 + pA_2) / 2.0
        pB_12 = (pB_1 + pB_2) / 2.0
        pC_12 = (pC_1 + pC_2) / 2.0
        gB_12 = pB_12 - pA_12
        gC_12 = pC_12 - pA_12

        # Argmax check on seed 1 and seed 2
        cand_s1 = sorted([(l, data[(img, l, 1)]["psnr"]) for l in LAMBDAS_10], key=lambda x: x[1], reverse=True)
        cand_s2 = sorted([(l, data[(img, l, 2)]["psnr"]) for l in LAMBDAS_10], key=lambda x: x[1], reverse=True)
        top_s1 = cand_s1[0][0]
        top_s2 = cand_s2[0][0]

        summary_eval.append({
            "img": img,
            "lambda_star": lam_star,
            "gB_0": gB_0,
            "gC_0": gC_0,
            "gB_1": gB_1,
            "gC_1": gC_1,
            "gB_2": gB_2,
            "gC_2": gC_2,
            "gB_12": gB_12,
            "gC_12": gC_12,
            "top_s1": top_s1,
            "top_s2": top_s2,
            "match_s1": top_s1 == lam_star,
            "match_s2": top_s2 == lam_star,
        })

        print(f"\nCitra: {img}")
        print(f"  lambda* terpilih (Seed 0) : {lam_star}")
        print(f"  Top lambda Seed 1        : {top_s1} (Cocok: {top_s1 == lam_star})")
        print(f"  Top lambda Seed 2        : {top_s2} (Cocok: {top_s2 == lam_star})")
        print(f"  Gain B (Seed 0)          : {gB_0:+.4f} dB")
        print(f"  Gain B (Seed 1)          : {gB_1:+.4f} dB")
        print(f"  Gain B (Seed 2)          : {gB_2:+.4f} dB")
        print(f"  Gain B (Rata-rata S1-2)  : {gB_12:+.4f} dB")
        print(f"  Gain C (Seed 0, in-sample): {gC_0:+.4f} dB")
        print(f"  Gain C (Seed 1)          : {gC_1:+.4f} dB")
        print(f"  Gain C (Seed 2)          : {gC_2:+.4f} dB")
        print(f"  Gain C (Rata-rata S1-2)  : {gC_12:+.4f} dB")

    # 4. Rata-rata lintas 3 citra dan Kriteria Deskriptif
    print("\n--- 4. KRITERIA DESKRIPTIF PRA-REGISTRASI (Ambang: Gain S1-2 >= +0.05 dB pada >= 2 dari 3 citra) ---")
    b_pass = sum(1 for e in summary_eval if e["gB_12"] >= 0.05)
    c_pass = sum(1 for e in summary_eval if e["gC_12"] >= 0.05)
    mean_gB_12 = np.mean([e["gB_12"] for e in summary_eval])
    mean_gC_12 = np.mean([e["gC_12"] for e in summary_eval])

    label_b = "konsisten dengan temuan lama" if b_pass >= 2 else "tidak konsisten"
    label_c = "konsisten dengan temuan lama" if c_pass >= 2 else "tidak konsisten"

    print(f"Aturan B (Bobot Tetap (0.40;0.20;0.40)):")
    print(f"  Citra lolos ambang (>= +0.05 dB): {b_pass}/3 citra")
    print(f"  Rata-rata Gain lintas 3 citra   : {mean_gB_12:+.4f} dB")
    print(f"  Status Label                    : '{label_b}'")

    print(f"\nAturan C (Adaptif lambda*):")
    print(f"  Citra lolos ambang (>= +0.05 dB): {c_pass}/3 citra")
    print(f"  Rata-rata Gain lintas 3 citra   : {mean_gC_12:+.4f} dB")
    print(f"  Status Label                    : '{label_c}'")


if __name__ == "__main__":
    main()
