"""Phase 3: Run seed 1 and seed 2 (100 runs), combine with seed 0 -> 150 runs, and evaluate against frozen lambda*.

Saves all 150 runs to results/proposed/lambda_experiments.csv.
Computes out-of-sample evaluation metrics on seed 1 and 2.
"""

from pathlib import Path
import csv
import json
import sys
import time

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import numpy as np
from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.io_utils import imread_double
from maf_ppvo.main import DEFAULT_CODE_DIR, DEFAULT_IMAGES
from scripts.run_proposed_h1 import (
    compute_message_hash,
    get_deterministic_message,
    load_golden_messages,
)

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
    golden_dir = Path("tests/golden")
    golden_msgs = load_golden_messages(golden_dir)
    out_dir = Path("results/proposed")
    out_csv = out_dir / "lambda_experiments.csv"
    seed0_csv = out_dir / "lambda_seed0.csv"

    # Read existing seed 0 rows
    all_rows = []
    with open(seed0_csv, "r", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            all_rows.append(r)

    print(f"Loaded {len(all_rows)} rows from seed 0. Now running seed 1 and seed 2 (100 runs)...")
    t_start = time.perf_counter()
    run_count = 0
    total_eval_runs = len(LAMBDA_COMBINATIONS) * len(DEFAULT_IMAGES) * 2

    for seed in (1, 2):
        for l_comb in LAMBDA_COMBINATIONS:
            l_str = format_lambda(l_comb)
            cfg = AblationConfig(lambdas=l_comb)
            for img_name in DEFAULT_IMAGES:
                run_count += 1
                img_path = DEFAULT_CODE_DIR / img_name
                I = imread_double(img_path)
                msg = get_deterministic_message(golden_msgs, img_name, 10000, seed, DEFAULT_IMAGES)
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
                    "seed": seed,
                    "PSNR": f"{psnr_val:.4f}",
                    "SSIM": f"{ssim_val:.6f}",
                    "n_star": n_star,
                    "t_star": t_star,
                    "kapasitas": cap,
                    "msg_hash": m_hash,
                    "waktu": f"{elapsed:.3f}",
                }
                all_rows.append(row)
                print(f"[{run_count}/{total_eval_runs}] seed={seed} lambda={l_str} {img_name} PSNR={psnr_val:.4f} (t={elapsed:.2f}s)")

    with open(out_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(all_rows)

    total_time = time.perf_counter() - t_start
    print(f"\nAll 150 runs complete in {total_time:.2f}s! Saved to {out_csv}.")


if __name__ == "__main__":
    main()
