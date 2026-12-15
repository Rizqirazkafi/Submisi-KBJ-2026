"""CLI runner for MAF-PPVO experiments (equivalent to `main.m` and `test_multi.m`).

Usage:
    python run_experiments.py                # Run 5 images x {10000, 20000} bits
    python run_experiments.py --use-matlab-rng  # Inject MATLAB rng(0) bitstreams from golden_rng_msgs.mat
"""

from __future__ import annotations

import argparse
from pathlib import Path
import sys
from typing import Any, Dict, List, Optional, Sequence, Tuple

ROOT_DIR = Path(__file__).resolve().parent
SRC_DIR = ROOT_DIR / "src"
for _p in (str(ROOT_DIR), str(SRC_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import numpy as np
import scipy.io

from maf_ppvo.main import DEFAULT_CODE_DIR, DEFAULT_IMAGES, run_main, run_test_multi


def load_matlab_test_multi_msgs(golden_dir: Path) -> Dict[Tuple[int, int], List[np.ndarray]]:
    """Load exact MATLAB `rng(0)` message bitstreams for `test_multi.m` from `golden_rng_msgs.mat`."""
    mat_path = golden_dir / "golden_rng_msgs.mat"
    if not mat_path.exists():
        return {}
    data = scipy.io.loadmat(mat_path)
    cell_arr = data["msgs_test_multi"]
    msgs: Dict[Tuple[int, int], List[np.ndarray]] = {}
    for i in range(5):
        for p_idx in range(2):
            msgs[(i, p_idx)] = [np.asarray(cell_arr[i, p_idx, lvl]).reshape(-1) for lvl in range(4)]
    return msgs


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MAF-PPVO experiments (main.m & test_multi.m).")
    parser.add_argument(
        "--mode",
        choices=("test_multi", "main"),
        default="test_multi",
        help="Run 'test_multi' (5 images x {10000, 20000}) or 'main' (Barbara 10000).",
    )
    parser.add_argument(
        "--use-matlab-rng",
        action="store_true",
        default=True,
        help="Use exported MATLAB rng(0) bitstreams if available (default: True).",
    )
    parser.add_argument(
        "--no-matlab-rng",
        action="store_false",
        dest="use_matlab_rng",
        help="Use Python's default_rng(0) instead of MATLAB's exported rng(0) bitstreams.",
    )
    args = parser.parse_args()

    golden_dir = ROOT_DIR / "tests" / "golden"

    if args.mode == "main":
        msgs_map: Optional[Dict[Tuple[int, int], List[np.ndarray]]] = None
        if args.use_matlab_rng and (golden_dir / "golden_rng_msgs.mat").exists():
            d = scipy.io.loadmat(golden_dir / "golden_rng_msgs.mat")
            msgs_map = {(0, 10000): [np.asarray(m).reshape(-1) for m in d["msgs_single_10k"][0]]}
        run_main(imgs=("Barbara.bmp",), payloads=(10000,), verify=True, msgs_per_run=msgs_map)
    else:
        test_msgs: Optional[Dict[Tuple[int, int], List[np.ndarray]]] = (
            load_matlab_test_multi_msgs(golden_dir) if args.use_matlab_rng else None
        )
        records = run_test_multi(
            imgs=DEFAULT_IMAGES,
            payloads=(10000, 20000),
            image_dir=DEFAULT_CODE_DIR,
            msgs_per_run=test_msgs,
        )
        print("\n=== Ringkasan Hasil Eksperimen (MAF-PPVO) ===")
        print(f"{'Citra':<14} {'Payload':>8} {'Kapasitas':>10} {'PSNR (dB)':>10} {'SSIM':>9} {'n*':>4} {'t*':>4} {'EER':>6} {'Identik':>8}")
        print("-" * 80)
        for r in records:
            print(
                f"{r['image']:<14} {r['payload']:>8d} {r['capacity']:>10d} "
                f"{r['psnr']:>10.2f} {r['ssim']:>9.4f} {r['n_star']:>4d} {r['t_star']:>4d} "
                f"{r['eer']:>6g} {str(r['identical']):>8}"
            )


if __name__ == "__main__":
    main()
