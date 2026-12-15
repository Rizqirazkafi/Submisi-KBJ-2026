"""Stage 1: Run 10 lambda combinations on 3 confirm images for seed 0 (30 runs).

Logs results to results/confirm/confirm_lambda_seed0.csv.
"""

from pathlib import Path
import csv
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.io_utils import imread_double
from scripts.run_proposed_h1 import (
    compute_message_hash,
    get_deterministic_message,
    load_golden_messages,
)

GOLDEN_DIR = Path("tests/golden")
CONFIRM_DIR = Path("data/confirm")
CONFIRM_IMAGES = ["5.2.08.bmp", "5.2.09.bmp", "5.2.10.bmp"]

LAMBDA_COMBINATIONS = [
    (1.0, 0.0, 0.0),
    (0.0, 1.0, 0.0),
    (0.0, 0.0, 1.0),
    (0.34, 0.33, 0.33),
    (0.5, 0.3, 0.2),
    (0.3, 0.5, 0.2),
    (0.3, 0.2, 0.5),
    (0.2, 0.4, 0.4),
    (0.4, 0.2, 0.4),
    (0.4, 0.4, 0.2),  # baseline
]

CSV_FIELDNAMES = [
    "lambda",
    "citra",
    "seed",
    "PSNR",
    "SSIM",
    "n_star",
    "t_star",
    "kapasitas",
    "msg_hash",
    "waktu",
]


def format_lambda(l_tuple):
    return f"({l_tuple[0]:.2f};{l_tuple[1]:.2f};{l_tuple[2]:.2f})"


def main():
    golden_msgs = load_golden_messages(GOLDEN_DIR)
    out_dir = Path("results/confirm")
    out_dir.mkdir(parents=True, exist_ok=True)
    out_csv = out_dir / "confirm_lambda_seed0.csv"

    print(f"=== RUNNING CONFIRM SEED 0 RUNS (30 runs) -> {out_csv} ===")

    results = []
    t_start_all = time.perf_counter()

    run_count = 0
    total_runs = len(LAMBDA_COMBINATIONS) * len(CONFIRM_IMAGES)

    for l_idx, l_comb in enumerate(LAMBDA_COMBINATIONS):
        l_str = format_lambda(l_comb)
        cfg = AblationConfig(lambdas=l_comb)
        for img_name in CONFIRM_IMAGES:
            run_count += 1
            img_path = CONFIRM_DIR / img_name
            I = imread_double(img_path)
            msg = get_deterministic_message(golden_msgs, img_name, 10000, 0, CONFIRM_IMAGES)
            m_hash = compute_message_hash(msg)

            t0 = time.perf_counter()
            perf, stego, side = embed_data(I, 10000, msg=msg, config=cfg)
            elapsed = time.perf_counter() - t0

            cap = int(perf[0, 0])
            ssim_val = float(perf[1, 0])
            psnr_val = float(perf[2, 0])
            n_star = side.layer[0].BN if side.layer else 0
            t_star = side.layer[0].BTP if side.layer else 0

            row = {
                "lambda": l_str,
                "citra": img_name,
                "seed": 0,
                "PSNR": f"{psnr_val:.4f}",
                "SSIM": f"{ssim_val:.6f}",
                "n_star": n_star,
                "t_star": t_star,
                "kapasitas": cap,
                "msg_hash": m_hash,
                "waktu": f"{elapsed:.3f}",
            }
            results.append(row)
            print(
                f"[{run_count:02d}/{total_runs:02d}] lambda={l_str} img={img_name} "
                f"PSNR={psnr_val:.4f} cap={cap} n*={n_star} t*={t_star} ({elapsed:.2f}s)"
            )

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(results)

    total_time = time.perf_counter() - t_start_all
    print(f"\nCompleted {total_runs} runs in {total_time:.2f}s. Saved to {out_csv}")


if __name__ == "__main__":
    main()
