#!/usr/bin/env python3
"""Parallel runner for Protocol Lambda on the 24 Kodak images (720 runs total).

Stage 1 (Seed 0, 240 runs): runs 10 lambda combinations x 24 Kodak images -> kodak_lambda_seed0.csv
Freeze lambda*(citra) strictly from Seed 0 -> lambda_star_kodak.json & lambda_star_kodak.md
Stage 2 (Seeds 1 & 2, 480 runs): runs 10 lambdas x 24 images x 2 seeds -> kodak_lambda_eval.csv
Combined 720 runs -> kodak_lambda_all.csv
"""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import csv
import json
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Tuple
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))
if str(ROOT_DIR / "src") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "src"))

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.io_utils import imread_double
from scripts.run_h1_dataset import generate_kodak_message, warmup_numba
from scripts.run_proposed_h1 import compute_message_hash

BASELINE_LAMBDA = "(0.40;0.40;0.20)"

LAMBDA_COMBINATIONS: List[Tuple[float, float, float]] = [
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


def format_lambda(l_tuple: Tuple[float, float, float]) -> str:
    return f"({l_tuple[0]:.2f};{l_tuple[1]:.2f};{l_tuple[2]:.2f})"


def _run_lambda_task(task: Tuple[int, int, int, str, str, Tuple[float, float, float], List[np.ndarray]]) -> Tuple[int, int, int, Dict[str, Any]]:
    """Worker entrypoint for a single (seed, lambda, image) run at payload=10000."""
    seed, l_idx, img_idx, img_path_str, img_name, l_comb, msg = task
    l_str = format_lambda(l_comb)
    cfg = AblationConfig(lambdas=l_comb)
    I = imread_double(Path(img_path_str))
    m_hash = compute_message_hash(msg)

    t0 = time.perf_counter()
    perf, _, side = embed_data(I, 10000, msg=msg, use_numba=True, config=cfg)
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
    return seed, l_idx, img_idx, row


def write_csv(path: Path, rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)


def freeze_lambda_star(seed0_csv: Path, out_json: Path, out_md: Path) -> Dict[str, Any]:
    """Select lambda*(citra) strictly from Seed 0 matching scripts/select_lambda_star_confirm.py."""
    data_by_img: Dict[str, List[Dict[str, Any]]] = {}
    with open(seed0_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            img = r["citra"]
            data_by_img.setdefault(img, []).append({
                "lambda": r["lambda"],
                "PSNR": float(r["PSNR"]),
                "SSIM": float(r["SSIM"]),
                "n_star": int(r["n_star"]),
                "t_star": int(r["t_star"]),
                "kapasitas": int(r["kapasitas"]),
            })

    selection: Dict[str, Any] = {}
    summary_lines = [
        "# Pembekuan Lambda* per Citra Kodak (Seed 0 Saja)",
        "",
        "| Citra | Lambda Baseline | PSNR Baseline | Lambda* Terpilih | PSNR Lambda* | Delta PSNR (dB) | Status |",
        "|:---|:---:|:---:|:---:|:---:|:---:|:---|",
    ]

    for img, rows in data_by_img.items():
        base_row = next(r for r in rows if r["lambda"] == BASELINE_LAMBDA)
        base_psnr = base_row["PSNR"]
        max_psnr = max(r["PSNR"] for r in rows)
        best_candidates = [r for r in rows if abs(r["PSNR"] - max_psnr) < 1e-6]
        diff_from_base = max_psnr - base_psnr

        if diff_from_base < 0.0001:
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

    out_json.write_text(json.dumps(selection, indent=2), encoding="utf-8")
    out_md.write_text("\n".join(summary_lines) + "\n", encoding="utf-8")
    return selection


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel Kodak Protocol Lambda Runner (720 runs).")
    parser.add_argument("--workers", type=int, default=8, help="ProcessPoolExecutor max_workers.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing CSVs and JSON.")
    args = parser.parse_args()

    kodak_dir = ROOT_DIR / "data" / "kodak"
    images_list = sorted(p.name for p in kodak_dir.glob("kodim*.png"))
    if len(images_list) != 24:
        raise RuntimeError(f"Expected 24 Kodak PNG images in {kodak_dir}, found {len(images_list)}")

    out_dir = ROOT_DIR / "results" / "kodak" / "lambda"
    out_dir.mkdir(parents=True, exist_ok=True)
    seed0_csv = out_dir / "kodak_lambda_seed0.csv"
    eval_csv = out_dir / "kodak_lambda_eval.csv"
    all_csv = out_dir / "kodak_lambda_all.csv"
    star_json = out_dir / "lambda_star_kodak.json"
    star_md = out_dir / "lambda_star_kodak.md"

    need_seed0 = args.force or not seed0_csv.exists()
    need_eval = args.force or not eval_csv.exists() or not all_csv.exists()

    if need_seed0 or need_eval:
        warmup_numba(kodak_dir / images_list[0])

    t_all = time.perf_counter()

    if need_seed0:
        print(f"=== Stage 1: Kodak Lambda Seed 0 (240 runs, workers={args.workers}) ===", flush=True)
        tasks = []
        for l_idx, l_comb in enumerate(LAMBDA_COMBINATIONS):
            for img_idx, img_name in enumerate(images_list):
                msg = generate_kodak_message(img_name, 10000, 0)
                tasks.append((0, l_idx, img_idx, str(kodak_dir / img_name), img_name, l_comb, msg))

        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            completed = [fut.result() for fut in as_completed([executor.submit(_run_lambda_task, t) for t in tasks])]

        completed.sort(key=lambda item: (item[0], item[1], item[2]))
        seed0_rows = [item[3] for item in completed]
        write_csv(seed0_csv, seed0_rows)
        print(f"Saved {seed0_csv} ({len(seed0_rows)} rows) in {time.perf_counter() - t_all:.2f}s", flush=True)
    else:
        with open(seed0_csv, "r", encoding="utf-8") as f:
            seed0_rows = list(csv.DictReader(f))
        print(f"Loaded existing {seed0_csv} ({len(seed0_rows)} rows).", flush=True)

    if args.force or need_seed0 or not star_json.exists() or not star_md.exists():
        selection = freeze_lambda_star(seed0_csv, star_json, star_md)
        print(f"Frozen lambda* from Seed 0 for {len(selection)} images -> {star_json}", flush=True)
    else:
        print(f"Existing frozen selection found: {star_json}", flush=True)

    if need_eval:
        t_stage2 = time.perf_counter()
        print(f"=== Stage 2: Kodak Lambda Seeds 1 & 2 (480 runs, workers={args.workers}) ===", flush=True)
        tasks = []
        for seed in (1, 2):
            for l_idx, l_comb in enumerate(LAMBDA_COMBINATIONS):
                for img_idx, img_name in enumerate(images_list):
                    msg = generate_kodak_message(img_name, 10000, seed)
                    tasks.append((seed, l_idx, img_idx, str(kodak_dir / img_name), img_name, l_comb, msg))

        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            completed = [fut.result() for fut in as_completed([executor.submit(_run_lambda_task, t) for t in tasks])]

        completed.sort(key=lambda item: (item[0], item[1], item[2]))
        eval_rows = [item[3] for item in completed]
        write_csv(eval_csv, eval_rows)
        all_rows = list(seed0_rows) + list(eval_rows)
        write_csv(all_csv, all_rows)
        print(
            f"Saved {eval_csv} ({len(eval_rows)} rows) and {all_csv} ({len(all_rows)} rows) "
            f"in {time.perf_counter() - t_stage2:.2f}s",
            flush=True,
        )
    else:
        print(f"Existing eval/all CSVs found: {all_csv}", flush=True)

    print(f"=== Kodak Lambda Protocol Complete in {time.perf_counter() - t_all:.2f}s ===", flush=True)


if __name__ == "__main__":
    main()
