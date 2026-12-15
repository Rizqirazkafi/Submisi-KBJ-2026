#!/usr/bin/env python3
"""Runner for Proposed Method H1 (Layerwise parameter search).

Evaluates:
- V0: Baseline (search only on Layer 1, reuse for Layers 2-4)
- H1a: Full grid search (39 candidate pairs) on each layer
- H1b: Narrowed search around Layer 1 optimum on Layers 2-4

Configurations:
- 5 images: Airplane, Baboon, Barbara, Boat, Peppers
- 2 payloads: 10,000 and 20,000 bits
- 5 seeds: seed 0 from MATLAB rng(0) golden, seed 1-4 deterministic PRNG
"""

import argparse
import csv
import hashlib
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple
import numpy as np
import scipy.io

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double

DEFAULT_IMAGES = ["Airplane.bmp", "Baboon.bmp", "Barbara.bmp", "Boat.bmp", "Peppers.bmp"]
DEFAULT_PAYLOADS = [10000, 20000]
DEFAULT_SEEDS = [0, 1, 2, 3, 4]

PROPOSED_METHODS: Dict[str, Tuple[AblationConfig, str, int]] = {
    "V0": (
        AblationConfig(layer_search="layer1"),
        "Baseline (Layer 1 search, reuse on Layers 2-4)",
        6,  # 6 bits side info for 1 index into 39 candidate pairs
    ),
    "H1a": (
        AblationConfig(layer_search="all"),
        "H1a: Full layerwise search across all 4 layers",
        24,  # 4 layers * 6 bits = 24 bits side info
    ),
    "H1b": (
        AblationConfig(layer_search="narrow", narrow_dn=8, narrow_dt=2),
        "H1b: Narrow layerwise search around Layer 1 optimum",
        24,  # 4 layers * 6 bits = 24 bits side info
    ),
}

CSV_FIELDNAMES = [
    "method",
    "image",
    "payload_target",
    "seed",
    "msg_hash",
    "capacity",
    "PSNR",
    "SSIM",
    "n_star_per_layer",
    "t_star_per_layer",
    "EPER_L1",
    "side_info_bits",
    "time_search",
    "time_embed_total",
    "time_extract",
    "EER",
    "identical",
]


def compute_message_hash(msg: Sequence[np.ndarray]) -> str:
    """Compute SHA-1 hex digest of the concatenated message bitstream across 4 layers."""
    concatenated = np.concatenate([np.asarray(m, dtype=np.uint8).reshape(-1) for m in msg])
    return hashlib.sha1(concatenated.tobytes()).hexdigest()


def load_golden_messages(golden_dir: Path) -> Dict[Tuple[int, int], List[np.ndarray]]:
    """Load MATLAB rng(0) bitstreams for 5 images x 2 payloads."""
    mat_path = golden_dir / "golden_rng_msgs.mat"
    if not mat_path.exists():
        raise FileNotFoundError(f"Golden messages not found at {mat_path}")
    data = scipy.io.loadmat(str(mat_path))
    cell_arr = data["msgs_test_multi"]
    msgs = {}
    for i in range(5):
        for p_idx in range(2):
            msgs[(i, p_idx)] = [cell_arr[i, p_idx, lvl].reshape(-1) for lvl in range(4)]
    return msgs


def get_deterministic_message(
    golden_msgs: Dict[Tuple[int, int], List[np.ndarray]],
    image_name: str,
    payload: int,
    seed: int,
    images_list: Sequence[str],
) -> List[np.ndarray]:
    """Generate exact secret bits for (image, payload, seed), identical for V0, H1a, H1b."""
    img_idx = images_list.index(image_name) if image_name in images_list else 0
    if seed == 0:
        p_idx = 0 if payload == 10000 else 1
        return golden_msgs[(img_idx, p_idx)]

    # Deterministic generation for seed 1..4:
    # Seed combined with img_idx and payload ensures distinct random streams per test case,
    # but strictly identical bits across V0, H1a, and H1b for that test case.
    combined_seed = int((seed * 1000003) ^ (img_idx * 1009) ^ int(payload)) & 0xFFFFFFFF
    rng = np.random.default_rng(combined_seed)
    pylod = int(np.ceil(payload / 4.0))
    return [
        rng.integers(0, 2, size=pylod + 2, dtype=np.int64).astype(np.float64)
        for _ in range(4)
    ]


def run_single_experiment(
    img_path: Path,
    payload: int,
    seed: int,
    method_name: str,
    config: AblationConfig,
    side_info_bits: int,
    msg_arg: List[np.ndarray],
    use_numba: bool = True,
) -> Dict[str, Any]:
    """Run embedding and extraction for one (method, image, payload, seed)."""
    I = imread_double(img_path)

    t0 = time.perf_counter()
    perf, stego, side = embed_data(I, payload, msg=msg_arg, use_numba=use_numba, config=config)
    time_embed = time.perf_counter() - t0

    capacity = int(perf[0, 0])
    ssim_val = float(perf[1, 0])
    psnr_val = float(perf[2, 0])

    t1 = time.perf_counter()
    rec, extracted_bits = extract_data(stego, side, use_numba=use_numba, config=config)
    time_extract = time.perf_counter() - t1

    all_orig_bits: List[np.ndarray] = []
    for lyr in side.layer:
        all_orig_bits.append(lyr.bits.reshape(-1))
    if all_orig_bits:
        orig_concat = np.concatenate(all_orig_bits)
        if orig_concat.size > 0 and extracted_bits.size == orig_concat.size:
            eer = float(np.mean(orig_concat != extracted_bits))
        else:
            eer = 0.0 if orig_concat.size == 0 and extracted_bits.size == 0 else 1.0
    else:
        eer = 0.0

    identical = bool(np.array_equal(rec, I))

    n_star_layers = ";".join(str(x) for x in side.stats.get("n_star_per_layer", []))
    t_star_layers = ";".join(str(x) for x in side.stats.get("t_star_per_layer", []))
    time_search = side.stats.get("time_search_total", 0.0)
    eper_l1 = side.stats.get("EPER_L1", 0.0)

    return {
        "method": method_name,
        "image": img_path.name,
        "payload_target": payload,
        "seed": seed,
        "msg_hash": compute_message_hash(msg_arg),
        "capacity": capacity,
        "PSNR": f"{psnr_val:.4f}",
        "SSIM": f"{ssim_val:.6f}",
        "n_star_per_layer": n_star_layers,
        "t_star_per_layer": t_star_layers,
        "EPER_L1": f"{eper_l1:.6f}",
        "side_info_bits": side_info_bits,
        "time_search": f"{time_search:.3f}",
        "time_embed_total": f"{time_embed:.3f}",
        "time_extract": f"{time_extract:.3f}",
        "EER": f"{eer:.6g}",
        "identical": identical,
    }


def write_seed_csv(csv_path: Path, rows: List[Dict[str, Any]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def read_seed_csv(csv_path: Path) -> List[Dict[str, Any]]:
    rows = []
    with open(csv_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def verify_v0_seed0_against_ablation(
    v0_seed0_csv: Path,
    ablation_v0_csv: Path,
) -> bool:
    """Verify that V0 seed 0 results are 100% identical to results/ablation_V0.csv."""
    if not ablation_v0_csv.exists():
        print(f"Warning: {ablation_v0_csv} not found for comparison.")
        return True

    rows_proposed = {
        (r["image"], int(r["payload_target"])): (int(r["capacity"]), float(r["PSNR"]))
        for r in read_seed_csv(v0_seed0_csv)
    }
    rows_ablation = {}
    with open(ablation_v0_csv, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows_ablation[(r["image"], int(r["payload_target"]))] = (
                int(r["capacity"]),
                float(r["PSNR"]),
            )

    all_matched = True
    print("\n=== Verifying V0 Seed 0 vs results/ablation_V0.csv ===")
    for key, (cap_p, psnr_p) in sorted(rows_proposed.items()):
        if key not in rows_ablation:
            print(f"  [MISMATCH] {key} missing in ablation V0!")
            all_matched = False
            continue
        cap_a, psnr_a = rows_ablation[key]
        if cap_p != cap_a or not np.isclose(psnr_p, psnr_a, atol=1e-4):
            print(f"  [MISMATCH] {key}: proposed=(cap={cap_p}, PSNR={psnr_p:.4f}) vs ablation=(cap={cap_a}, PSNR={psnr_a:.4f})")
            all_matched = False
        else:
            print(f"  [MATCH] {key[0]:12s} {key[1]:5d}b: cap={cap_p}, PSNR={psnr_p:.4f} dB (IDENTICAL)")

    return all_matched


def main():
    parser = argparse.ArgumentParser(description="Runner for Proposed Method H1 (Layerwise Search)")
    parser.add_argument(
        "--methods",
        default="V0,H1a,H1b",
        help="Comma-separated methods to run: V0, H1a, H1b.",
    )
    parser.add_argument(
        "--seeds",
        default="0,1,2,3,4",
        help="Comma-separated seeds: 0,1,2,3,4.",
    )
    parser.add_argument(
        "--images",
        default=",".join(DEFAULT_IMAGES),
        help="Comma-separated image filenames.",
    )
    parser.add_argument(
        "--payloads",
        default=",".join(str(p) for p in DEFAULT_PAYLOADS),
        help="Comma-separated target payloads in bits.",
    )
    parser.add_argument(
        "--out",
        default="results/proposed",
        help="Output directory for CSVs.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-running even if output CSV exists.",
    )
    parser.add_argument(
        "--no-numba",
        action="store_true",
        help="Disable Numba kernels.",
    )
    args = parser.parse_args()

    methods_to_run = [m.strip() for m in args.methods.split(",") if m.strip()]
    seeds_to_run = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
    images_to_run = [img.strip() for img in args.images.split(",") if img.strip()]
    payloads_to_run = [int(p.strip()) for p in args.payloads.split(",") if p.strip()]

    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    images_dir = ROOT_DIR / "data" / "standard5"
    golden_dir = ROOT_DIR / "tests" / "golden"

    golden_msgs = load_golden_messages(golden_dir)

    print("=== Starting Proposed Method H1 Evaluation ===")
    print(f"Methods: {methods_to_run}")
    print(f"Seeds: {seeds_to_run}")
    print(f"Images: {images_to_run}")
    print(f"Payloads: {payloads_to_run}")
    print(f"Output directory: {out_dir}")
    print(f"Force re-run: {args.force}")
    print(f"Use Numba: {not args.no_numba}")
    print()

    for method in methods_to_run:
        if method not in PROPOSED_METHODS:
            raise ValueError(f"Unknown method {method!r}. Choose from {list(PROPOSED_METHODS.keys())}")
        cfg, desc, side_bits = PROPOSED_METHODS[method]

        for seed in seeds_to_run:
            csv_path = out_dir / f"{method}_seed{seed}.csv"
            if csv_path.exists() and not args.force:
                print(f"[{method} Seed {seed}] Already exists: {csv_path} (skipping, use --force to overwrite)")
                if method == "V0" and seed == 0:
                    matched = verify_v0_seed0_against_ablation(csv_path, ROOT_DIR / "results" / "ablation_V0.csv")
                    if not matched:
                        print("ERROR: V0 seed 0 mismatch! Stopping.")
                        sys.exit(1)
                continue

            print(f"--- Running {method} (Seed {seed}): {desc} ---")
            rows = []
            for img_name in images_to_run:
                img_path = images_dir / img_name
                if not img_path.exists():
                    raise FileNotFoundError(f"Image {img_path} not found")

                for payload in payloads_to_run:
                    msg = get_deterministic_message(golden_msgs, img_name, payload, seed, images_to_run)
                    res = run_single_experiment(
                        img_path=img_path,
                        payload=payload,
                        seed=seed,
                        method_name=method,
                        config=cfg,
                        side_info_bits=side_bits,
                        msg_arg=msg,
                        use_numba=(not args.no_numba),
                    )
                    rows.append(res)
                    print(
                        f"  {method} | Seed {seed} | {img_name:12s} | {payload:5d}b | "
                        f"cap={res['capacity']:5d} | PSNR={res['PSNR']} dB | SSIM={res['SSIM']} | "
                        f"n*=[{res['n_star_per_layer']}] | t*=[{res['t_star_per_layer']}] | "
                        f"t_search={res['time_search']}s | ident={res['identical']}"
                    )

            write_seed_csv(csv_path, rows)
            print(f"Saved: {csv_path}\n")

            if method == "V0" and seed == 0:
                matched = verify_v0_seed0_against_ablation(csv_path, ROOT_DIR / "results" / "ablation_V0.csv")
                if not matched:
                    print("ERROR: V0 seed 0 mismatch with results/ablation_V0.csv! Stopping.")
                    sys.exit(1)
                print(">>> V0 Seed 0 Verification against ablation_V0.csv PASSED! <<<\n")


if __name__ == "__main__":
    main()
