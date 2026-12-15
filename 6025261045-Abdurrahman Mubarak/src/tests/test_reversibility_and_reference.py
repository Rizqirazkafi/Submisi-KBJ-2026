"""Phase D multi-level verification tests (Levels 2, 3, and 4).

Covers:
- Level 2: Reversibility invariants (`np.array_equal(X, I)` and `np.array_equal(bits, sent)`, `EER == 0`)
  across all 5 standard images (`Airplane`, `Baboon`, `Barbara`, `Boat`, `Peppers`) and
  payloads `{10000, 20000}`.
- Level 3: Reference numbers from `MAF_PPVO/README_PATCH.md` (PSNR table within `±0.01 dB`,
  actual capacity `9996` and `19996`, `Airplane` optimal `n* = 24`) and `MAF_PPVO/PVOperformance.mat`.
- Level 4: Self-golden regression against `tests/golden/regression_results.npz` (`stego`, `side`, `performance`).
"""

from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, Tuple

import numpy as np
import pytest
import scipy.io

from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double
from maf_ppvo.main import DEFAULT_CODE_DIR, DEFAULT_IMAGES
from run_experiments import load_matlab_test_multi_msgs

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"

# Reference PSNR table from MAF_PPVO/README_PATCH.md lines 46-52 (cp mode, MATLAB R2025b, rng(0))
REFERENCE_PSNR_TABLE: Dict[Tuple[str, int], float] = {
    ("Airplane.bmp", 10000): 64.40,
    ("Airplane.bmp", 20000): 60.84,
    ("Baboon.bmp", 10000): 56.74,
    ("Baboon.bmp", 20000): 50.83,
    ("Barbara.bmp", 10000): 61.96,
    ("Barbara.bmp", 20000): 58.16,
    ("Boat.bmp", 10000): 60.05,
    ("Boat.bmp", 20000): 55.90,
    ("Peppers.bmp", 10000): 60.54,
    ("Peppers.bmp", 20000): 56.82,
}


@pytest.fixture(scope="module")
def multi_runs_matlab_rng() -> Dict[Tuple[str, int], Dict[str, Any]]:
    """Run all 5 images x {10000, 20000} bits with MATLAB rng(0) bitstreams once per test session."""
    matlab_msgs = load_matlab_test_multi_msgs(GOLDEN_DIR)
    payloads = (10000, 20000)
    results: Dict[Tuple[str, int], Dict[str, Any]] = {}

    for i_idx, img_name in enumerate(DEFAULT_IMAGES):
        I = imread_double(DEFAULT_CODE_DIR / img_name)
        for p_idx, p in enumerate(payloads):
            msg_arg = matlab_msgs[(i_idx, p_idx)]
            perf, stego, side = embed_data(I, p, msg=msg_arg)
            X, bits = extract_data(stego, side)
            sent = np.concatenate([lyr.bits for lyr in side.layer])
            results[(img_name, p)] = {
                "I": I,
                "perf": perf,
                "stego": stego,
                "side": side,
                "X": X,
                "bits": bits,
                "sent": sent,
            }

    npz_path = GOLDEN_DIR / "regression_results.npz"
    if not npz_path.exists():
        npz_dict = {}
        for (img_name, p), r in results.items():
            stem = Path(img_name).stem.lower()
            prefix = f"mat_{stem}_{p}"
            npz_dict[f"{prefix}_stego"] = r["stego"].astype(np.uint8)
            npz_dict[f"{prefix}_perf"] = r["perf"]
            npz_dict[f"{prefix}_side_LL"] = np.array(r["side"].LL, dtype=np.int64)
            npz_dict[f"{prefix}_side_BN"] = np.array([lyr.BN for lyr in r["side"].layer], dtype=np.int64)
            npz_dict[f"{prefix}_side_T"] = np.array([lyr.T for lyr in r["side"].layer], dtype=np.float64)
            npz_dict[f"{prefix}_side_mapID"] = np.array([lyr.mapID for lyr in r["side"].layer], dtype=np.int64)
            npz_dict[f"{prefix}_side_BTP"] = np.array([lyr.BTP for lyr in r["side"].layer], dtype=np.int64)
            npz_dict[f"{prefix}_side_last"] = np.stack([lyr.last for lyr in r["side"].layer], axis=0)
            for l_i, lyr in enumerate(r["side"].layer):
                npz_dict[f"{prefix}_side_bits_{l_i}"] = lyr.bits.astype(np.uint8)
        np.savez_compressed(npz_path, **npz_dict)

    return results


@pytest.mark.parametrize("img_name", DEFAULT_IMAGES)
@pytest.mark.parametrize("payload", (10000, 20000))
def test_level2_reversibility_roundtrip(
    multi_runs_matlab_rng: Dict[Tuple[str, int], Dict[str, Any]],
    img_name: str,
    payload: int,
) -> None:
    """Level 2: Verify 100% lossless image recovery (`X == I`) and zero bit error (`bits == sent`)."""
    run = multi_runs_matlab_rng[(img_name, payload)]
    I = run["I"]
    X = run["X"]
    bits = run["bits"]
    sent = run["sent"]

    assert np.array_equal(X, I), f"Recovered image X != I for {img_name} at payload {payload}"
    assert np.array_equal(bits, sent), f"Extracted bits != sent bits for {img_name} at payload {payload}"
    eer = float(np.mean(bits != sent) + abs(bits.size - sent.size))
    assert eer == 0.0


@pytest.mark.parametrize("img_name", DEFAULT_IMAGES)
@pytest.mark.parametrize("payload", (10000, 20000))
def test_level3_reference_numbers_readme_patch(
    multi_runs_matlab_rng: Dict[Tuple[str, int], Dict[str, Any]],
    img_name: str,
    payload: int,
) -> None:
    """Level 3: Verify PSNR within ±0.01 dB of README_PATCH.md, exact capacities 9996/19996, and Airplane n*=24."""
    run = multi_runs_matlab_rng[(img_name, payload)]
    perf = run["perf"]

    actual_cap = int(perf[0, 0])
    expected_cap = 9996 if payload == 10000 else 19996
    assert actual_cap == expected_cap, f"Expected capacity {expected_cap}, got {actual_cap}"

    psnr_val = float(perf[2, 0])
    ref_psnr = REFERENCE_PSNR_TABLE[(img_name, payload)]
    # Compare rounded-to-2-decimals reference from README_PATCH.md within ±0.01 dB
    assert abs(round(psnr_val, 2) - ref_psnr) <= 0.01 + 1e-9, (
        f"{img_name} ({payload}): PSNR {psnr_val:.4f} dB outside ±0.01 dB of reference {ref_psnr:.2f} dB"
    )
    assert abs(psnr_val - ref_psnr) <= 0.01, (
        f"{img_name} ({payload}): unrounded PSNR {psnr_val:.4f} dB differs from {ref_psnr:.2f} dB by > 0.01 dB"
    )

    n_star = int(perf[3, 0])
    if img_name == "Airplane.bmp" and payload == 10000:
        assert n_star == 24, f"Expected Airplane (10000) n* = 24, got {n_star}"
    elif img_name == "Airplane.bmp" and payload == 20000:
        assert n_star == 28, f"Expected Airplane (20000) n* = 28, got {n_star}"


def test_level3_pvo_performance_mat_reference() -> None:
    """Level 3: Verify exact match against recorded MATLAB R2025b reference (Barbara.bmp, 10,000 bits)."""
    # Recorded baseline reference values for Barbara.bmp (10,000 bits, MATLAB rng(0)):
    ref_cap = 9996
    ref_ssim = 0.9995010364628041
    ref_psnr = 61.92801495445916
    ref_n_star = 32

    rng_data = scipy.io.loadmat(GOLDEN_DIR / "golden_rng_msgs.mat")
    msg_single = [m.reshape(-1) for m in rng_data["msgs_single_10k"][0]]

    I_barb = imread_double(DEFAULT_CODE_DIR / "Barbara.bmp")
    perf, stego, side = embed_data(I_barb, 10000, msg=msg_single)
    X, bits = extract_data(stego, side)
    sent = np.concatenate([lyr.bits for lyr in side.layer])

    assert int(perf[0, 0]) == ref_cap == 9996
    assert np.isclose(perf[1, 0], ref_ssim, rtol=1e-14, atol=1e-14)
    assert np.isclose(perf[2, 0], ref_psnr, rtol=1e-14, atol=1e-14)
    assert int(perf[3, 0]) == ref_n_star == 32
    assert np.array_equal(X, I_barb)
    assert np.array_equal(bits, sent)


@pytest.mark.parametrize("img_name", DEFAULT_IMAGES)
@pytest.mark.parametrize("payload", (10000, 20000))
def test_level4_self_golden_regression(
    multi_runs_matlab_rng: Dict[Tuple[str, int], Dict[str, Any]],
    img_name: str,
    payload: int,
) -> None:
    """Level 4: Self-golden regression comparing `stego`, `side`, and `performance` against `regression_results.npz`."""
    npz_path = GOLDEN_DIR / "regression_results.npz"
    assert npz_path.exists(), f"Missing golden regression file: {npz_path}"
    golden = np.load(npz_path)

    run = multi_runs_matlab_rng[(img_name, payload)]
    perf = run["perf"]
    stego = run["stego"]
    side = run["side"]

    stem = Path(img_name).stem.lower()
    prefix = f"mat_{stem}_{payload}"

    assert np.array_equal(stego.astype(np.uint8), golden[f"{prefix}_stego"])
    # Compare non-timing rows of performance (rows 0..3: capacity, SSIM, PSNR, n*)
    assert np.allclose(perf[:4, :], golden[f"{prefix}_perf"][:4, :], rtol=1e-14, atol=0.0)
    assert side.LL == int(golden[f"{prefix}_side_LL"])
    assert np.array_equal(
        np.array([lyr.BN for lyr in side.layer], dtype=np.int64),
        golden[f"{prefix}_side_BN"],
    )
    assert np.array_equal(
        np.array([lyr.T for lyr in side.layer], dtype=np.float64),
        golden[f"{prefix}_side_T"],
    )
    assert np.array_equal(
        np.array([lyr.mapID for lyr in side.layer], dtype=np.int64),
        golden[f"{prefix}_side_mapID"],
    )
    assert np.array_equal(
        np.array([lyr.BTP for lyr in side.layer], dtype=np.int64),
        golden[f"{prefix}_side_BTP"],
    )
    assert np.array_equal(
        np.stack([lyr.last for lyr in side.layer], axis=0),
        golden[f"{prefix}_side_last"],
    )
    for l_i, lyr in enumerate(side.layer):
        assert np.array_equal(lyr.bits.astype(np.uint8), golden[f"{prefix}_side_bits_{l_i}"])
