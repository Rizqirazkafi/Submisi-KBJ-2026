"""Tier 1 Ablation Study CLI for MAF-PPVO.

Evaluates each ablation variant across 5 standard images x {10000, 20000} bit payloads.
Preserves identical secret bitstreams from `tests/golden/golden_rng_msgs.mat`.

Usage:
    python scripts/run_ablation.py
    python scripts/run_ablation.py --variants V0,A1 --images Airplane.bmp
"""

from __future__ import annotations

import argparse
import csv
from pathlib import Path
import sys
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple

# Ensure project root and src/ are in sys.path
ROOT_DIR = Path(__file__).resolve().parent.parent
SRC_DIR = ROOT_DIR / "src"
for p in (str(ROOT_DIR), str(SRC_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

import numpy as np
import scipy.io

from maf_ppvo.config import CLASSIC_MAP_ID, AblationConfig, resolve_config
from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double
from maf_ppvo.main import DEFAULT_CODE_DIR, DEFAULT_IMAGES

# Tier 1 Variant Definitions
TIER1_VARIANTS: Dict[str, Tuple[AblationConfig, str]] = {
    "V0": (
        AblationConfig(),
        "Baseline (MATLAB bit-identical default)",
    ),
    "A1": (
        AblationConfig(predictor_mode="awp"),
        "AWP only: pred = round(predDir)",
    ),
    "A2": (
        AblationConfig(predictor_mode="tmp"),
        "TMP only: pred = round(predTrim)",
    ),
    "B1": (
        AblationConfig(use_maf=False),
        "No MAF: context in global sequence order",
    ),
    "B2": (
        AblationConfig(lambdas=(1.0, 0.0, 0.0)),
        "MAF lambdas = (1, 0, 0) [Fd only]",
    ),
    "B3": (
        AblationConfig(lambdas=(0.0, 1.0, 0.0)),
        "MAF lambdas = (0, 1, 0) [DAA only]",
    ),
    "B4": (
        AblationConfig(lambdas=(0.0, 0.0, 1.0)),
        "MAF lambdas = (0, 0, 1) [CPAA only]",
    ),
    "B5": (
        AblationConfig(lambdas=(0.34, 0.33, 0.33)),
        "MAF lambdas = (0.34, 0.33, 0.33) [Equal weights]",
    ),
    "D1": (
        AblationConfig(fixed_map_id=CLASSIC_MAP_ID),
        f"Classic mapping ID {CLASSIC_MAP_ID} (no adaptive mapping)",
    ),
}

# Tier 2 Variant Definitions (Sensitivity of L, n, t & Adaptive Search Value)
TIER2_VARIANTS: Dict[str, Tuple[AblationConfig, str]] = {
    # C1-n: fixed_n in {8, 16, 24, 32, 40}, fixed_t = min(8, floor(n/2))
    # Note: for n=8, floor(8/2)=4, so fixed_t = min(8, 4) = 4 (n=8 cannot have t=8).
    "C1-n8": (
        AblationConfig(fixed_n=8, fixed_t=4),
        "Fixed context n=8, t=min(8, floor(8/2))=4",
    ),
    "C1-n16": (
        AblationConfig(fixed_n=16, fixed_t=8),
        "Fixed context n=16, t=min(8, floor(16/2))=8",
    ),
    "C1-n24": (
        AblationConfig(fixed_n=24, fixed_t=8),
        "Fixed context n=24, t=min(8, floor(24/2))=8",
    ),
    "C1-n32": (
        AblationConfig(fixed_n=32, fixed_t=8),
        "Fixed context n=32, t=min(8, floor(32/2))=8",
    ),
    "C1-n40": (
        AblationConfig(fixed_n=40, fixed_t=8),
        "Fixed context n=40, t=min(8, floor(40/2))=8",
    ),
    # C2-t: fixed_n=32, fixed_t in {2, 4, 6, 8, 10, 12}
    "C2-t2": (
        AblationConfig(fixed_n=32, fixed_t=2),
        "Fixed n=32, extreme pixels t=2",
    ),
    "C2-t4": (
        AblationConfig(fixed_n=32, fixed_t=4),
        "Fixed n=32, extreme pixels t=4",
    ),
    "C2-t6": (
        AblationConfig(fixed_n=32, fixed_t=6),
        "Fixed n=32, extreme pixels t=6",
    ),
    "C2-t8": (
        AblationConfig(fixed_n=32, fixed_t=8),
        "Fixed n=32, extreme pixels t=8",
    ),
    "C2-t10": (
        AblationConfig(fixed_n=32, fixed_t=10),
        "Fixed n=32, extreme pixels t=10",
    ),
    "C2-t12": (
        AblationConfig(fixed_n=32, fixed_t=12),
        "Fixed n=32, extreme pixels t=12 (outside MATLAB range)",
    ),
    # C3-L: L in {30, 50, 60, 70} with adaptive (n*, t*) search active (L=40 is V0)
    "C3-L30": (
        AblationConfig(L=30),
        "Context window L=30 (n <= 30)",
    ),
    "C3-L50": (
        AblationConfig(L=50),
        "Context window L=50 (n <= 40)",
    ),
    "C3-L60": (
        AblationConfig(L=60),
        "Context window L=60 (n <= 40)",
    ),
    "C3-L70": (
        AblationConfig(L=70),
        "Context window L=70 (n <= 40)",
    ),
    # E1: fixed pairs without search vs adaptive search (V0)
    "E1-16-4": (
        AblationConfig(fixed_n=16, fixed_t=4),
        "Fixed pair (n=16, t=4), no search",
    ),
    "E1-24-6": (
        AblationConfig(fixed_n=24, fixed_t=6),
        "Fixed pair (n=24, t=6), no search",
    ),
    "E1-32-6": (
        AblationConfig(fixed_n=32, fixed_t=6),
        "Fixed pair (n=32, t=6), no search",
    ),
    "E1-32-8": (
        AblationConfig(fixed_n=32, fixed_t=8),
        "Fixed pair (n=32, t=8), no search",
    ),
    "E1-40-8": (
        AblationConfig(fixed_n=40, fixed_t=8),
        "Fixed pair (n=40, t=8), no search",
    ),
    # F1: t_max=12 with adaptive search (Eq. 19 / D-07 test)
    "F1": (
        AblationConfig(t_max=12),
        "Adaptive search with t_max=12 (Eq. 19 / D-07 test)",
    ),
}

# Optional Variants
OPTIONAL_VARIANTS: Dict[str, Tuple[AblationConfig, str]] = {
    "A0": (
        AblationConfig(predictor_mode="average"),
        "8-neighbor average predictor: pred = round(mean(P1..P8)) (paper 'No improvement')",
    ),
    "A3": (
        AblationConfig(alpha_formula="paper"),
        "Paper Eq. 10 alpha formula: alpha = Gavg/(Gavg+Gmin+eps), eps=1 (paper fusion)",
    ),
}

ALL_VARIANTS: Dict[str, Tuple[AblationConfig, str]] = {
    **TIER1_VARIANTS,
    **TIER2_VARIANTS,
    **OPTIONAL_VARIANTS,
}

VARIANT_GROUPS: Dict[str, List[str]] = {
    "tier1": list(TIER1_VARIANTS.keys()),
    "tier2": list(TIER2_VARIANTS.keys()),
    "optional": list(OPTIONAL_VARIANTS.keys()),
    "C1-n": ["C1-n8", "C1-n16", "C1-n24", "C1-n32", "C1-n40"],
    "C2-t": ["C2-t2", "C2-t4", "C2-t6", "C2-t8", "C2-t10", "C2-t12"],
    "C3-L": ["C3-L30", "C3-L50", "C3-L60", "C3-L70"],
    "E1": ["E1-16-4", "E1-24-6", "E1-32-6", "E1-32-8", "E1-40-8"],
    "F1": ["F1"],
}

CSV_FIELDNAMES = [
    "variant",
    "image",
    "payload_target",
    "capacity",
    "PSNR",
    "SSIM",
    "n_star",
    "t_star",
    "map_id_per_layer",
    "n_star_per_layer",
    "t_star_per_layer",
    "L",
    "fixed_n",
    "fixed_t",
    "N_total_L1",
    "Ne_L1",
    "EPER_L1",
    "time_embed",
    "time_extract",
    "EER",
    "identical",
]


def load_golden_messages(golden_dir: Path) -> Dict[Tuple[int, int], List[np.ndarray]]:
    """Load exact MATLAB rng(0) bitstreams for 5 images x 2 payloads."""
    mat_path = golden_dir / "golden_rng_msgs.mat"
    if not mat_path.exists():
        print(f"Warning: {mat_path} not found. Fallback bitstreams will be generated.")
        return {}
    data = scipy.io.loadmat(mat_path)
    cell_arr = data["msgs_test_multi"]
    msgs = {}
    for i in range(5):
        for p_idx in range(2):
            msgs[(i, p_idx)] = [cell_arr[i, p_idx, lvl].reshape(-1) for lvl in range(4)]
    return msgs


def get_message_for_run(
    golden_msgs: Dict[Tuple[int, int], List[np.ndarray]],
    img_name: str,
    payload: int,
    images_list: Sequence[str],
    payloads_list: Sequence[int],
) -> List[np.ndarray]:
    """Return deterministic secret bits (from golden_rng_msgs if available, else reproducible fallback)."""
    try:
        i_idx = images_list.index(img_name)
    except ValueError:
        i_idx = -1

    try:
        p_idx = payloads_list.index(payload)
    except ValueError:
        p_idx = -1

    if (i_idx, p_idx) in golden_msgs:
        return golden_msgs[(i_idx, p_idx)]

    # Fallback: deterministic seed per (image, payload) so all variants get identical bits
    seed = (hash(img_name) ^ int(payload)) & 0xFFFFFFFF
    rng = np.random.default_rng(seed)
    pylod = int(np.ceil(payload / 4.0))
    return [
        rng.integers(0, 2, size=pylod + 2, dtype=np.int64).astype(np.float64)
        for _ in range(4)
    ]


def run_single_experiment(
    img_path: Path,
    payload: int,
    config: AblationConfig,
    msg_arg: List[np.ndarray],
    variant_id: str,
    use_numba: bool = True,
) -> Dict[str, Any]:
    """Embed, extract, and collect all metrics for one (variant, image, payload)."""
    I = imread_double(img_path)
    t0_embed = time.perf_counter()
    perf, stego, side = embed_data(I, payload, msg=msg_arg, use_numba=use_numba, config=config)
    time_embed = time.perf_counter() - t0_embed

    capacity = int(perf[0, 0])
    ssim_val = float(perf[1, 0])
    psnr_val = float(perf[2, 0])
    n_star = int(perf[3, 0])
    t_star = int(side.layer[0].BTP) if side.layer else 0
    map_ids = ";".join(str(lyr.mapID) for lyr in side.layer)
    n_star_layers = ";".join(str(lyr.BN) for lyr in side.layer)
    t_star_layers = ";".join(str(lyr.BTP) for lyr in side.layer)

    cfg_obj = resolve_config(config)
    L_val = int(side.LL)
    fixed_n_val = "" if cfg_obj.fixed_n is None else str(cfg_obj.fixed_n)
    fixed_t_val = "" if cfg_obj.fixed_t is None else str(cfg_obj.fixed_t)

    # Layer 1 diagnostics
    n_tot_l1 = side.stats.get("N_total_L1", "")
    ne_l1 = side.stats.get("Ne_L1", "")
    if isinstance(n_tot_l1, int) and n_tot_l1 > 0 and isinstance(ne_l1, int):
        eper_l1 = f"{ne_l1 / n_tot_l1:.6f}"
    else:
        eper_l1 = ""

    # Extraction and reversibility verification
    t0_extract = time.perf_counter()
    X, bits = extract_data(stego, side, use_numba=use_numba)
    time_extract = time.perf_counter() - t0_extract

    sent_bits = np.concatenate([lyr.bits for lyr in side.layer])
    min_len = min(bits.size, sent_bits.size)
    mismatch = float(np.mean(bits[:min_len] != sent_bits[:min_len])) if min_len > 0 else 0.0
    eer = mismatch + float(abs(bits.size - sent_bits.size))
    identical = bool(np.array_equal(X, I))

    return {
        "variant": variant_id,
        "image": img_path.name,
        "payload_target": payload,
        "capacity": capacity,
        "PSNR": f"{psnr_val:.4f}",
        "SSIM": f"{ssim_val:.6f}",
        "n_star": n_star,
        "t_star": t_star,
        "map_id_per_layer": map_ids,
        "n_star_per_layer": n_star_layers,
        "t_star_per_layer": t_star_layers,
        "L": L_val,
        "fixed_n": fixed_n_val,
        "fixed_t": fixed_t_val,
        "N_total_L1": n_tot_l1,
        "Ne_L1": ne_l1,
        "EPER_L1": eper_l1,
        "time_embed": f"{time_embed:.3f}",
        "time_extract": f"{time_extract:.3f}",
        "EER": f"{eer:.6g}",
        "identical": identical,
    }


def write_variant_csv(csv_path: Path, rows: List[Dict[str, Any]]) -> None:
    csv_path.parent.mkdir(parents=True, exist_ok=True)
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=CSV_FIELDNAMES)
        writer.writeheader()
        for r in rows:
            writer.writerow(r)


def read_variant_csv(csv_path: Path) -> List[Dict[str, Any]]:
    rows = []
    with open(csv_path, "r", newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        for r in reader:
            rows.append(r)
    return rows


def generate_summary(
    results_dir: Path,
    variants: Sequence[str],
    images: Sequence[str],
    payloads: Sequence[int],
) -> None:
    """Generate results/ablation_summary.csv with matched valid-only comparisons."""
    all_data: Dict[str, Dict[Tuple[str, int], Dict[str, Any]]] = {}

    # Ensure V0 and any other existing ablation CSVs are loaded
    target_variants = list(variants)
    if "V0" not in target_variants:
        target_variants.insert(0, "V0")
    for v in ALL_VARIANTS:
        if v not in target_variants and (results_dir / f"ablation_{v}.csv").exists():
            target_variants.append(v)

    for var in target_variants:
        csv_file = results_dir / f"ablation_{var}.csv"
        if not csv_file.exists():
            continue
        rows = read_variant_csv(csv_file)
        all_data[var] = {}
        for r in rows:
            all_data[var][(r["image"], int(r["payload_target"]))] = r

    if "V0" not in all_data:
        print("Warning: V0 not found, cannot compute summary deltas.")
        return

    v0_data = all_data["V0"]
    summary_rows = []

    # Define payload sections: separate per-payload, then combined
    sections = []
    for p in payloads:
        sections.append((str(p), [p]))
    if len(payloads) > 1:
        sections.append(("all", list(payloads)))

    for section_label, sec_payloads in sections:
        header_title = f"Payload: {section_label} bits" if section_label != "all" else "Combined (All Payloads)"
        print("\n" + "=" * 120)
        print(f"=== {header_title} ===")
        print(
            f"{'Variant':<10} {'Valid':>5} {'Gagal':>5} {'PSNR ± std (dB)':>17} {'ΔPSNR ± std':>16} "
            f"{'SSIM':>9} {'ΔSSIM':>9} {'EPER_L1':>9} {'Time(s)':>8} {'EER':>6} {'Identik':>8}"
        )
        print("-" * 120)

        for var in target_variants:
            if var not in all_data:
                continue
            var_dict = all_data[var]

            psnr_list, ssim_list, eper_list, time_list = [], [], [], []
            matched_v0_psnr, matched_v0_ssim = [], []
            n_valid = 0
            n_gagal = 0
            all_identical = True
            max_eer = 0.0

            for key in [(img, p) for img in images for p in sec_payloads]:
                if key not in var_dict or key not in v0_data:
                    continue
                r = var_dict[key]
                r0 = v0_data[key]
                cap = int(r["capacity"])

                if cap > 0:
                    n_valid += 1
                    p_val = float(r["PSNR"])
                    p0_val = float(r0["PSNR"])
                    s_val = float(r["SSIM"])
                    s0_val = float(r0["SSIM"])
                    t_val = float(r["time_embed"]) + float(r["time_extract"])

                    psnr_list.append(p_val)
                    matched_v0_psnr.append(p0_val)
                    ssim_list.append(s_val)
                    matched_v0_ssim.append(s0_val)
                    time_list.append(t_val)

                    if r["EPER_L1"]:
                        eper_list.append(float(r["EPER_L1"]))

                    eer_val = float(r["EER"])
                    if eer_val > max_eer:
                        max_eer = eer_val
                    if str(r["identical"]).lower() != "true":
                        all_identical = False
                else:
                    n_gagal += 1

            if n_valid > 0:
                mean_psnr = float(np.mean(psnr_list))
                std_psnr = float(np.std(psnr_list, ddof=1)) if len(psnr_list) > 1 else 0.0
                d_arr = np.array(psnr_list) - np.array(matched_v0_psnr)
                mean_d_psnr = float(np.mean(d_arr))
                std_d_psnr = float(np.std(d_arr, ddof=1)) if len(d_arr) > 1 else 0.0
                mean_ssim = float(np.mean(ssim_list))
                mean_d_ssim = float(np.mean(np.array(ssim_list) - np.array(matched_v0_ssim)))
                mean_eper = float(np.mean(eper_list)) if eper_list else float("nan")
                mean_time = float(np.mean(time_list))
            else:
                mean_psnr = float("nan")
                std_psnr = float("nan")
                mean_d_psnr = float("nan")
                std_d_psnr = float("nan")
                mean_ssim = float("nan")
                mean_d_ssim = float("nan")
                mean_eper = float("nan")
                mean_time = float("nan")

            desc = ALL_VARIANTS.get(var, (None, var))[1]
            summary_rows.append({
                "variant": var,
                "payload": section_label,
                "description": desc,
                "n_valid": n_valid,
                "n_gagal": n_gagal,
                "mean_PSNR": f"{mean_psnr:.3f}" if not np.isnan(mean_psnr) else "N/A",
                "std_PSNR": f"{std_psnr:.3f}" if not np.isnan(std_psnr) else "N/A",
                "delta_PSNR_vs_V0": f"{mean_d_psnr:+.3f}" if not np.isnan(mean_d_psnr) else "N/A",
                "std_delta_PSNR": f"{std_d_psnr:.3f}" if not np.isnan(std_d_psnr) else "N/A",
                "mean_SSIM": f"{mean_ssim:.5f}" if not np.isnan(mean_ssim) else "N/A",
                "delta_SSIM_vs_V0": f"{mean_d_ssim:+.5f}" if not np.isnan(mean_d_ssim) else "N/A",
                "mean_EPER_L1": f"{mean_eper:.5f}" if not np.isnan(mean_eper) else "N/A",
                "mean_total_time": f"{mean_time:.2f}" if not np.isnan(mean_time) else "N/A",
                "max_EER": f"{max_eer:g}",
                "all_identical": all_identical if n_valid > 0 else False,
            })

            psnr_str = f"{mean_psnr:.3f}±{std_psnr:.2f}" if not np.isnan(mean_psnr) else "N/A"
            d_psnr_str = f"{mean_d_psnr:+.3f}±{std_d_psnr:.2f}" if not np.isnan(mean_d_psnr) else "N/A"
            ssim_str = f"{mean_ssim:>9.5f}" if not np.isnan(mean_ssim) else f"{'N/A':>9}"
            d_ssim_str = f"{mean_d_ssim:>+9.5f}" if not np.isnan(mean_d_ssim) else f"{'N/A':>9}"
            eper_str = f"{mean_eper:>9.5f}" if not np.isnan(mean_eper) else f"{'N/A':>9}"
            time_str = f"{mean_time:>8.2f}" if not np.isnan(mean_time) else f"{'N/A':>8}"
            eer_str = f"{max_eer:>6g}"
            ident_str = f"{str(all_identical):>8}" if n_valid > 0 else f"{'N/A':>8}"

            print(
                f"{var:<10} {n_valid:>5} {n_gagal:>5} {psnr_str:>17} {d_psnr_str:>16} {ssim_str} "
                f"{d_ssim_str} {eper_str} {time_str} {eer_str} {ident_str}"
            )

        print("=" * 120)

    summary_csv = results_dir / "ablation_summary.csv"
    try:
        with open(summary_csv, "w", newline="", encoding="utf-8") as f:
            fieldnames = [
                "variant",
                "payload",
                "description",
                "n_valid",
                "n_gagal",
                "mean_PSNR",
                "std_PSNR",
                "delta_PSNR_vs_V0",
                "std_delta_PSNR",
                "mean_SSIM",
                "delta_SSIM_vs_V0",
                "mean_EPER_L1",
                "mean_total_time",
                "max_EER",
                "all_identical",
            ]
            writer = csv.DictWriter(f, fieldnames=fieldnames)
            writer.writeheader()
            for sr in summary_rows:
                writer.writerow(sr)
        print(f"Summary written to: {summary_csv}")
    except PermissionError:
        print(f"\nWarning: Could not overwrite '{summary_csv}' (file might be open in Excel/another program). Summary was printed above.")


def main() -> None:
    parser = argparse.ArgumentParser(description="Run MAF-PPVO Ablation Study (Tier 1 & Tier 2).")
    parser.add_argument(
        "--variants",
        default="tier1",
        help="Comma-separated list of variant IDs or group names (e.g. 'tier1', 'C1-n', 'V0,C1-n8').",
    )
    parser.add_argument(
        "--images",
        default="Airplane.bmp,Baboon.bmp,Barbara.bmp,Boat.bmp,Peppers.bmp",
        help="Comma-separated image filenames.",
    )
    parser.add_argument(
        "--payloads",
        default="10000,20000",
        help="Comma-separated target payloads in bits.",
    )
    parser.add_argument(
        "--out",
        default="results",
        help="Output directory for CSVs.",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="Force re-running variants even if output CSV exists.",
    )
    parser.add_argument(
        "--no-numba",
        action="store_true",
        help="Disable Numba kernels (use pure NumPy loops).",
    )
    args = parser.parse_args()

    variant_keys = [v.strip() for v in args.variants.split(",") if v.strip()]
    expanded_variants: List[str] = []
    for v in variant_keys:
        if v in VARIANT_GROUPS:
            for sub_v in VARIANT_GROUPS[v]:
                if sub_v not in expanded_variants:
                    expanded_variants.append(sub_v)
        elif v in ALL_VARIANTS:
            if v not in expanded_variants:
                expanded_variants.append(v)
        else:
            v_alt = v.replace("_", "-")
            if v_alt in VARIANT_GROUPS:
                for sub_v in VARIANT_GROUPS[v_alt]:
                    if sub_v not in expanded_variants:
                        expanded_variants.append(sub_v)
            elif v_alt in ALL_VARIANTS:
                if v_alt not in expanded_variants:
                    expanded_variants.append(v_alt)
            else:
                print(f"Error: Unknown variant or group '{v}'. Available: {list(ALL_VARIANTS.keys()) + list(VARIANT_GROUPS.keys())}")
                sys.exit(1)

    images = [img.strip() for img in args.images.split(",") if img.strip()]
    payloads = [int(p.strip()) for p in args.payloads.split(",") if p.strip()]
    out_dir = Path(args.out)
    out_dir.mkdir(parents=True, exist_ok=True)
    use_numba = not args.no_numba

    golden_msgs = load_golden_messages(ROOT_DIR / "tests" / "golden")
    ref_images = list(DEFAULT_IMAGES)
    ref_payloads = [10000, 20000]

    print(f"=== Starting Ablation Study ===")
    print(f"Requested: {variant_keys}")
    print(f"Expanded variants: {expanded_variants}")
    print(f"Images: {images}")
    print(f"Payloads: {payloads}")
    print(f"Acceleration: {'Numba' if use_numba else 'Pure Python'}")
    print(f"Output directory: {out_dir}")

    for var in expanded_variants:
        csv_path = out_dir / f"ablation_{var}.csv"
        if csv_path.exists() and not args.force:
            print(f"[{var}] CSV already exists at {csv_path}, skipping (use --force to rerun).")
            continue

        cfg, desc = ALL_VARIANTS[var]
        print(f"\n--- Running Variant {var}: {desc} ---")
        rows = []
        for img_name in images:
            img_path = DEFAULT_CODE_DIR / img_name
            for p in payloads:
                msg_arg = get_message_for_run(golden_msgs, img_name, p, ref_images, ref_payloads)
                res = run_single_experiment(
                    img_path=img_path,
                    payload=p,
                    config=cfg,
                    msg_arg=msg_arg,
                    variant_id=var,
                    use_numba=use_numba,
                )
                print(
                    f"  {var} | {img_name:<12} | {p:>5}b | cap={res['capacity']} | "
                    f"PSNR={res['PSNR']} dB | SSIM={res['SSIM']} | n*={res['n_star']} | "
                    f"t*={res['t_star']} | EER={res['EER']} | identical={res['identical']}"
                )
                rows.append(res)

        write_variant_csv(csv_path, rows)
        print(f"Saved: {csv_path}")

    # Generate summary after all requested variants have been processed
    generate_summary(out_dir, expanded_variants, images, payloads)


if __name__ == "__main__":
    main()
