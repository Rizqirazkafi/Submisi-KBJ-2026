"""Analysis script for Prompt C (proposed-lambda).

Reads:
- results/proposed/lambda_experiments.csv (150 runs)
- results/proposed/lambda_star_selection.json (frozen lambda*)

Produces markdown analysis matching all items in Section 4.
"""

from pathlib import Path
import csv
import json
import numpy as np
import scipy.stats

BASELINE_LAMBDA = "(0.40;0.40;0.20)"

# Table 1 from Paper Mao et al. (p. 9) for 5 available images
# Format: lambda_str: {image: PSNR}
PAPER_TABLE_1 = {
    "(1.00;0.00;0.00)": {"Airplane.bmp": 64.18, "Baboon.bmp": 56.41, "Barbara.bmp": 61.51, "Boat.bmp": 59.34, "Peppers.bmp": 60.18},
    "(0.00;1.00;0.00)": {"Airplane.bmp": 63.93, "Baboon.bmp": 56.65, "Barbara.bmp": 60.86, "Boat.bmp": 59.06, "Peppers.bmp": 59.66},
    "(0.00;0.00;1.00)": {"Airplane.bmp": 63.99, "Baboon.bmp": 56.82, "Barbara.bmp": 61.22, "Boat.bmp": 59.36, "Peppers.bmp": 60.00},
    "(0.34;0.33;0.33)": {"Airplane.bmp": 64.02, "Baboon.bmp": 56.82, "Barbara.bmp": 61.28, "Boat.bmp": 59.43, "Peppers.bmp": 60.09},
    "(0.50;0.30;0.20)": {"Airplane.bmp": 64.02, "Baboon.bmp": 56.78, "Barbara.bmp": 61.32, "Boat.bmp": 59.34, "Peppers.bmp": 60.10},
    "(0.30;0.50;0.20)": {"Airplane.bmp": 63.97, "Baboon.bmp": 56.80, "Barbara.bmp": 61.12, "Boat.bmp": 59.27, "Peppers.bmp": 59.85},
    "(0.30;0.20;0.50)": {"Airplane.bmp": 64.11, "Baboon.bmp": 56.73, "Barbara.bmp": 61.45, "Boat.bmp": 59.51, "Peppers.bmp": 60.17},
    "(0.20;0.40;0.40)": {"Airplane.bmp": 64.02, "Baboon.bmp": 56.87, "Barbara.bmp": 61.26, "Boat.bmp": 59.39, "Peppers.bmp": 60.06},
    "(0.40;0.20;0.40)": {"Airplane.bmp": 64.08, "Baboon.bmp": 56.79, "Barbara.bmp": 61.39, "Boat.bmp": 59.48, "Peppers.bmp": 60.18},
    "(0.40;0.40;0.20)": {"Airplane.bmp": 64.12, "Baboon.bmp": 56.62, "Barbara.bmp": 61.56, "Boat.bmp": 59.56, "Peppers.bmp": 60.33},
}

LAMBDA_ORDER = [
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

IMAGES = ["Airplane.bmp", "Baboon.bmp", "Barbara.bmp", "Boat.bmp", "Peppers.bmp"]


def main():
    exp_csv = Path("results/proposed/lambda_experiments.csv")
    sel_json = Path("results/proposed/lambda_star_selection.json")
    if not exp_csv.exists() or not sel_json.exists():
        print("Required files not yet present.")
        return

    with open(sel_json, "r", encoding="utf-8") as f:
        selection = json.load(f)

    data = {}
    with open(exp_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            l = r["lambda"]
            img = r["citra"]
            seed = int(r["seed"])
            psnr = float(r["PSNR"])
            ssim = float(r["SSIM"])
            data[(l, img, seed)] = {"psnr": psnr, "ssim": ssim, "n_star": int(r["n_star"]), "t_star": int(r["t_star"])}

    # Table 4.1: PSNR on Seed 0
    print("### Tabel 4.1: PSNR (dB) pada Seed 0 (Tahap Seleksi)")
    header = "| Kombinasi Lambda | " + " | ".join(IMAGES) + " | Rata-rata |"
    print(header)
    print("|:---|" + ":---:|"*len(IMAGES) + ":---:|")
    for l in LAMBDA_ORDER:
        vals = [data[(l, img, 0)]["psnr"] for img in IMAGES]
        row_str = f"| {l} | " + " | ".join(f"{v:.4f}" for v in vals) + f" | {np.mean(vals):.4f} |"
        print(row_str)

    # Table 4.2: Average PSNR on Seeds 1-2
    print("\n### Tabel 4.2: Rata-rata PSNR (dB) pada Seed 1 dan 2 (Out-of-Sample)")
    print(header)
    print("|:---|" + ":---:|"*len(IMAGES) + ":---:|")
    for l in LAMBDA_ORDER:
        vals = [0.5 * (data[(l, img, 1)]["psnr"] + data[(l, img, 2)]["psnr"]) for img in IMAGES]
        row_str = f"| {l} | " + " | ".join(f"{v:.4f}" for v in vals) + f" | {np.mean(vals):.4f} |"
        print(row_str)

    # Table 4.3: Out-of-Sample Evaluation Table
    print("\n### Tabel 4.3: Evaluasi Out-of-Sample Lambda* pada Seed 1 dan 2")
    print("| Citra | Lambda* (Seed 0) | PSNR Base S1 | PSNR Star S1 | Gain S1 (dB) | PSNR Base S2 | PSNR Star S2 | Gain S2 (dB) | Rata-rata Gain (dB) |")
    print("|:---|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|")
    all_gains = []
    gains_by_img = {}
    for img in IMAGES:
        l_star = selection[img]["lambda_star"]
        psnr_b_s1 = data[(BASELINE_LAMBDA, img, 1)]["psnr"]
        psnr_s_s1 = data[(l_star, img, 1)]["psnr"]
        gain_s1 = psnr_s_s1 - psnr_b_s1

        psnr_b_s2 = data[(BASELINE_LAMBDA, img, 2)]["psnr"]
        psnr_s_s2 = data[(l_star, img, 2)]["psnr"]
        gain_s2 = psnr_s_s2 - psnr_b_s2

        mean_gain = 0.5 * (gain_s1 + gain_s2)
        all_gains.extend([gain_s1, gain_s2])
        gains_by_img[img] = mean_gain
        print(f"| {img} | {l_star} | {psnr_b_s1:.4f} | {psnr_s_s1:.4f} | {gain_s1:+.4f} | {psnr_b_s2:.4f} | {psnr_s_s2:.4f} | {gain_s2:+.4f} | {mean_gain:+.4f} |")

    mean_all_10 = np.mean(all_gains)
    n_base = sum(1 for img in IMAGES if selection[img]["lambda_star"] == BASELINE_LAMBDA)
    print(f"\nRata-rata Gain 10 Pasangan (Seed 1-2): {mean_all_10:+.4f} dB")
    print(f"Jumlah citra dengan lambda* == baseline: {n_base}/5")

    # Net gain after side info
    # Overhead side info: 4 bits -> extrapolated penalty -0.004 dB
    net_gain = mean_all_10 - 0.004
    print(f"Net Gain setelah penalti side info (ekstrapolasi -0.004 dB): {net_gain:+.4f} dB [EKSTRAPOLASI]")

    # Stability: Argmax on Seed 1 and Seed 2 vs Seed 0
    print("\n### Tabel 4.4: Stabilitas Argmax per Seed")
    print("| Citra | Lambda* (Seed 0) | Argmax Seed 1 | Match S1? | Argmax Seed 2 | Match S2? |")
    print("|:---|:---:|:---:|:---:|:---:|:---:|")
    for img in IMAGES:
        l_star = selection[img]["lambda_star"]
        # Find argmax on seed 1
        s1_cands = [(l, data[(l, img, 1)]["psnr"]) for l in LAMBDA_ORDER]
        s1_max = max(c[1] for c in s1_cands)
        s1_best = [c[0] for c in s1_cands if abs(c[1] - s1_max) < 1e-4][0]

        # Find argmax on seed 2
        s2_cands = [(l, data[(l, img, 2)]["psnr"]) for l in LAMBDA_ORDER]
        s2_max = max(c[1] for c in s2_cands)
        s2_best = [c[0] for c in s2_cands if abs(c[1] - s2_max) < 1e-4][0]

        print(f"| {img} | {l_star} | {s1_best} | {l_star == s1_best} | {s2_best} | {l_star == s2_best} |")

    # Oracle Upper Bound (Argmax on mean of seeds 1-2)
    oracle_gains = []
    print("\n### Batas Atas Oracle (Argmax pada Rata-rata Seed 1-2) [OPTIMISTIS, BUKAN HASIL]")
    for img in IMAGES:
        base_mean = 0.5 * (data[(BASELINE_LAMBDA, img, 1)]["psnr"] + data[(BASELINE_LAMBDA, img, 2)]["psnr"])
        means = [(l, 0.5 * (data[(l, img, 1)]["psnr"] + data[(l, img, 2)]["psnr"])) for l in LAMBDA_ORDER]
        max_m = max(c[1] for c in means)
        best_l = [c[0] for c in means if abs(c[1] - max_m) < 1e-4][0]
        o_gain = max_m - base_mean
        oracle_gains.append(o_gain)
        print(f"- {img}: Oracle best={best_l}, mean PSNR={max_m:.4f} vs base={base_mean:.4f}, oracle gain={o_gain:+.4f} dB")
    print(f"Rata-rata Oracle Gain (5 citra): {np.mean(oracle_gains):+.4f} dB [OPTIMISTIS]")

    # Comparison with Paper Table 1 (Relative Deltas vs Baseline)
    print("\n### Perbandingan dengan Tabel 1 Paper (Selisih Relatif vs Baseline (0.4, 0.4, 0.2))")
    print("| Citra | Spearman rho | p-value | Keterangan Pengamatan |")
    print("|:---|:---:|:---:|:---|")
    for img in IMAGES:
        paper_base = PAPER_TABLE_1[BASELINE_LAMBDA][img]
        paper_deltas = [PAPER_TABLE_1[l][img] - paper_base for l in LAMBDA_ORDER]

        # Our deltas on seed 0:
        our_base_s0 = data[(BASELINE_LAMBDA, img, 0)]["psnr"]
        our_deltas_s0 = [data[(l, img, 0)]["psnr"] - our_base_s0 for l in LAMBDA_ORDER]

        rho, pval = scipy.stats.spearmanr(paper_deltas, our_deltas_s0)
        print(f"| {img} | {rho:+.4f} | {pval:.4f} | Korelasi peringkat relatif vs Tabel 1 paper |")


if __name__ == "__main__":
    main()
