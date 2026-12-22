"""Phase 2: Selection of lambda*(citra) from seed 0 only.

Rules:
- lambda*(citra) = argmax PSNR on seed 0.
- If (PSNR_max - PSNR_baseline) < 0.0001 dB -> lambda* = baseline (0.4, 0.4, 0.2).
- Output saved to results/proposed/lambda_star_selection.json and .md.
- MUST BE COMMITTED BEFORE RUNNING SEED 1-2 EVALUATION.
"""

from pathlib import Path
import csv
import json

BASELINE_LAMBDA = "(0.40;0.40;0.20)"


def main():
    in_csv = Path("results/proposed/lambda_seed0.csv")
    if not in_csv.exists():
        raise FileNotFoundError(f"Missing {in_csv}")

    data_by_img = {}
    with open(in_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            img = r["citra"]
            if img not in data_by_img:
                data_by_img[img] = []
            data_by_img[img].append({
                "lambda": r["lambda"],
                "PSNR": float(r["PSNR"]),
                "SSIM": float(r["SSIM"]),
                "n_star": int(r["n_star"]),
                "t_star": int(r["t_star"]),
            })

    selection = {}
    summary_lines = [
        "# Pemilihan Lambda* per Citra (Seed 0 Saja)",
        "",
        "| Citra | Lambda Baseline | PSNR Baseline | Lambda* Terpilih | PSNR Lambda* | Delta PSNR (dB) | Status |",
        "|:---|:---:|:---:|:---:|:---:|:---:|:---|",
    ]

    for img, rows in data_by_img.items():
        # Find baseline
        base_row = next(r for r in rows if r["lambda"] == BASELINE_LAMBDA)
        base_psnr = base_row["PSNR"]

        # Sort descending by PSNR, tie-break by prioritizing baseline then original order
        # Specifically: max PSNR
        max_psnr = max(r["PSNR"] for r in rows)
        best_candidates = [r for r in rows if abs(r["PSNR"] - max_psnr) < 1e-6]

        diff_from_base = max_psnr - base_psnr
        if diff_from_base < 0.0001:
            # Baseline is chosen if max gain < 0.0001 dB
            chosen_lambda = BASELINE_LAMBDA
            chosen_psnr = base_psnr
            status = "Baseline (gain < 0.0001 dB)"
        else:
            chosen_lambda = best_candidates[0]["lambda"]
            chosen_psnr = best_candidates[0]["PSNR"]
            status = f"Argmax (gain = +{diff_from_base:.4f} dB)"

        delta_psnr = chosen_psnr - base_psnr
        selection[img] = {
            "baseline_lambda": BASELINE_LAMBDA,
            "baseline_psnr": base_psnr,
            "lambda_star": chosen_lambda,
            "psnr_star": chosen_psnr,
            "delta_psnr_seed0": delta_psnr,
            "status": status,
        }
        summary_lines.append(
            f"| {img} | {BASELINE_LAMBDA} | {base_psnr:.4f} | {chosen_lambda} | {chosen_psnr:.4f} | {delta_psnr:+.4f} | {status} |"
        )

    out_json = Path("results/proposed/lambda_star_selection.json")
    with open(out_json, "w", encoding="utf-8") as f:
        json.dump(selection, f, indent=2)
    print(f"Saved selection JSON to {out_json}")

    out_md = Path("results/proposed/lambda_star_selection.md")
    with open(out_md, "w", encoding="utf-8") as f:
        f.write("\n".join(summary_lines) + "\n")
    print(f"Saved selection MD to {out_md}\n")
    print("\n".join(summary_lines))


if __name__ == "__main__":
    main()
