#!/usr/bin/env python3
"""Parallel runner for Proposed Method H1 (V0, H1a, H1b) on confirm and kodak datasets."""

from __future__ import annotations

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
os.environ.setdefault("MKL_NUM_THREADS", "1")

import argparse
from concurrent.futures import ProcessPoolExecutor, as_completed
import hashlib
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
from scripts.run_proposed_h1 import (
    DEFAULT_PAYLOADS,
    DEFAULT_SEEDS,
    PROPOSED_METHODS,
    compute_message_hash,
    get_deterministic_message,
    load_golden_messages,
    write_seed_csv,
)

CONFIRM_IMAGES = ["5.2.08.bmp", "5.2.09.bmp", "5.2.10.bmp"]


def generate_kodak_message(image_name: str, payload: int, seed: int) -> List[np.ndarray]:
    """Generate deterministic 4-layer secret bitstreams for Kodak images."""
    digest = hashlib.sha256(f"kodak|{image_name}|{int(payload)}|{int(seed)}".encode("utf-8")).digest()
    combined_seed = int.from_bytes(digest[:4], "little")
    rng = np.random.default_rng(combined_seed)
    pylod = int(np.ceil(payload / 4.0))
    return [
        rng.integers(0, 2, size=pylod + 2, dtype=np.int64).astype(np.float64)
        for _ in range(4)
    ]


def _run_h1_task(task: Tuple[int, int, str, str, int, int, str, AblationConfig, int, List[np.ndarray]]) -> Tuple[int, int, Dict[str, Any]]:
    """Worker entrypoint for a single (method, image, payload, seed) H1 run."""
    (
        img_idx,
        pay_idx,
        img_path_str,
        img_name,
        payload,
        seed,
        method_name,
        config,
        side_info_bits,
        msg_arg,
    ) = task
    img_path = Path(img_path_str)
    I = imread_double(img_path)

    t0 = time.perf_counter()
    perf, stego, side = embed_data(I, payload, msg=msg_arg, use_numba=True, config=config)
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
        rec, extracted_bits = extract_data(stego, side, use_numba=True, config=config)
        time_extract = time.perf_counter() - t1

        all_orig_bits = [lyr.bits.reshape(-1) for lyr in side.layer]
        orig_concat = np.concatenate(all_orig_bits) if all_orig_bits else np.array([], dtype=np.float64)
        if orig_concat.size > 0 and extracted_bits.size == orig_concat.size:
            eer = float(np.mean(orig_concat != extracted_bits))
        else:
            eer = 0.0 if orig_concat.size == 0 and extracted_bits.size == 0 else 1.0
        identical = bool(np.array_equal(rec, I))

    n_star_layers = ";".join(str(x) for x in side.stats.get("n_star_per_layer", []))
    t_star_layers = ";".join(str(x) for x in side.stats.get("t_star_per_layer", []))
    time_search = float(side.stats.get("time_search_total", 0.0))
    eper_l1 = float(side.stats.get("EPER_L1", 0.0))

    row = {
        "method": method_name,
        "image": img_name,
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
    return img_idx, pay_idx, row


def warmup_numba(sample_image: Path) -> None:
    """Compile and cache Numba kernels in the main process before spawning workers."""
    t0 = time.perf_counter()
    I = imread_double(sample_image)
    cfg = AblationConfig(layer_search="layer1")
    warmup_payload = 1000
    pylod = int(np.ceil(warmup_payload / 4.0))
    rng = np.random.default_rng(0)
    msg = [rng.integers(0, 2, size=pylod + 2, dtype=np.int64).astype(np.float64) for _ in range(4)]
    _, stego, side = embed_data(I, warmup_payload, msg=msg, use_numba=True, config=cfg)
    if side.layer:
        extract_data(stego, side, use_numba=True, config=cfg)
    print(f"Numba JIT warmup complete in {time.perf_counter() - t0:.2f}s.", flush=True)


def main() -> None:
    parser = argparse.ArgumentParser(description="Parallel H1 runner for confirm and kodak datasets.")
    parser.add_argument("--dataset", required=True, choices=["confirm", "kodak"], help="Target dataset.")
    parser.add_argument("--methods", default="V0,H1a,H1b", help="Comma-separated methods.")
    parser.add_argument("--seeds", default=",".join(str(s) for s in DEFAULT_SEEDS), help="Comma-separated seeds.")
    parser.add_argument("--payloads", default=",".join(str(p) for p in DEFAULT_PAYLOADS), help="Comma-separated payloads.")
    parser.add_argument("--workers", type=int, default=8, help="ProcessPoolExecutor max_workers.")
    parser.add_argument("--out", default=None, help="Output directory override.")
    parser.add_argument("--force", action="store_true", help="Overwrite existing CSVs.")
    args = parser.parse_args()

    methods_to_run = [m.strip() for m in args.methods.split(",") if m.strip()]
    seeds_to_run = [int(s.strip()) for s in args.seeds.split(",") if s.strip()]
    payloads_to_run = [int(p.strip()) for p in args.payloads.split(",") if p.strip()]

    if args.dataset == "confirm":
        image_dir = ROOT_DIR / "data" / "confirm"
        images_list = list(CONFIRM_IMAGES)
        default_out = ROOT_DIR / "results" / "confirm" / "h1"
        golden_msgs = load_golden_messages(ROOT_DIR / "tests" / "golden")
    else:
        image_dir = ROOT_DIR / "data" / "kodak"
        images_list = sorted(p.name for p in image_dir.glob("kodim*.png"))
        if len(images_list) != 24:
            raise RuntimeError(f"Expected 24 Kodak images in {image_dir}, found {len(images_list)}")
        default_out = ROOT_DIR / "results" / "kodak" / "h1"
        golden_msgs = {}

    out_dir = Path(args.out) if args.out else default_out
    out_dir.mkdir(parents=True, exist_ok=True)

    for method in methods_to_run:
        if method not in PROPOSED_METHODS:
            raise ValueError(f"Unknown method {method!r}")

    print(f"=== H1 Dataset Runner: dataset={args.dataset} | images={len(images_list)} | workers={args.workers} ===")
    print(f"Methods={methods_to_run} | Seeds={seeds_to_run} | Payloads={payloads_to_run} | Out={out_dir}", flush=True)

    pending_batches = []
    for method in methods_to_run:
        for seed in seeds_to_run:
            csv_path = out_dir / f"{method}_seed{seed}.csv"
            if csv_path.exists() and not args.force:
                print(f"[{method} Seed {seed}] Exists: {csv_path} (skipping)", flush=True)
            else:
                pending_batches.append((method, seed, csv_path))

    if not pending_batches:
        print("All requested CSVs already exist. Nothing to run.", flush=True)
        return

    warmup_numba(image_dir / images_list[0])
    t_all = time.perf_counter()

    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for method, seed, csv_path in pending_batches:
            cfg, desc, side_bits = PROPOSED_METHODS[method]
            t_batch = time.perf_counter()
            print(f"--- Running {method} Seed {seed} ({len(images_list) * len(payloads_to_run)} tasks): {desc} ---", flush=True)

            tasks = []
            for img_idx, img_name in enumerate(images_list):
                img_path = image_dir / img_name
                if not img_path.exists():
                    raise FileNotFoundError(f"Missing image: {img_path}")
                for pay_idx, payload in enumerate(payloads_to_run):
                    if args.dataset == "confirm":
                        msg_arg = get_deterministic_message(golden_msgs, img_name, payload, seed, CONFIRM_IMAGES)
                    else:
                        msg_arg = generate_kodak_message(img_name, payload, seed)
                    tasks.append((
                        img_idx,
                        pay_idx,
                        str(img_path),
                        img_name,
                        payload,
                        seed,
                        method,
                        cfg,
                        side_bits,
                        msg_arg,
                    ))

            futures = [executor.submit(_run_h1_task, t) for t in tasks]
            completed = []
            for fut in as_completed(futures):
                completed.append(fut.result())

            completed.sort(key=lambda item: (item[0], item[1]))
            rows = [item[2] for item in completed]
            write_seed_csv(csv_path, rows)

            n_fail_cap = sum(1 for r in rows if int(r["capacity"]) < int(r["payload_target"]) - 4)
            n_fail_rev = sum(1 for r in rows if not bool(r["identical"]) or float(r["EER"]) != 0.0)
            dt_batch = time.perf_counter() - t_batch
            print(
                f"Saved {csv_path} ({len(rows)} rows) in {dt_batch:.2f}s | "
                f"cap_failures={n_fail_cap} | rev_failures={n_fail_rev}",
                flush=True,
            )

    print(f"=== Completed dataset={args.dataset} in {time.perf_counter() - t_all:.2f}s ===", flush=True)


if __name__ == "__main__":
    main()
