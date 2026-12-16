#!/usr/bin/env python3
"""Unify and analyze H1 and Protocol Lambda results across all 3 datasets (32 images, 1,920 runs)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple
import numpy as np
from PIL import Image
import scipy.stats as stats

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

BASELINE_LAMBDA = "(0.40;0.40;0.20)"
RULE_B_LAMBDA = "(0.40;0.20;0.40)"
SIDE_INFO_4BIT_EXTRAP_DB = 0.004

LAMBDAS_10 = [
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

DATASETS = [
    {
        "name": "usc_sipi_5",
        "image_dir": ROOT_DIR / "data" / "standard5",
        "images": ["Airplane.bmp", "Baboon.bmp", "Barbara.bmp", "Boat.bmp", "Peppers.bmp"],
        "color_mode": "grayscale_8bit_bmp",
        "h1_dir": ROOT_DIR / "results" / "proposed",
        "lambda_csv": ROOT_DIR / "results" / "proposed" / "lambda_experiments.csv",
        "lambda_star_json": ROOT_DIR / "results" / "proposed" / "lambda_star_selection.json",
    },
    {
        "name": "usc_sipi_confirm_3",
        "image_dir": ROOT_DIR / "data" / "confirm",
        "images": ["5.2.08.bmp", "5.2.09.bmp", "5.2.10.bmp"],
        "color_mode": "grayscale_8bit_bmp_from_tiff",
        "h1_dir": ROOT_DIR / "results" / "confirm" / "h1",
        "lambda_csv": ROOT_DIR / "results" / "confirm" / "confirm_lambda_all.csv",
        "lambda_star_json": ROOT_DIR / "results" / "confirm" / "lambda_star_confirm.json",
    },
    {
        "name": "kodak_24",
        "image_dir": ROOT_DIR / "data" / "kodak",
        "images": [f"kodim{i:02d}.png" for i in range(1, 25)],
        "color_mode": "rgb_24bit_png_to_gray_matlab",
        "h1_dir": ROOT_DIR / "results" / "kodak" / "h1",
        "lambda_csv": ROOT_DIR / "results" / "kodak" / "lambda" / "kodak_lambda_all.csv",
        "lambda_star_json": ROOT_DIR / "results" / "kodak" / "lambda" / "lambda_star_kodak.json",
    },
]


def get_image_dims(img_path: Path) -> Tuple[int, int]:
    with Image.open(img_path) as im:
        w, h = im.size
    return w, h


def safe_paired_tests(deltas: np.ndarray) -> Dict[str, Any]:
    n = int(len(deltas))
    mean_v = float(np.mean(deltas)) if n > 0 else 0.0
    std_v = float(np.std(deltas, ddof=1)) if n > 1 else 0.0
    med_v = float(np.median(deltas)) if n > 0 else 0.0
    non_zero = deltas[np.abs(deltas) > 1e-12]
    n_nz = int(len(non_zero))
    n_pos = int(np.sum(deltas > 1e-12))
    n_neg = int(np.sum(deltas < -1e-12))
    n_tie = n - n_pos - n_neg

    if n_nz > 0:
        p_sign = float(stats.binomtest(n_pos, n_nz, p=0.5, alternative="two-sided").pvalue)
        w_stat, p_wilcoxon = stats.wilcoxon(non_zero, alternative="two-sided")
        w_stat = float(w_stat)
        p_wilcoxon = float(p_wilcoxon)
    else:
        p_sign = 1.0
        w_stat = 0.0
        p_wilcoxon = 1.0

    if n > 1 and std_v > 1e-15:
        t_stat, p_ttest = stats.ttest_1samp(deltas, 0.0)
        t_stat = float(t_stat)
        p_ttest = float(p_ttest)
    else:
        t_stat = 0.0
        p_ttest = 1.0

    return {
        "n": n,
        "mean": mean_v,
        "std": std_v,
        "median": med_v,
        "n_pos": n_pos,
        "n_neg": n_neg,
        "n_tie": n_tie,
        "t_stat": t_stat,
        "p_ttest": p_ttest,
        "w_stat": w_stat,
        "p_wilcoxon": p_wilcoxon,
        "p_sign": p_sign,
    }


def write_dict_csv(path: Path, fieldnames: List[str], rows: List[Dict[str, Any]]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)


def main() -> None:
    out_dir = ROOT_DIR / "results" / "unified"
    out_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load image metadata
    meta_map: Dict[Tuple[str, str], Dict[str, Any]] = {}
    for ds in DATASETS:
        for img in ds["images"]:
            w, h = get_image_dims(ds["image_dir"] / img)
            meta_map[(ds["name"], img)] = {
                "dataset": ds["name"],
                "color_mode": ds["color_mode"],
                "width": w,
                "height": h,
                "pixels": w * h,
            }

    # 2. Merge H1 CSVs
    h1_rows: List[Dict[str, Any]] = []
    h1_by_key: Dict[Tuple[str, str, str, int, int], Dict[str, Any]] = {}
    h1_base_cols = [
        "method", "image", "payload_target", "seed", "msg_hash", "capacity",
        "PSNR", "SSIM", "n_star_per_layer", "t_star_per_layer", "EPER_L1",
        "side_info_bits", "time_search", "time_embed_total", "time_extract",
        "EER", "identical",
    ]
    for ds in DATASETS:
        ds_name = ds["name"]
        for method in ("V0", "H1a", "H1b"):
            for seed in range(5):
                p = ds["h1_dir"] / f"{method}_seed{seed}.csv"
                if not p.exists():
                    raise FileNotFoundError(f"Missing H1 CSV: {p}")
                with open(p, "r", newline="", encoding="utf-8") as f:
                    for r in csv.DictReader(f):
                        meta = meta_map[(ds_name, r["image"])]
                        payload_target = int(r["payload_target"])
                        bpp_target = payload_target / float(meta["pixels"])
                        unified_row = {
                            "dataset": ds_name,
                            "color_mode": meta["color_mode"],
                            "width": meta["width"],
                            "height": meta["height"],
                            "pixels": meta["pixels"],
                            "bpp_target": f"{bpp_target:.6f}",
                        }
                        for col in h1_base_cols:
                            unified_row[col] = r[col]
                        h1_rows.append(unified_row)
                        key = (ds_name, r["method"], r["image"], payload_target, int(r["seed"]))
                        h1_by_key[key] = unified_row

    h1_fieldnames = ["dataset", "color_mode", "width", "height", "pixels", "bpp_target"] + h1_base_cols
    write_dict_csv(out_dir / "h1_all_datasets.csv", h1_fieldnames, h1_rows)

    # 3. Merge Lambda CSVs and selections
    lambda_rows: List[Dict[str, Any]] = []
    lam_by_key: Dict[Tuple[str, str, str, int], Dict[str, Any]] = {}
    star_by_img: Dict[Tuple[str, str], Dict[str, Any]] = {}
    lam_base_cols = [
        "lambda", "citra", "seed", "PSNR", "SSIM", "n_star", "t_star",
        "kapasitas", "msg_hash", "waktu",
    ]
    for ds in DATASETS:
        ds_name = ds["name"]
        if not ds["lambda_csv"].exists():
            raise FileNotFoundError(f"Missing Lambda CSV: {ds['lambda_csv']}")
        if not ds["lambda_star_json"].exists():
            raise FileNotFoundError(f"Missing Lambda star JSON: {ds['lambda_star_json']}")

        with open(ds["lambda_star_json"], "r", encoding="utf-8") as f:
            sel = json.load(f)
        for img, info in sel.items():
            star_by_img[(ds_name, img)] = info

        with open(ds["lambda_csv"], "r", newline="", encoding="utf-8") as f:
            for r in csv.DictReader(f):
                meta = meta_map[(ds_name, r["citra"])]
                bpp_target = 10000.0 / float(meta["pixels"])
                unified_row = {
                    "dataset": ds_name,
                    "color_mode": meta["color_mode"],
                    "width": meta["width"],
                    "height": meta["height"],
                    "pixels": meta["pixels"],
                    "bpp_target": f"{bpp_target:.6f}",
                }
                for col in lam_base_cols:
                    unified_row[col] = r[col]
                lambda_rows.append(unified_row)
                key = (ds_name, r["citra"], r["lambda"], int(r["seed"]))
                lam_by_key[key] = unified_row

    lam_fieldnames = ["dataset", "color_mode", "width", "height", "pixels", "bpp_target"] + lam_base_cols
    write_dict_csv(out_dir / "lambda_all_datasets.csv", lam_fieldnames, lambda_rows)

    # 4. Integrity Audits
    print("=== INTEGRITY AUDITS ACROSS ALL 3 DATASETS (32 IMAGES, 1,920 RUNS) ===")
    assert len(h1_rows) == 960, f"Expected 960 H1 rows, got {len(h1_rows)}"
    assert len(lambda_rows) == 960, f"Expected 960 Lambda rows, got {len(lambda_rows)}"
    print(f"[PASS] Row counts: H1={len(h1_rows)}/960, Lambda={len(lambda_rows)}/960")

    # Audit H1 msg_hash match across V0, H1a, H1b
    h1_hash_ok = 0
    h1_hash_tot = 0
    h1_cap_fail = []
    h1_rev_fail = []
    for ds in DATASETS:
        ds_name = ds["name"]
        for img in ds["images"]:
            for pay in (10000, 20000):
                for seed in range(5):
                    h1_hash_tot += 1
                    r_v0 = h1_by_key[(ds_name, "V0", img, pay, seed)]
                    r_ha = h1_by_key[(ds_name, "H1a", img, pay, seed)]
                    r_hb = h1_by_key[(ds_name, "H1b", img, pay, seed)]
                    if r_v0["msg_hash"] == r_ha["msg_hash"] == r_hb["msg_hash"]:
                        h1_hash_ok += 1
                    for m_name, rr in (("V0", r_v0), ("H1a", r_ha), ("H1b", r_hb)):
                        if int(rr["capacity"]) < pay - 4:
                            h1_cap_fail.append((ds_name, m_name, img, pay, seed, rr["capacity"]))
                        if rr["identical"] != "True" or float(rr["EER"]) != 0.0:
                            h1_rev_fail.append((ds_name, m_name, img, pay, seed, rr["EER"], rr["identical"]))

    print(f"[{'PASS' if h1_hash_ok == h1_hash_tot else 'FAIL'}] H1 msg_hash match (V0=H1a=H1b): {h1_hash_ok}/{h1_hash_tot}")
    print(f"[{'PASS' if not h1_cap_fail else 'WARN'}] H1 capacity valid (>= payload-4): {960 - len(h1_cap_fail)}/960 (failures={len(h1_cap_fail)})")
    if h1_cap_fail:
        print("   Capacity failures (first 10):", h1_cap_fail[:10])
    print(f"[{'PASS' if not h1_rev_fail else 'FAIL'}] H1 lossless recovery (EER=0 & identical=True): {960 - len(h1_rev_fail)}/960 (failures={len(h1_rev_fail)})")
    if h1_rev_fail:
        print("   Reversibility failures (first 10):", h1_rev_fail[:10])

    # Audit Lambda msg_hash match & capacity
    lam_hash_ok = 0
    lam_hash_tot = 0
    lam_cap_fail = []
    cross_ok = 0
    cross_tot = 0
    cross_mismatches = []
    for ds in DATASETS:
        ds_name = ds["name"]
        for img in ds["images"]:
            for seed in range(3):
                lam_hash_tot += 1
                hashes = {lam_by_key[(ds_name, img, lam, seed)]["msg_hash"] for lam in LAMBDAS_10}
                if len(hashes) == 1:
                    lam_hash_ok += 1
                for lam in LAMBDAS_10:
                    cap_v = int(lam_by_key[(ds_name, img, lam, seed)]["kapasitas"])
                    if cap_v < 9996:
                        lam_cap_fail.append((ds_name, img, lam, seed, cap_v))

                # Cross-check Baseline A (0.40;0.40;0.20) vs H1 V0 10000
                cross_tot += 1
                r_base = lam_by_key[(ds_name, img, BASELINE_LAMBDA, seed)]
                r_v0 = h1_by_key[(ds_name, "V0", img, 10000, seed)]
                if r_base["msg_hash"] == r_v0["msg_hash"] and abs(float(r_base["PSNR"]) - float(r_v0["PSNR"])) <= 1e-4:
                    cross_ok += 1
                else:
                    cross_mismatches.append((ds_name, img, seed, r_base["PSNR"], r_v0["PSNR"], r_base["msg_hash"][:8], r_v0["msg_hash"][:8]))

    print(f"[{'PASS' if lam_hash_ok == lam_hash_tot else 'FAIL'}] Lambda msg_hash consistency across 10 weights: {lam_hash_ok}/{lam_hash_tot}")
    print(f"[{'PASS' if not lam_cap_fail else 'WARN'}] Lambda capacity valid (>= 9996): {960 - len(lam_cap_fail)}/960 (failures={len(lam_cap_fail)})")
    print(f"[{'PASS' if cross_ok == cross_tot else 'FAIL'}] Cross-protocol match (Lambda Baseline A vs H1 V0 10k): {cross_ok}/{cross_tot}")
    if cross_mismatches:
        print("   Cross mismatches:", cross_mismatches[:10])

    # 5. Unified H1 Summary Table (by dataset scope and payload)
    scopes = [
        ("usc_sipi_5", ["usc_sipi_5"]),
        ("usc_sipi_confirm_3", ["usc_sipi_confirm_3"]),
        ("kodak_24", ["kodak_24"]),
        ("OUT_OF_SAMPLE_27", ["usc_sipi_confirm_3", "kodak_24"]),
        ("ALL_32", ["usc_sipi_5", "usc_sipi_confirm_3", "kodak_24"]),
    ]

    h1_summary_rows: List[Dict[str, Any]] = []
    print("\n=== UNIFIED H1 SUMMARY BY DATASET ===")
    for scope_name, ds_list in scopes:
        imgs_in_scope = [(ds["name"], img) for ds in DATASETS if ds["name"] in ds_list for img in ds["images"]]
        for pay_label, pay_list in [("10000", [10000]), ("20000", [20000]), ("COMBINED", [10000, 20000])]:
            v0_vals, ha_vals, hb_vals = [], [], []
            v0_ssim, ha_ssim, hb_ssim = [], [], []
            d_ha_v0_cases, d_hb_v0_cases, d_hb_ha_cases = [], [], []
            d_ha_v0_cells, d_hb_v0_cells = [], []

            for ds_n, img in imgs_in_scope:
                for p in pay_list:
                    cell_ha, cell_hb = [], []
                    for s in range(5):
                        rv = h1_by_key[(ds_n, "V0", img, p, s)]
                        ra = h1_by_key[(ds_n, "H1a", img, p, s)]
                        rb = h1_by_key[(ds_n, "H1b", img, p, s)]
                        pv, pa, pb = float(rv["PSNR"]), float(ra["PSNR"]), float(rb["PSNR"])
                        v0_vals.append(pv)
                        ha_vals.append(pa)
                        hb_vals.append(pb)
                        v0_ssim.append(float(rv["SSIM"]))
                        ha_ssim.append(float(ra["SSIM"]))
                        hb_ssim.append(float(rb["SSIM"]))
                        d_ha_v0_cases.append(pa - pv)
                        d_hb_v0_cases.append(pb - pv)
                        d_hb_ha_cases.append(pb - pa)
                        cell_ha.append(pa - pv)
                        cell_hb.append(pb - pv)
                    d_ha_v0_cells.append(float(np.mean(cell_ha)))
                    d_hb_v0_cells.append(float(np.mean(cell_hb)))

            st_ha_case = safe_paired_tests(np.array(d_ha_v0_cases))
            st_hb_case = safe_paired_tests(np.array(d_hb_v0_cases))
            st_ba_case = safe_paired_tests(np.array(d_hb_ha_cases))
            st_ha_cell = safe_paired_tests(np.array(d_ha_v0_cells))
            st_hb_cell = safe_paired_tests(np.array(d_hb_v0_cells))

            row_out = {
                "scope": scope_name,
                "payload": pay_label,
                "n_images": len(imgs_in_scope),
                "n_cells": len(d_ha_v0_cells),
                "n_cases": len(d_ha_v0_cases),
                "v0_psnr_mean": f"{np.mean(v0_vals):.4f}",
                "h1a_psnr_mean": f"{np.mean(ha_vals):.4f}",
                "h1b_psnr_mean": f"{np.mean(hb_vals):.4f}",
                "v0_ssim_mean": f"{np.mean(v0_ssim):.6f}",
                "h1a_ssim_mean": f"{np.mean(ha_ssim):.6f}",
                "h1b_ssim_mean": f"{np.mean(hb_ssim):.6f}",
                "delta_h1a_v0_mean": f"{st_ha_case['mean']:+.4f}",
                "delta_h1a_v0_std": f"{st_ha_case['std']:.4f}",
                "delta_h1a_v0_win_loss_tie_cases": f"{st_ha_case['n_pos']}/{st_ha_case['n_neg']}/{st_ha_case['n_tie']}",
                "delta_h1a_v0_win_loss_tie_cells": f"{st_ha_cell['n_pos']}/{st_ha_cell['n_neg']}/{st_ha_cell['n_tie']}",
                "h1a_v0_p_wilcoxon_cells": f"{st_ha_cell['p_wilcoxon']:.4e}",
                "h1a_v0_p_ttest_cells": f"{st_ha_cell['p_ttest']:.4e}",
                "delta_h1b_v0_mean": f"{st_hb_case['mean']:+.4f}",
                "delta_h1b_v0_std": f"{st_hb_case['std']:.4f}",
                "delta_h1b_v0_win_loss_tie_cases": f"{st_hb_case['n_pos']}/{st_hb_case['n_neg']}/{st_hb_case['n_tie']}",
                "delta_h1b_v0_win_loss_tie_cells": f"{st_hb_cell['n_pos']}/{st_hb_cell['n_neg']}/{st_hb_cell['n_tie']}",
                "h1b_v0_p_wilcoxon_cells": f"{st_hb_cell['p_wilcoxon']:.4e}",
                "h1b_v0_p_ttest_cells": f"{st_hb_cell['p_ttest']:.4e}",
                "delta_h1b_h1a_mean": f"{st_ba_case['mean']:+.4f}",
                "delta_h1b_h1a_std": f"{st_ba_case['std']:.4f}",
            }
            h1_summary_rows.append(row_out)
            print(
                f"{scope_name:18s} | {pay_label:8s} | n={len(d_ha_v0_cases):3d} | "
                f"V0={row_out['v0_psnr_mean']} H1a={row_out['h1a_psnr_mean']} ({row_out['delta_h1a_v0_mean']}) "
                f"H1b={row_out['h1b_psnr_mean']} ({row_out['delta_h1b_v0_mean']}) | "
                f"cells(+/-/0) H1a={row_out['delta_h1a_v0_win_loss_tie_cells']} (p_W={row_out['h1a_v0_p_wilcoxon_cells']}), "
                f"H1b={row_out['delta_h1b_v0_win_loss_tie_cells']} (p_W={row_out['h1b_v0_p_wilcoxon_cells']})"
            )

    h1_sum_fields = list(h1_summary_rows[0].keys())
    write_dict_csv(out_dir / "h1_summary_by_dataset.csv", h1_sum_fields, h1_summary_rows)

    # 5b. Per-Cell (both payloads separate) and Per-Image (averaged across payloads & seeds) H1 Statistics
    h1_unit_rows: List[Dict[str, Any]] = []
    for scope_name, ds_list in scopes:
        imgs_in_scope = [(ds["name"], img) for ds in DATASETS if ds["name"] in ds_list for img in ds["images"]]
        cell_ha, cell_hb, cell_ba = [], [], []
        img_ha, img_hb, img_ba = [], [], []
        for ds_n, img in imgs_in_scope:
            d_ha_img, d_hb_img, d_ba_img = [], [], []
            for p in (10000, 20000):
                d_ha_c, d_hb_c, d_ba_c = [], [], []
                for s in range(5):
                    pv = float(h1_by_key[(ds_n, "V0", img, p, s)]["PSNR"])
                    pa = float(h1_by_key[(ds_n, "H1a", img, p, s)]["PSNR"])
                    pb = float(h1_by_key[(ds_n, "H1b", img, p, s)]["PSNR"])
                    d_ha_c.append(pa - pv)
                    d_hb_c.append(pb - pv)
                    d_ba_c.append(pb - pa)
                    d_ha_img.append(pa - pv)
                    d_hb_img.append(pb - pv)
                    d_ba_img.append(pb - pa)
                cell_ha.append(float(np.mean(d_ha_c)))
                cell_hb.append(float(np.mean(d_hb_c)))
                cell_ba.append(float(np.mean(d_ba_c)))
            img_ha.append(float(np.mean(d_ha_img)))
            img_hb.append(float(np.mean(d_hb_img)))
            img_ba.append(float(np.mean(d_ba_img)))

        for unit_label, vecs in [
            ("CELL", [("H1a-V0", cell_ha), ("H1b-V0", cell_hb), ("H1b-H1a", cell_ba)]),
            ("IMAGE", [("H1a-V0", img_ha), ("H1b-V0", img_hb), ("H1b-H1a", img_ba)]),
        ]:
            for comp_name, arr in vecs:
                st = safe_paired_tests(np.array(arr))
                h1_unit_rows.append({
                    "scope": scope_name,
                    "unit": unit_label,
                    "comparison": comp_name,
                    "n": st["n"],
                    "mean": f"{st['mean']:+.4f}",
                    "std": f"{st['std']:.4f}",
                    "n_pos": st["n_pos"],
                    "n_neg": st["n_neg"],
                    "n_tie": st["n_tie"],
                    "p_sign": f"{st['p_sign']:.4e}",
                    "t_stat": f"{st['t_stat']:+.4f}",
                    "p_ttest": f"{st['p_ttest']:.4e}",
                    "w_stat": f"{st['w_stat']:.1f}",
                    "p_wilcoxon": f"{st['p_wilcoxon']:.4e}",
                })

    write_dict_csv(out_dir / "h1_per_image_stats.csv", list(h1_unit_rows[0].keys()), h1_unit_rows)

    # 6. Unified Lambda Per-Image Rules (32 rows) and Summary by Dataset
    lam_per_img_rows: List[Dict[str, Any]] = []
    for ds in DATASETS:
        ds_name = ds["name"]
        for img in ds["images"]:
            l_star = star_by_img[(ds_name, img)]["lambda_star"]

            def get_p(lam: str, seed: int) -> float:
                return float(lam_by_key[(ds_name, img, lam, seed)]["PSNR"])

            pA0, pB0, pC0 = get_p(BASELINE_LAMBDA, 0), get_p(RULE_B_LAMBDA, 0), get_p(l_star, 0)
            pA12 = 0.5 * (get_p(BASELINE_LAMBDA, 1) + get_p(BASELINE_LAMBDA, 2))
            pB12 = 0.5 * (get_p(RULE_B_LAMBDA, 1) + get_p(RULE_B_LAMBDA, 2))
            pC12 = 0.5 * (get_p(l_star, 1) + get_p(l_star, 2))

            ranks_s12 = sorted(
                [(lam, 0.5 * (get_p(lam, 1) + get_p(lam, 2))) for lam in LAMBDAS_10],
                key=lambda x: x[1],
                reverse=True,
            )
            rank_A_s12 = next(i + 1 for i, (l, _) in enumerate(ranks_s12) if l == BASELINE_LAMBDA)
            argmax_s1 = max(LAMBDAS_10, key=lambda lam: get_p(lam, 1))
            argmax_s2 = max(LAMBDAS_10, key=lambda lam: get_p(lam, 2))

            gain_B_s0 = pB0 - pA0
            gain_C_s0 = pC0 - pA0
            gain_B_s12 = pB12 - pA12
            gain_C_s12 = pC12 - pA12
            diff_CB_s12 = pC12 - pB12
            net_C_s12 = gain_C_s12 - SIDE_INFO_4BIT_EXTRAP_DB

            lam_per_img_rows.append({
                "dataset": ds_name,
                "image": img,
                "lambda_star": l_star,
                "psnr_A_s0": f"{pA0:.4f}",
                "psnr_B_s0": f"{pB0:.4f}",
                "psnr_C_s0": f"{pC0:.4f}",
                "gain_B_s0": f"{gain_B_s0:+.4f}",
                "gain_C_s0": f"{gain_C_s0:+.4f}",
                "psnr_A_s12": f"{pA12:.4f}",
                "psnr_B_s12": f"{pB12:.4f}",
                "psnr_C_s12": f"{pC12:.4f}",
                "gain_B_s12": f"{gain_B_s12:+.4f}",
                "gain_C_s12": f"{gain_C_s12:+.4f}",
                "diff_C_minus_B_s12": f"{diff_CB_s12:+.4f}",
                "net_C_s12_extrap": f"{net_C_s12:+.4f}",
                "rank_A_s12": rank_A_s12,
                "argmax_match_s1": (argmax_s1 == l_star),
                "argmax_match_s2": (argmax_s2 == l_star),
            })

    write_dict_csv(out_dir / "lambda_per_image_rules.csv", list(lam_per_img_rows[0].keys()), lam_per_img_rows)

    lam_summary_rows: List[Dict[str, Any]] = []
    print("\n=== UNIFIED LAMBDA SUMMARY BY DATASET (PAY=10k, RULES A/B/C) ===")
    for scope_name, ds_list in scopes:
        sub = [r for r in lam_per_img_rows if r["dataset"] in ds_list]
        gB0 = np.array([float(r["gain_B_s0"]) for r in sub])
        gC0 = np.array([float(r["gain_C_s0"]) for r in sub])
        gB12 = np.array([float(r["gain_B_s12"]) for r in sub])
        gC12 = np.array([float(r["gain_C_s12"]) for r in sub])
        dCB12 = np.array([float(r["diff_C_minus_B_s12"]) for r in sub])
        netC12 = np.array([float(r["net_C_s12_extrap"]) for r in sub])
        matches = sum(int(bool(r["argmax_match_s1"])) + int(bool(r["argmax_match_s2"])) for r in sub)

        st_B = safe_paired_tests(gB12)
        st_C = safe_paired_tests(gC12)
        st_CB = safe_paired_tests(dCB12)

        srow = {
            "scope": scope_name,
            "n_images": len(sub),
            "mean_gain_B_s0": f"{np.mean(gB0):+.4f}",
            "mean_gain_C_s0": f"{np.mean(gC0):+.4f}",
            "mean_gain_B_s12": f"{st_B['mean']:+.4f}",
            "median_gain_B_s12": f"{st_B['median']:+.4f}",
            "std_gain_B_s12": f"{st_B['std']:.4f}",
            "B_pos_neg_tie": f"{st_B['n_pos']}/{st_B['n_neg']}/{st_B['n_tie']}",
            "B_p_wilcoxon": f"{st_B['p_wilcoxon']:.4e}",
            "B_p_sign": f"{st_B['p_sign']:.4e}",
            "mean_gain_C_s12": f"{st_C['mean']:+.4f}",
            "median_gain_C_s12": f"{st_C['median']:+.4f}",
            "std_gain_C_s12": f"{st_C['std']:.4f}",
            "C_pos_neg_tie": f"{st_C['n_pos']}/{st_C['n_neg']}/{st_C['n_tie']}",
            "C_p_wilcoxon": f"{st_C['p_wilcoxon']:.4e}",
            "mean_diff_C_minus_B_s12": f"{st_CB['mean']:+.4f}",
            "median_diff_C_minus_B_s12": f"{st_CB['median']:+.4f}",
            "CB_pos_neg_tie": f"{st_CB['n_pos']}/{st_CB['n_neg']}/{st_CB['n_tie']}",
            "CB_p_wilcoxon": f"{st_CB['p_wilcoxon']:.4e}",
            "mean_net_C_s12_extrap": f"{np.mean(netC12):+.4f}",
            "argmax_match_count": f"{matches}/{2 * len(sub)}",
        }
        lam_summary_rows.append(srow)
        print(
            f"{scope_name:18s} | n={len(sub):2d} | B_s12={srow['mean_gain_B_s12']} (med={srow['median_gain_B_s12']}, "
            f"+/-/0={srow['B_pos_neg_tie']}, p_W={srow['B_p_wilcoxon']}) | "
            f"C_s12={srow['mean_gain_C_s12']} (net={srow['mean_net_C_s12_extrap']}, "
            f"+/-/0={srow['C_pos_neg_tie']}, p_W={srow['C_p_wilcoxon']}) | "
            f"C-B={srow['mean_diff_C_minus_B_s12']} (med={srow['median_diff_C_minus_B_s12']}, p_W={srow['CB_p_wilcoxon']}) | "
            f"argmax={srow['argmax_match_count']}"
        )

    write_dict_csv(out_dir / "lambda_summary_by_dataset.csv", list(lam_summary_rows[0].keys()), lam_summary_rows)
    print(f"\nAll unified tables saved to {out_dir}")


if __name__ == "__main__":
    main()
