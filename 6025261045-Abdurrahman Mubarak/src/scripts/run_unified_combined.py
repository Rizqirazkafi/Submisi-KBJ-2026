#!/usr/bin/env python3
"""Full 5-seed unified Gambar-1 runner across all 32 images (USC-SIPI-5, Confirm-3, Kodak-24).

Runs the combined pipeline depicted in Gambar 1 (K1 lambda adaptation + K2 H1 layerwise search):
Stage 1: Calibrate 10 lambda combinations on Seed 0 at payload=20,000 (320 V0 runs) and freeze
         lambda*_20k(image), complementing the existing frozen lambda*_10k(image) selections.
Stage 2: Run 6 combined/factorial configurations across all 32 images x 2 payloads (10k, 20k)
         x 5 seeds (0..4) using the exact same deterministic bitstreams (msg_hash) as H1:
         - B+V0  (Aturan B (0.40;0.20;0.40) + layer1,   6 bits)
         - B+H1a (Aturan B (0.40;0.20;0.40) + all,     24 bits)
         - B+H1b (Aturan B (0.40;0.20;0.40) + narrow,  24 bits)
         - C+V0  (Aturan C lambda*(img,pay) + layer1,  10 bits)
         - C+H1a (Aturan C lambda*(img,pay) + all,     28 bits)
         - C+H1b (Aturan C lambda*(img,pay) + narrow,  28 bits)

Together with Baseline A (V0, H1a, H1b) already stored in results/unified/h1_all_datasets.csv,
this yields the complete 3x3 factorial matrix (Baseline A, Aturan B, Aturan C) x (V0, H1a, H1b)
over 32 images x 2 payloads x 5 seeds = 2,880 runs, evaluated strictly out-of-message on Seeds 1..4
for adaptive rules (and all 5 seeds for calibration-free rules).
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
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double
from scripts.run_h1_dataset import CONFIRM_IMAGES, generate_kodak_message, warmup_numba
from scripts.run_kodak_lambda import BASELINE_LAMBDA, LAMBDA_COMBINATIONS, format_lambda
from scripts.run_proposed_h1 import (
    DEFAULT_IMAGES,
    DEFAULT_PAYLOADS,
    DEFAULT_SEEDS,
    compute_message_hash,
    get_deterministic_message,
    load_golden_messages,
)

OUT_DIR = ROOT_DIR / "results" / "unified_combined"
LAMBDA_20K_SEED0_CSV = OUT_DIR / "lambda_20k_seed0.csv"
LAMBDA_STAR_20K_JSON = OUT_DIR / "lambda_star_20k.json"
COMBINED_ALL_CSV = OUT_DIR / "combined_all_datasets.csv"

RULE_B_LAMBDAS: Tuple[float, float, float] = (0.4, 0.2, 0.4)

CALIB_FIELDNAMES = [
    "dataset",
    "lambda",
    "image",
    "payload_target",
    "seed",
    "PSNR",
    "SSIM",
    "n_star",
    "t_star",
    "capacity",
    "msg_hash",
    "time_embed",
]

COMBINED_FIELDNAMES = [
    "dataset",
    "lambda_rule",
    "h1_mode",
    "method",
    "lambda_used",
    "image",
    "payload_target",
    "bpp_target",
    "seed",
    "msg_hash",
    "capacity",
    "PSNR",
    "SSIM",
    "n_star_per_layer",
    "t_star_per_layer",
    "EPER_L1",
    "side_info_bits",
    "delta_side_bits_vs_V0",
    "time_search",
    "time_embed_total",
    "time_extract",
    "EER",
    "identical",
]


def parse_lambda_tuple(l_str: str) -> Tuple[float, float, float]:
    clean = l_str.strip().lstrip("(").rstrip(")")
    parts = [float(x.strip()) for x in clean.split(";")]
    if len(parts) != 3:
        raise ValueError(f"Invalid lambda string: {l_str!r}")
    return (parts[0], parts[1], parts[2])


def load_dataset_images() -> List[Tuple[str, Path, str]]:
    """Return all 32 images as (dataset, path, name) preserving canonical order."""
    items: List[Tuple[str, Path, str]] = []
    for name in DEFAULT_IMAGES:
        items.append(("usc_sipi_5", ROOT_DIR / "data" / "standard5" / name, name))
    for name in CONFIRM_IMAGES:
        items.append(("usc_sipi_confirm_3", ROOT_DIR / "data" / "confirm" / name, name))
    kodak_dir = ROOT_DIR / "data" / "kodak"
    for p in sorted(kodak_dir.glob("kodim*.png")):
        items.append(("kodak_24", p, p.name))
    if len(items) != 32:
        raise RuntimeError(f"Expected 32 images, got {len(items)}")
    return items


def build_message(
    dataset: str,
    image_name: str,
    payload: int,
    seed: int,
    golden_msgs: Dict[Tuple[int, int], List[np.ndarray]],
) -> List[np.ndarray]:
    if dataset == "usc_sipi_5":
        return get_deterministic_message(golden_msgs, image_name, payload, seed, DEFAULT_IMAGES)
    if dataset == "usc_sipi_confirm_3":
        return get_deterministic_message(golden_msgs, image_name, payload, seed, CONFIRM_IMAGES)
    if dataset == "kodak_24":
        return generate_kodak_message(image_name, payload, seed)
    raise ValueError(f"Unknown dataset: {dataset!r}")


def verify_msg_hashes_against_unified(
    images: List[Tuple[str, Path, str]],
    golden_msgs: Dict[Tuple[int, int], List[np.ndarray]],
) -> None:
    """Ensure bitstreams match results/unified/h1_all_datasets.csv 100% before executing."""
    ref_csv = ROOT_DIR / "results" / "unified" / "h1_all_datasets.csv"
    ref_hashes: Dict[Tuple[str, str, int, int], str] = {}
    with open(ref_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["method"] == "V0":
                ref_hashes[(r["dataset"], r["image"], int(r["payload_target"]), int(r["seed"]))] = r["msg_hash"]

    checked = 0
    for dataset, _, img_name in images:
        for payload in DEFAULT_PAYLOADS:
            for seed in DEFAULT_SEEDS:
                msg = build_message(dataset, img_name, payload, seed, golden_msgs)
                mh = compute_message_hash(msg)
                expected = ref_hashes[(dataset, img_name, payload, seed)]
                if mh != expected:
                    raise RuntimeError(
                        f"msg_hash mismatch for {(dataset, img_name, payload, seed)}: {mh} != {expected}"
                    )
                checked += 1
    print(f"[PRE-CHECK PASS] Verified {checked}/{checked} msg_hash values match unified V0.", flush=True)


def _run_calib_20k_task(
    task: Tuple[int, int, str, str, str, Tuple[float, float, float], List[np.ndarray]],
) -> Tuple[int, int, Dict[str, Any]]:
    img_idx, l_idx, dataset, img_path_str, img_name, l_comb, msg = task
    l_str = format_lambda(l_comb)
    cfg = AblationConfig(lambdas=l_comb, layer_search="layer1")
    I = imread_double(Path(img_path_str))
    m_hash = compute_message_hash(msg)

    t0 = time.perf_counter()
    perf, _, side = embed_data(I, 20000, msg=msg, use_numba=True, config=cfg)
    elapsed = time.perf_counter() - t0

    row = {
        "dataset": dataset,
        "lambda": l_str,
        "image": img_name,
        "payload_target": 20000,
        "seed": 0,
        "PSNR": f"{float(perf[2, 0]):.4f}",
        "SSIM": f"{float(perf[1, 0]):.6f}",
        "n_star": side.layer[0].BN if side.layer else 0,
        "t_star": side.layer[0].BTP if side.layer else 0,
        "capacity": int(perf[0, 0]),
        "msg_hash": m_hash,
        "time_embed": f"{elapsed:.3f}",
    }
    return l_idx, img_idx, row


def freeze_lambda_star_20k(seed0_csv: Path, out_json: Path) -> Dict[str, Any]:
    by_key: Dict[Tuple[str, str], List[Dict[str, Any]]] = {}
    with open(seed0_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            by_key.setdefault((r["dataset"], r["image"]), []).append({
                "lambda": r["lambda"],
                "PSNR": float(r["PSNR"]),
                "capacity": int(r["capacity"]),
            })

    selection: Dict[str, Any] = {}
    for (dataset, img), rows in by_key.items():
        base_row = next(r for r in rows if r["lambda"] == BASELINE_LAMBDA)
        base_psnr = base_row["PSNR"]
        valid_rows = [r for r in rows if r["capacity"] >= 19996]
        pool = valid_rows if valid_rows else rows
        max_psnr = max(r["PSNR"] for r in pool)
        best_candidates = [r for r in pool if abs(r["PSNR"] - max_psnr) < 1e-6]
        diff = max_psnr - base_psnr
        if diff < 0.0001:
            chosen = BASELINE_LAMBDA
            chosen_psnr = base_psnr
            status = "Baseline (gain < 0.0001 dB)"
        else:
            chosen = best_candidates[0]["lambda"]
            chosen_psnr = best_candidates[0]["PSNR"]
            status = f"Argmax (gain = +{diff:.4f} dB)"
        selection[f"{dataset}|{img}"] = {
            "dataset": dataset,
            "image": img,
            "baseline_lambda": BASELINE_LAMBDA,
            "baseline_psnr": base_psnr,
            "lambda_star": chosen,
            "psnr_star": chosen_psnr,
            "delta_psnr_seed0": chosen_psnr - base_psnr,
            "status": status,
        }
    out_json.write_text(json.dumps(selection, indent=2), encoding="utf-8")
    return selection


def load_all_frozen_lambdas(star_20k: Dict[str, Any]) -> Dict[Tuple[str, str, int], Tuple[float, float, float]]:
    """Return mapping (dataset, image, payload) -> frozen lambda tuple from Seed 0."""
    mapping: Dict[Tuple[str, str, int], Tuple[float, float, float]] = {}

    star_10k_paths = [
        ("usc_sipi_5", ROOT_DIR / "results" / "proposed" / "lambda_star_selection.json"),
        ("usc_sipi_confirm_3", ROOT_DIR / "results" / "confirm" / "lambda_star_confirm.json"),
        ("kodak_24", ROOT_DIR / "results" / "kodak" / "lambda" / "lambda_star_kodak.json"),
    ]
    for ds, p in star_10k_paths:
        obj = json.loads(p.read_text(encoding="utf-8"))
        for img, info in obj.items():
            mapping[(ds, img, 10000)] = parse_lambda_tuple(info["lambda_star"])

    for _, info in star_20k.items():
        mapping[(info["dataset"], info["image"], 20000)] = parse_lambda_tuple(info["lambda_star"])

    if len(mapping) != 64:
        raise RuntimeError(f"Expected 64 frozen lambda entries (32 imgs x 2 payloads), got {len(mapping)}")
    return mapping


def _run_combined_task(
    task: Tuple[int, str, str, str, str, str, str, str, Tuple[float, float, float], int, int, int, int, List[np.ndarray]],
) -> Tuple[int, str, int, int, Dict[str, Any]]:
    (
        order_idx,
        dataset,
        img_path_str,
        img_name,
        lambda_rule,
        h1_mode,
        method_name,
        layer_search,
        l_tuple,
        payload,
        seed,
        side_bits,
        delta_bits_vs_v0,
        msg,
    ) = task
    img_path = Path(img_path_str)
    I = imread_double(img_path)
    cfg = AblationConfig(lambdas=l_tuple, layer_search=layer_search, narrow_dn=8, narrow_dt=2)

    t0 = time.perf_counter()
    perf, stego, side = embed_data(I, payload, msg=msg, use_numba=True, config=cfg)
    time_embed = time.perf_counter() - t0

    capacity = int(perf[0, 0])
    ssim_val = float(perf[1, 0])
    psnr_val = float(perf[2, 0])

    if capacity == 0 or not side.layer:
        time_extract = 0.0
        eer = 1.0
        identical = False
    else:
        t1 = time.perf_counter()
        rec, extracted_bits = extract_data(stego, side, use_numba=True, config=cfg)
        time_extract = time.perf_counter() - t1

        all_orig = [lyr.bits.reshape(-1) for lyr in side.layer]
        orig_concat = np.concatenate(all_orig) if all_orig else np.array([], dtype=np.float64)
        if orig_concat.size > 0 and extracted_bits.size == orig_concat.size:
            eer = float(np.mean(orig_concat != extracted_bits))
        else:
            eer = 0.0 if orig_concat.size == 0 and extracted_bits.size == 0 else 1.0
        identical = bool(np.array_equal(rec, I))

    bpp_target = payload / float(I.shape[0] * I.shape[1])
    row = {
        "dataset": dataset,
        "lambda_rule": lambda_rule,
        "h1_mode": h1_mode,
        "method": method_name,
        "lambda_used": format_lambda(l_tuple),
        "image": img_name,
        "payload_target": payload,
        "bpp_target": f"{bpp_target:.6f}",
        "seed": seed,
        "msg_hash": compute_message_hash(msg),
        "capacity": capacity,
        "PSNR": f"{psnr_val:.4f}",
        "SSIM": f"{ssim_val:.6f}",
        "n_star_per_layer": ";".join(str(x) for x in side.stats.get("n_star_per_layer", [])),
        "t_star_per_layer": ";".join(str(x) for x in side.stats.get("t_star_per_layer", [])),
        "EPER_L1": f"{float(side.stats.get('EPER_L1', 0.0)):.6f}",
        "side_info_bits": side_bits,
        "delta_side_bits_vs_V0": delta_bits_vs_v0,
        "time_search": f"{float(side.stats.get('time_search_total', 0.0)):.3f}",
        "time_embed_total": f"{time_embed:.3f}",
        "time_extract": f"{time_extract:.3f}",
        "EER": f"{eer:.6g}",
        "identical": identical,
    }
    return order_idx, method_name, payload, seed, row


def write_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fieldnames)
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Run full 5-seed combined (Gambar 1) matrix on 32 images.")
    parser.add_argument("--workers", type=int, default=8)
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args()

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    images = load_dataset_images()
    golden_msgs = load_golden_messages(ROOT_DIR / "tests" / "golden")
    verify_msg_hashes_against_unified(images, golden_msgs)

    warmup_numba(images[0][1])
    t_global = time.perf_counter()

    # Stage 1: Seed 0 calibration at 20,000 bits for Aturan C
    if args.force or not LAMBDA_20K_SEED0_CSV.exists():
        t_s1 = time.perf_counter()
        print("=== Stage 1: Seed 0 Lambda Calibration at 20,000 bits (320 V0 runs) ===", flush=True)
        calib_tasks = []
        for l_idx, l_comb in enumerate(LAMBDA_COMBINATIONS):
            for img_idx, (ds, img_path, img_name) in enumerate(images):
                msg = build_message(ds, img_name, 20000, 0, golden_msgs)
                calib_tasks.append((img_idx, l_idx, ds, str(img_path), img_name, l_comb, msg))

        with ProcessPoolExecutor(max_workers=args.workers) as executor:
            completed = [f.result() for f in as_completed([executor.submit(_run_calib_20k_task, t) for t in calib_tasks])]
        completed.sort(key=lambda x: (x[0], x[1]))
        calib_rows = [x[2] for x in completed]
        write_csv(LAMBDA_20K_SEED0_CSV, CALIB_FIELDNAMES, calib_rows)
        print(f"Stage 1 saved {len(calib_rows)} rows in {time.perf_counter() - t_s1:.2f}s", flush=True)
    else:
        print(f"Stage 1 already exists: {LAMBDA_20K_SEED0_CSV}", flush=True)

    star_20k = freeze_lambda_star_20k(LAMBDA_20K_SEED0_CSV, LAMBDA_STAR_20K_JSON)
    frozen_map = load_all_frozen_lambdas(star_20k)
    print(f"Loaded frozen lambda* map ({len(frozen_map)} entries across 10k and 20k).", flush=True)

    # Stage 2: 6 configurations x 32 images x 2 payloads x 5 seeds = 1,920 runs
    configs = [
        ("RuleB", "V0", "B+V0", "layer1", 6, 0),
        ("RuleC", "V0", "C+V0", "layer1", 10, 4),
        ("RuleB", "H1b", "B+H1b", "narrow", 24, 18),
        ("RuleC", "H1b", "C+H1b", "narrow", 28, 22),
        ("RuleB", "H1a", "B+H1a", "all", 24, 18),
        ("RuleC", "H1a", "C+H1a", "all", 28, 22),
    ]

    all_new_rows: List[Dict[str, Any]] = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for lambda_rule, h1_mode, method_name, layer_search, side_bits, delta_bits in configs:
            batch_csv = OUT_DIR / f"{method_name.replace('+', '_')}_all.csv"
            if batch_csv.exists() and not args.force:
                with open(batch_csv, "r", encoding="utf-8") as f:
                    rows = list(csv.DictReader(f))
                all_new_rows.extend(rows)
                print(f"[{method_name}] Loaded existing {batch_csv} ({len(rows)} rows).", flush=True)
                continue

            t_m = time.perf_counter()
            tasks = []
            order_idx = 0
            for ds, img_path, img_name in images:
                for payload in DEFAULT_PAYLOADS:
                    l_tuple = RULE_B_LAMBDAS if lambda_rule == "RuleB" else frozen_map[(ds, img_name, payload)]
                    for seed in DEFAULT_SEEDS:
                        msg = build_message(ds, img_name, payload, seed, golden_msgs)
                        tasks.append((
                            order_idx,
                            ds,
                            str(img_path),
                            img_name,
                            lambda_rule,
                            h1_mode,
                            method_name,
                            layer_search,
                            l_tuple,
                            payload,
                            seed,
                            side_bits,
                            delta_bits,
                            msg,
                        ))
                        order_idx += 1

            print(f"--- Running {method_name} ({len(tasks)} runs, workers={args.workers}) ---", flush=True)
            completed = [f.result() for f in as_completed([executor.submit(_run_combined_task, t) for t in tasks])]
            completed.sort(key=lambda x: x[0])
            rows = [x[4] for x in completed]
            write_csv(batch_csv, COMBINED_FIELDNAMES, rows)
            all_new_rows.extend(rows)

            cap_fail = sum(1 for r in rows if int(r["capacity"]) < int(r["payload_target"]) - 4)
            rev_fail = sum(1 for r in rows if str(r["identical"]) != "True" or float(r["EER"]) != 0.0)
            print(
                f"Saved {batch_csv} ({len(rows)} rows) in {time.perf_counter() - t_m:.2f}s | "
                f"cap_fail={cap_fail} | rev_fail={rev_fail}",
                flush=True,
            )

    # Combine with Baseline A rows from results/unified/h1_all_datasets.csv
    unified_rows: List[Dict[str, Any]] = []
    h1_ref_csv = ROOT_DIR / "results" / "unified" / "h1_all_datasets.csv"
    with open(h1_ref_csv, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            h1_m = r["method"]
            m_name = f"A+{h1_m}"
            s_bits = 6 if h1_m == "V0" else 24
            unified_rows.append({
                "dataset": r["dataset"],
                "lambda_rule": "RuleA",
                "h1_mode": h1_m,
                "method": m_name,
                "lambda_used": "(0.40;0.40;0.20)",
                "image": r["image"],
                "payload_target": r["payload_target"],
                "bpp_target": r["bpp_target"],
                "seed": r["seed"],
                "msg_hash": r["msg_hash"],
                "capacity": r["capacity"],
                "PSNR": r["PSNR"],
                "SSIM": r["SSIM"],
                "n_star_per_layer": r["n_star_per_layer"],
                "t_star_per_layer": r["t_star_per_layer"],
                "EPER_L1": r["EPER_L1"],
                "side_info_bits": s_bits,
                "delta_side_bits_vs_V0": s_bits - 6,
                "time_search": r["time_search"],
                "time_embed_total": r["time_embed_total"],
                "time_extract": r["time_extract"],
                "EER": r["EER"],
                "identical": r["identical"],
            })

    unified_rows.extend(all_new_rows)
    write_csv(COMBINED_ALL_CSV, COMBINED_FIELDNAMES, unified_rows)
    print(
        f"=== Unified Combined Complete: {len(unified_rows)} total rows saved to {COMBINED_ALL_CSV} "
        f"in {time.perf_counter() - t_global:.2f}s ===",
        flush=True,
    )


if __name__ == "__main__":
    main()
