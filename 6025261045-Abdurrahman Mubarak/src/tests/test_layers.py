"""Unit tests for `maf_ppvo.layers` against MATLAB R2025b golden outputs."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.layers import (
    ctx_bounds,
    ctx_order,
    get_some_matrix_eight_neighborhood,
    sort_layer,
)

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_get_some_matrix_eight_neighborhood_all_levels():
    """Verify `get_some_matrix_eight_neighborhood` matches MATLAB across all 4 levels."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = data["I_small"]

    for level in (1, 2, 3, 4):
        expected = data[f"info8_s{level}"]
        actual = get_some_matrix_eight_neighborhood(I_small, level)
        assert actual.shape == expected.shape
        # Columns 0..4 and 5..13 are exact integers; 14..17 are half-integers (.0 or .5)
        assert np.array_equal(actual, expected), f"Mismatch in level {level}"


def test_sort_layer_against_matlab():
    """Verify `sort_layer` matches MATLAB `sort_layer.m` element-for-element."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    info8_s1 = data["info8_s1"]
    expected_M = data["M_s1"]

    actual_M = sort_layer(info8_s1)
    assert np.array_equal(actual_M, expected_M)


def test_ctx_order_against_matlab():
    """Verify `ctx_order` matches MATLAB `ctx_order.m` at multiple indices."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    M_s1 = data["M_s1"]
    val_s1 = M_s1[:, 2]

    for i_idx in (1, 50):
        expected_c = data[f"c_s1_{i_idx}"].reshape(-1)
        expected_cp = data[f"cp_s1_{i_idx}"].reshape(-1)
        c, cp = ctx_order(M_s1, val_s1, i_idx, 40)
        assert np.array_equal(c, expected_c)
        assert np.array_equal(cp, expected_cp)


def test_ctx_bounds_against_matlab():
    """Verify `ctx_bounds` matches MATLAB `ctx_bounds.m`."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    M_s1 = data["M_s1"]
    val_s1 = M_s1[:, 2]

    Pmax1, Pmin1, cpm1 = ctx_bounds(M_s1, val_s1, 1, 40, 16, 4)
    assert Pmax1 == float(data["Pmax_s1_1"].squeeze())
    assert Pmin1 == float(data["Pmin_s1_1"].squeeze())
    assert np.isclose(cpm1, float(data["cpm_s1_1"].squeeze()), rtol=1e-12, atol=0.0)

    Pmax50, Pmin50, cpm50 = ctx_bounds(M_s1, val_s1, 50, 40, 24, 2)
    assert Pmax50 == float(data["Pmax_s1_50"].squeeze())
    assert Pmin50 == float(data["Pmin_s1_50"].squeeze())
    assert np.isclose(cpm50, float(data["cpm_s1_50"].squeeze()), rtol=1e-12, atol=0.0)


def test_ctx_numba_vs_pure_python_equivalence():
    """Verify `ctx_order` and `ctx_bounds` match bit-for-bit between `use_numba=True` and `False`."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    M_s1 = data["M_s1"]
    val_s1 = M_s1[:, 2]

    for i_idx in range(1, min(100, M_s1.shape[0] - 40)):
        c_nb, cp_nb = ctx_order(M_s1, val_s1, i_idx, 40, use_numba=True)
        c_py, cp_py = ctx_order(M_s1, val_s1, i_idx, 40, use_numba=False)
        assert np.array_equal(c_nb, c_py)
        assert np.array_equal(cp_nb, cp_py)

        b_nb = ctx_bounds(M_s1, val_s1, i_idx, 40, 16, 4, use_numba=True)
        b_py = ctx_bounds(M_s1, val_s1, i_idx, 40, 16, 4, use_numba=False)
        assert b_nb == b_py


def test_optional_switches_average_and_paper_alpha():
    """Verify A0 (average) and A3 (paper alpha) predictor options."""
    import pytest
    from maf_ppvo.config import AblationConfig
    from maf_ppvo.embed import embed_data
    from maf_ppvo.extract import extract_data

    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = data["I_small"]

    # Baseline
    base = get_some_matrix_eight_neighborhood(I_small, 1)

    # A0: predictor_mode="average"
    m_avg = get_some_matrix_eight_neighborhood(I_small, 1, predictor_mode="average")
    # Columns other than 3 (pred) must be identical to baseline
    assert np.array_equal(m_avg[:, :3], base[:, :3])
    assert np.array_equal(m_avg[:, 4:], base[:, 4:])
    # Column 3 (pred) must equal column 13 (MeV)
    assert np.array_equal(m_avg[:, 3], base[:, 13])

    # A3: alpha_formula="paper"
    m_paper = get_some_matrix_eight_neighborhood(I_small, 1, alpha_formula="paper")
    assert np.array_equal(m_paper[:, :3], base[:, :3])
    assert np.array_equal(m_paper[:, 4:], base[:, 4:])
    # Should differ on at least some pixels from MATLAB alpha
    assert not np.array_equal(m_paper[:, 3], base[:, 3])

    # Error handling for invalid modes
    with pytest.raises(ValueError):
        get_some_matrix_eight_neighborhood(I_small, 1, predictor_mode="invalid")
    with pytest.raises(ValueError):
        get_some_matrix_eight_neighborhood(I_small, 1, alpha_formula="invalid")

    # End-to-end reversibility test on I_small for both A0 and A3
    for cfg in [
        AblationConfig(predictor_mode="average"),
        AblationConfig(alpha_formula="paper"),
    ]:
        perf, stego, side = embed_data(I_small, 40, config=cfg)
        rec, bits = extract_data(stego, side, config=cfg)
        assert np.array_equal(rec, I_small), f"Reversibility failed for {cfg}"


