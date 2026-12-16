#!/usr/bin/env python3
"""Analyze the full 3x3 factorial combined matrix (Rule A/B/C x V0/H1a/H1b) over 32 images."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
from typing import Any, Dict, List, Tuple
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from scripts.analyze_unified_datasets import safe_paired_tests, write_dict_csv

COMB_DIR = ROOT_DIR / "results" / "unified_combined"
COMBINED_ALL_CSV = COMB_DIR / "combined_all_datasets.csv"
LAMBDA_20K_SEED0_CSV = COMB_DIR / "lambda_20k_seed0.csv"
LAMBDA_STAR_20K_JSON = COMB_DIR / "lambda_star_20k.json"
LAMBDA_REF_CSV = ROOT_DIR / "results" / "unified" / "lambda_all_datasets.csv"

METHODS_ORDER = [
    "A+V0", "A+H1a", "A+H1b",
    "B+V0", "B+H1a", "B+H1b",
    "C+V0", "C+H1a", "C+H1b",
]


def penalty_model_db(payload: int, extra_bits: int) -> float:
    """Two-point linear penalty model from main.tex Eq. (13)-(14)."""
    if extra_bits <= 0:
        return 0.0
    if payload == 10000:
        # Extrapolate 4b (~-0.004 dB per paper) or use 10k linear line for +18b/+22b
        if extra_bits == 4:
            return -0.0040
        return -0.018806 - 0.00020704 * (extra_bits - 20)
    if payload == 20000:
        if extra_bits == 4:
            # Linear extrapolation from 20k two-point slope (+20b=-0.011770, slope=-0.00072716) or cap at 0
            # Wait: notice +20b slope extrapolated back to x=4 gives -0.011770 - 0.00072716*(-16) = -0.000135 dB
            # Report strictly the Eq. (14) formula value so there is zero ambiguity
            return -0.011770 - 0.00072716 * (extra_bits - 20)
        return -0.011770 - 0.00072716 * (extra_bits - 20)
    raise ValueError(f"Unsupported payload {payload}")


def format_lambda_check(rows: List[Dict[str, Any]]) -> None:
    """Verify full integrity and cross-match against existing unified Lambda/H1 tables."""
    assert len(rows) == 2880, f"Expected 2880 rows (9 methods x 32 imgs x 2 payloads x 5 seeds), got {len(rows)}"

    cap_fails = [r for r in rows if int(r["capacity"]) < int(r["payload_target"]) - 4]
    # Note: when capacity == 0 (unembeddable), embed_data skips embedding so identical is False by design;
    # verify 0 reversibility failures across ALL valid-capacity runs!
    valid_rows = [r for r in rows if int(r["capacity"]) >= int(r["payload_target"]) - 4]
    rev_fail_valid = [r for r in valid_rows if str(r["identical"]) != "True" or float(r["EER"]) != 0.0]
    assert len(rev_fail_valid) == 0, f"Reversibility failures found on valid-capacity runs: {len(rev_fail_valid)}"

    fail_summary: Dict[str, int] = {}
    for r in cap_fails:
        key = f"{r['method']}:{r['image']}:{r['payload_target']}"
        fail_summary[key] = fail_summary.get(key, 0) + 1

    # Verify identical msg_hash across all 9 methods for every (dataset, image, payload, seed)
    by_case: Dict[Tuple[str, str, int, int], List[str]] = {}
    by_key: Dict[Tuple[str, str, str, int, int], Dict[str, Any]] = {}
    for r in rows:
        p = int(r["payload_target"])
        s = int(r["seed"])
        by_case.setdefault((r["dataset"], r["image"], p, s), []).append(r["msg_hash"])
        by_key[(r["method"], r["dataset"], r["image"], p, s)] = r
    assert len(by_case) == 320
    assert all(len(set(v)) == 1 for v in by_case.values()), "msg_hash mismatch across methods"

    # Cross-check B+V0 and C+V0 10k Seeds 1-2 against results/unified/lambda_all_datasets.csv
    star_10k = {}
    for ds, jpath in [
        ("usc_sipi_5", ROOT_DIR / "results" / "proposed" / "lambda_star_selection.json"),
        ("usc_sipi_confirm_3", ROOT_DIR / "results" / "confirm" / "lambda_star_confirm.json"),
        ("kodak_24", ROOT_DIR / "results" / "kodak" / "lambda" / "lambda_star_kodak.json"),
    ]:
        for img, info in json.loads(jpath.read_text(encoding="utf-8")).items():
            star_10k[(ds, img)] = info["lambda_star"]

    lam_ref: Dict[Tuple[str, str, str, int], float] = {}
    with open(LAMBDA_REF_CSV, "r", encoding="utf-8") as f:
        for r in csv.DictReader(f):
            lam_ref[(r["dataset"], r["citra"], r["lambda"], int(r["seed"]))] = float(r["PSNR"])

    match_b = match_c = 0
    for (ds, img), l_star in star_10k.items():
        for s in (1, 2):
            psnr_bv0 = float(by_key[("B+V0", ds, img, 10000, s)]["PSNR"])
            psnr_ref_b = lam_ref[(ds, img, "(0.40;0.20;0.40)", s)]
            assert abs(psnr_bv0 - psnr_ref_b) <= 1e-4, f"B+V0 mismatch {(ds, img, s)}: {psnr_bv0} vs {psnr_ref_b}"
            match_b += 1

            psnr_cv0 = float(by_key[("C+V0", ds, img, 10000, s)]["PSNR"])
            psnr_ref_c = lam_ref[(ds, img, l_star, s)]
            assert abs(psnr_cv0 - psnr_ref_c) <= 1e-4, f"C+V0 mismatch {(ds, img, s)}: {psnr_cv0} vs {psnr_ref_c}"
            match_c += 1

    print(
        f"[AUDIT PASS] rows=2880 | valid_rows={len(valid_rows)} | rev_fail_valid=0 | "
        f"cap_fails={fail_summary} | msg_hash=320/320 | "
        f"B+V0 vs LambdaRef={match_b}/64 | C+V0 vs LambdaRef={match_c}/64"
    )


def summarize_pair(
    by_key: Dict[Tuple[str, str, str, int, int], Dict[str, Any]],
    images_meta: List[Tuple[str, str]],
    target_method: str,
    ref_method: str,
    payloads: Tuple[int, ...],
    seeds: Tuple[int, ...],
) -> Dict[str, Any]:
    """Compute matched paired statistics on valid-capacity cases vs ref_method."""
    cell_deltas: List[float] = []
    img_deltas_map: Dict[Tuple[str, str], List[float]] = {}
    target_psnrs: List[float] = []
    target_ssims: List[float] = []
    ref_psnrs: List[float] = []
    target_t_search: List[float] = []
    target_t_embed: List[float] = []
    n_total_cases = 0
    n_valid_cases = 0

    for ds, img in images_meta:
        for p in payloads:
            s_diffs = []
            for s in seeds:
                n_total_cases += 1
                tr = by_key[(target_method, ds, img, p, s)]
                rr = by_key[(ref_method, ds, img, p, s)]
                if int(tr["capacity"]) < p - 4 or int(rr["capacity"]) < p - 4:
                    continue
                n_valid_cases += 1
                tp = float(tr["PSNR"])
                rp = float(rr["PSNR"])
                target_psnrs.append(tp)
                ref_psnrs.append(rp)
                target_ssims.append(float(tr["SSIM"]))
                target_t_search.append(float(tr["time_search"]))
                target_t_embed.append(float(tr["time_embed_total"]))
                diff = tp - rp
                s_diffs.append(diff)
                img_deltas_map.setdefault((ds, img), []).append(diff)
            if s_diffs:
                cell_deltas.append(float(np.mean(s_diffs)))

    img_deltas = [float(np.mean(v)) for v in img_deltas_map.values()]
    cell_stats = safe_paired_tests(np.asarray(cell_deltas))
    img_stats = safe_paired_tests(np.asarray(img_deltas))

    delta_bits = int(by_key[(target_method, images_meta[0][0], images_meta[0][1], payloads[0], seeds[0])]["delta_side_bits_vs_V0"])
    if len(payloads) == 1:
        pen = penalty_model_db(payloads[0], delta_bits)
    else:
        pen = 0.5 * (penalty_model_db(10000, delta_bits) + penalty_model_db(20000, delta_bits))

    return {
        "target_method": target_method,
        "ref_method": ref_method,
        "n_images": len(img_deltas),
        "n_cells": len(cell_deltas),
        "valid_cases": f"{n_valid_cases}/{n_total_cases}",
        "payloads": "+".join(str(p) for p in payloads),
        "seeds": f"{seeds[0]}..{seeds[-1]}" if len(seeds) > 1 else str(seeds[0]),
        "target_psnr": float(np.mean(target_psnrs)),
        "ref_psnr": float(np.mean(ref_psnrs)),
        "target_ssim": float(np.mean(target_ssims)),
        "delta_psnr_mean": cell_stats["mean"],
        "delta_psnr_std_cell": cell_stats["std"],
        "delta_psnr_median_img": img_stats["median"],
        "delta_bits_vs_V0": delta_bits,
        "proj_penalty_db": pen if ref_method == "A+V0" else np.nan,
        "proj_net_gain_db": (cell_stats["mean"] + pen) if ref_method == "A+V0" else np.nan,
        "cell_wlt": f"{cell_stats['n_pos']}/{cell_stats['n_neg']}/{cell_stats['n_tie']}",
        "cell_p_wilcoxon": cell_stats["p_wilcoxon"],
        "img_wlt": f"{img_stats['n_pos']}/{img_stats['n_neg']}/{img_stats['n_tie']}",
        "img_p_sign": img_stats["p_sign"],
        "img_t_stat": img_stats["t_stat"],
        "img_p_ttest": img_stats["p_ttest"],
        "img_p_wilcoxon": img_stats["p_wilcoxon"],
        "mean_t_search": float(np.mean(target_t_search)),
        "mean_t_embed": float(np.mean(target_t_embed)),
    }


def main() -> None:
    with open(COMBINED_ALL_CSV, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    format_lambda_check(rows)

    by_key: Dict[Tuple[str, str, str, int, int], Dict[str, Any]] = {}
    images_by_ds: Dict[str, List[Tuple[str, str]]] = {}
    seen_img = set()
    for r in rows:
        p = int(r["payload_target"])
        s = int(r["seed"])
        by_key[(r["method"], r["dataset"], r["image"], p, s)] = r
        pair = (r["dataset"], r["image"])
        if pair not in seen_img:
            seen_img.add(pair)
            images_by_ds.setdefault(r["dataset"], []).append(pair)

    all_32 = images_by_ds["usc_sipi_5"] + images_by_ds["usc_sipi_confirm_3"] + images_by_ds["kodak_24"]
    ext_27 = images_by_ds["usc_sipi_confirm_3"] + images_by_ds["kodak_24"]
    scopes = [
        ("ALL_32", all_32),
        ("EXT_27", ext_27),
        ("kodak_24", images_by_ds["kodak_24"]),
        ("usc_sipi_confirm_3", images_by_ds["usc_sipi_confirm_3"]),
        ("usc_sipi_5", images_by_ds["usc_sipi_5"]),
    ]

    summary_rows: List[Dict[str, Any]] = []
    for scope_name, imgs in scopes:
        for seed_label, seeds in [("OOM_S1_4", (1, 2, 3, 4)), ("ALL_S0_4", (0, 1, 2, 3, 4))]:
            for pay_label, payloads in [("10k", (10000,)), ("20k", (20000,)), ("COMBINED", (10000, 20000))]:
                for method in METHODS_ORDER:
                    res = summarize_pair(by_key, imgs, method, "A+V0", payloads, seeds)
                    res["scope"] = scope_name
                    res["seed_split"] = seed_label
                    res["payload_group"] = pay_label
                    summary_rows.append(res)

    fieldnames = [
        "scope", "seed_split", "payload_group", "payloads", "seeds", "target_method", "ref_method",
        "n_images", "n_cells", "valid_cases", "target_psnr", "ref_psnr", "target_ssim",
        "delta_psnr_mean", "delta_psnr_std_cell", "delta_psnr_median_img",
        "delta_bits_vs_V0", "proj_penalty_db", "proj_net_gain_db",
        "cell_wlt", "cell_p_wilcoxon", "img_wlt", "img_p_sign",
        "img_t_stat", "img_p_ttest", "img_p_wilcoxon",
        "mean_t_search", "mean_t_embed",
    ]
    write_dict_csv(COMB_DIR / "combined_summary_table.csv", fieldnames, summary_rows)

    # Synergy comparisons (OOM_S1_4, ALL_32)
    synergy_pairs = [
        ("B+H1b", "B+V0", "Added value of H1b on top of Rule B"),
        ("B+H1a", "B+V0", "Added value of H1a on top of Rule B"),
        ("C+H1b", "C+V0", "Added value of H1b on top of Rule C"),
        ("C+H1a", "C+V0", "Added value of H1a on top of Rule C"),
        ("C+H1b", "A+H1b", "Added value of Rule C on top of H1b"),
        ("C+H1a", "A+H1a", "Added value of Rule C on top of H1a"),
        ("B+H1b", "A+H1b", "Added value of Rule B on top of H1b"),
        ("C+H1b", "B+H1b", "Rule C+H1b vs Rule B+H1b"),
        ("C+V0", "B+V0", "Rule C vs Rule B (at V0)"),
    ]
    syn_rows = []
    for tm, rm, desc in synergy_pairs:
        for pay_label, payloads in [("10k", (10000,)), ("20k", (20000,)), ("COMBINED", (10000, 20000))]:
            r = summarize_pair(by_key, all_32, tm, rm, payloads, (1, 2, 3, 4))
            r["comparison"] = desc
            r["payload_group"] = pay_label
            syn_rows.append(r)

    # Check 10k vs 20k frozen lambda* overlap in Seed 0
    star_20k = json.loads(LAMBDA_STAR_20K_JSON.read_text(encoding="utf-8"))
    same_10_20 = 0
    for ds, jpath in [
        ("usc_sipi_5", ROOT_DIR / "results" / "proposed" / "lambda_star_selection.json"),
        ("usc_sipi_confirm_3", ROOT_DIR / "results" / "confirm" / "lambda_star_confirm.json"),
        ("kodak_24", ROOT_DIR / "results" / "kodak" / "lambda" / "lambda_star_kodak.json"),
    ]:
        for img, info in json.loads(jpath.read_text(encoding="utf-8")).items():
            if star_20k[f"{ds}|{img}"]["lambda_star"] == info["lambda_star"]:
                same_10_20 += 1

    # Print clean summary report to console and markdown
    md_lines = [
        "# Hasil Eksperimen Terpadu 3x3 (Alur Gambar 1 — 32 Citra, 5 Seed, 2 Muatan)",
        "",
        f"- Kecocokan pilihan $\\lambda^*$ Seed 0 antara 10k dan 20k: **{same_10_20} / 32 citra**.",
        "- Evaluasi bebas-kebocoran kalibrasi (*out-of-message*) diukur pada **Seed 1–4** (`128` uji per metode per muatan, `256` uji gabungan).",
        "",
        "## 1. Ringkasan ALL_32 — Out-of-Message (Seed 1–4) vs Baseline A+V0",
        "",
        "| Muatan | Metode | Kasus Lolos | Side Info (vs V0) | Mean PSNR (dB) | Δ Gross vs A+V0 | Proyeksi Penalti | Net Gain | Menang/Kalah/Imbang (n=32 Citra) | p_Wilcoxon (Citra) | t_search (s) |",
        "|:---:|:---|:---:|:---:|---:|---:|---:|---:|:---:|---:|---:|",
    ]
    print("\n=== ALL_32 OUT-OF-MESSAGE (Seeds 1..4, Matched Valid Cases) ===")
    for row in summary_rows:
        if row["scope"] == "ALL_32" and row["seed_split"] == "OOM_S1_4":
            line = (
                f"| {row['payload_group']} | {row['target_method']} | {row['valid_cases']} | +{row['delta_bits_vs_V0']}b | "
                f"{row['target_psnr']:.4f} | {row['delta_psnr_mean']:+.4f} | {row['proj_penalty_db']:+.4f} | "
                f"{row['proj_net_gain_db']:+.4f} | {row['img_wlt']} | {row['img_p_wilcoxon']:.2e} | {row['mean_t_search']:.3f} |"
            )
            md_lines.append(line)
            if row["payload_group"] == "COMBINED":
                print(
                    f"  {row['target_method']:6s} | valid={row['valid_cases']:7s} | PSNR={row['target_psnr']:.4f} | dGross={row['delta_psnr_mean']:+.4f} | "
                    f"Pen={row['proj_penalty_db']:+.4f} | Net={row['proj_net_gain_db']:+.4f} | "
                    f"Citra32={row['img_wlt']} (pW={row['img_p_wilcoxon']:.2e})"
                )

    md_lines.extend([
        "",
        "## 2. Uji Tambahan Nilai Gabungan (Synergy — ALL_32, Seed 1–4)",
        "",
        "| Muatan | Pembanding | Mean Δ (dB) | Citra +/−/0 (n=32) | p_Wilcoxon (Citra) | Keterangan |",
        "|:---:|:---|---:|:---:|---:|:---|",
    ])
    print("\n=== SYNERGY TESTS (ALL_32, Seeds 1..4, COMBINED) ===")
    for r in syn_rows:
        md_lines.append(
            f"| {r['payload_group']} | {r['target_method']} vs {r['ref_method']} | {r['delta_psnr_mean']:+.4f} | "
            f"{r['img_wlt']} | {r['img_p_wilcoxon']:.2e} | {r['comparison']} |"
        )
        if r["payload_group"] == "COMBINED":
            print(
                f"  {r['target_method']:5s} vs {r['ref_method']:5s} | d={r['delta_psnr_mean']:+.4f} | "
                f"Citra32={r['img_wlt']} | pW={r['img_p_wilcoxon']:.2e}"
            )

    (COMB_DIR / "combined_summary.md").write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    print(f"\nSaved {COMB_DIR / 'combined_summary_table.csv'} and {COMB_DIR / 'combined_summary.md'}")


if __name__ == "__main__":
    main()
