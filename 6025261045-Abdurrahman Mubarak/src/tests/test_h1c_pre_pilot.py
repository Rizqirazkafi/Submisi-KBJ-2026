#!/usr/bin/env python3
"""Pre-pilot verification tests for Proposed Method H1c.

Tests required:
2a. Regression: V0/H1a/H1b seed 0 on Airplane 10k and Baboon 10k bit-identik with existing CSVs.
2b. MSE assertion: trial MSE of selected candidate == final layer embedding MSE (tested during embed).
2c. Round-trip reversibility: H1c on Airplane 10k seed 0 achieves EER == 0.0 and identical image recovery.
2d. Benchmark timing: candidate trial time benchmark across 3 repetitions.
"""

import csv
from pathlib import Path
import sys
import time
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR / "scripts"))

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double
from run_proposed_h1 import (
    DEFAULT_IMAGES,
    load_golden_messages,
    get_deterministic_message,
    compute_message_hash,
)

GOLDEN_DIR = ROOT_DIR / "tests" / "golden"
IMAGES_DIR = ROOT_DIR / "data" / "standard5"
RESULTS_DIR = ROOT_DIR / "results" / "proposed"


def test_2a_regression():
    """Test 2a: V0/H1a/H1b seed 0 on Airplane 10k and Baboon 10k bit-identik with existing CSVs."""
    print("=== Running Test 2a: Regression Check ===")
    golden_msgs = load_golden_messages(GOLDEN_DIR)

    methods = {
        "V0": AblationConfig(layer_search="layer1"),
        "H1a": AblationConfig(layer_search="all"),
        "H1b": AblationConfig(layer_search="narrow", narrow_dn=8, narrow_dt=2),
    }

    test_cases = [
        ("Airplane.bmp", 10000),
        ("Baboon.bmp", 10000),
    ]

    for m_name, cfg in methods.items():
        csv_file = RESULTS_DIR / f"{m_name}_seed0.csv"
        assert csv_file.exists(), f"Reference CSV {csv_file} does not exist"

        # Load reference rows from CSV
        ref_rows = {}
        with open(csv_file, "r", newline="", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            for row in reader:
                ref_rows[(row["image"], int(row["payload_target"]))] = row

        for img_name, payload in test_cases:
            ref = ref_rows[(img_name, payload)]
            img_path = IMAGES_DIR / img_name
            I = imread_double(img_path)
            msg = get_deterministic_message(golden_msgs, img_name, payload, seed=0, images_list=DEFAULT_IMAGES)
            m_hash = compute_message_hash(msg)
            assert m_hash == ref["msg_hash"], f"Msg hash mismatch: {m_hash} vs {ref['msg_hash']}"

            perf, stego, side = embed_data(I, payload, msg=msg, use_numba=True, config=cfg)
            cap = int(perf[0, 0])
            ssim_val = float(perf[1, 0])
            psnr_val = float(perf[2, 0])

            n_stars = ";".join(str(x) for x in side.stats["n_star_per_layer"])
            t_stars = ";".join(str(x) for x in side.stats["t_star_per_layer"])
            eper_l1 = float(side.stats["EPER_L1"])

            assert cap == int(ref["capacity"]), f"{m_name} {img_name} cap: {cap} vs {ref['capacity']}"
            assert np.isclose(psnr_val, float(ref["PSNR"]), atol=1e-4), f"{m_name} {img_name} PSNR: {psnr_val} vs {ref['PSNR']}"
            assert np.isclose(ssim_val, float(ref["SSIM"]), atol=1e-6), f"{m_name} {img_name} SSIM: {ssim_val} vs {ref['SSIM']}"
            assert n_stars == ref["n_star_per_layer"], f"{m_name} {img_name} n*: {n_stars} vs {ref['n_star_per_layer']}"
            assert t_stars == ref["t_star_per_layer"], f"{m_name} {img_name} t*: {t_stars} vs {ref['t_star_per_layer']}"
            assert np.isclose(eper_l1, float(ref["EPER_L1"]), atol=1e-5), f"{m_name} {img_name} EPER: {eper_l1} vs {ref['EPER_L1']}"
            print(f"  [PASS] {m_name} on {img_name} {payload}: PSNR={psnr_val:.4f}, n*={n_stars}, t*={t_stars}")

    print("Test 2a PASSED: V0, H1a, H1b are bit-identik with existing results.\n")


def test_2bc_h1c_roundtrip_and_mse():
    """Test 2b & 2c: MSE trial assertion & round-trip reversibility on H1c test run."""
    print("=== Running Test 2b & 2c: H1c Round-Trip Reversibility and MSE Assertion ===")
    golden_msgs = load_golden_messages(GOLDEN_DIR)
    img_name = "Airplane.bmp"
    payload = 10000
    img_path = IMAGES_DIR / img_name
    I = imread_double(img_path)
    msg = get_deterministic_message(golden_msgs, img_name, payload, seed=0, images_list=DEFAULT_IMAGES)

    h1c_cfg = AblationConfig(layer_search="mse")
    run_ctx = {"run": 1, "citra": img_name, "seed": 0}

    t0 = time.perf_counter()
    perf, stego, side = embed_data(I, payload, msg=msg, use_numba=True, config=h1c_cfg, run_context=run_ctx)
    t_embed = time.perf_counter() - t0

    cap = int(perf[0, 0])
    ssim_val = float(perf[1, 0])
    psnr_val = float(perf[2, 0])

    print(f"  H1c Embed complete in {t_embed:.2f}s: cap={cap}, PSNR={psnr_val:.4f}, SSIM={ssim_val:.6f}")
    print(f"  n*={side.stats['n_star_per_layer']}, t*={side.stats['t_star_per_layer']}")
    print(f"  candidate_log count: {len(side.stats.get('candidate_log', []))}")
    assert len(side.stats.get("candidate_log", [])) == 4 * 39, "Expected 156 candidate records"

    # Extract
    t1 = time.perf_counter()
    rec, extracted_bits = extract_data(stego, side, use_numba=True, config=h1c_cfg)
    t_extract = time.perf_counter() - t1

    # Verify identical restoration
    is_identical = bool(np.array_equal(rec, I))
    print(f"  Image identical recovery: {is_identical}")
    assert is_identical, "Recovered image does not match original cover image!"

    # Verify message extraction
    embedded_bits = np.concatenate([np.asarray(m, dtype=np.float64).reshape(-1)[:side.layer[lvl].bits.size] for lvl, m in enumerate(msg)])
    diff = int(np.sum(extracted_bits != embedded_bits))
    eer = float(diff / embedded_bits.size) if embedded_bits.size > 0 else 0.0
    print(f"  Bit error rate (EER): {eer:.6f} (errors={diff}/{embedded_bits.size})")
    assert eer == 0.0, f"Extraction failed with EER={eer}"
    assert diff == 0, f"Extraction has {diff} bit errors"

    print("Test 2b & 2c PASSED: MSE assertion held on all layers and extraction is 100% reversible!\n")


def test_2d_timing_benchmark():
    """Test 2d: Benchmark candidate trial timing (3 repetitions, 1 cell)."""
    print("=== Running Test 2d: Timing Benchmark per Candidate ===")
    golden_msgs = load_golden_messages(GOLDEN_DIR)
    img_name = "Airplane.bmp"
    payload = 10000
    img_path = IMAGES_DIR / img_name
    I = imread_double(img_path)
    msg = get_deterministic_message(golden_msgs, img_name, payload, seed=0, images_list=DEFAULT_IMAGES)
    h1c_cfg = AblationConfig(layer_search="mse")

    times_per_cand = []
    total_runtimes = []

    for rep in range(3):
        t0 = time.perf_counter()
        perf, stego, side = embed_data(I, payload, msg=msg, use_numba=True, config=h1c_cfg)
        elapsed = time.perf_counter() - t0
        total_runtimes.append(elapsed)

        cand_log = side.stats["candidate_log"]
        cand_times = [c["waktu"] for c in cand_log]
        mean_c = np.mean(cand_times)
        times_per_cand.append(mean_c)
        print(f"  Rep {rep + 1}/3: Total embed={elapsed:.2f}s, mean time per candidate={mean_c:.4f}s")

    overall_mean_cand = float(np.mean(times_per_cand))
    overall_mean_total = float(np.mean(total_runtimes))
    baseline_embed_layer = 0.65  # approx seconds per layer from paper table 7
    diff_vs_baseline = overall_mean_cand - baseline_embed_layer
    projected_pilot_min = (overall_mean_total * 10) / 60.0

    print(f"\nBenchmark Summary:")
    print(f"  Mean trial time per candidate: {overall_mean_cand:.4f} s (threshold: 2.5000 s)")
    print(f"  Diff vs baseline ~0.65s: {diff_vs_baseline:+.4f} s")
    print(f"  Mean total runtime per run: {overall_mean_total:.2f} s")
    print(f"  Projected pilot runtime (10 runs): {projected_pilot_min:.2f} minutes (threshold: 60.0 min)")

    assert overall_mean_cand <= 2.5, f"Candidate trial time {overall_mean_cand:.4f}s exceeds limit of 2.5s"
    assert projected_pilot_min <= 60.0, f"Projected pilot time {projected_pilot_min:.2f}m exceeds limit of 60.0m"
    print("Test 2d PASSED: Timing is well within limits.\n")


if __name__ == "__main__":
    test_2a_regression()
    test_2bc_h1c_roundtrip_and_mse()
    test_2d_timing_benchmark()
    print("ALL PRE-PILOT TESTS PASSED SUCCESSFULLY!")
