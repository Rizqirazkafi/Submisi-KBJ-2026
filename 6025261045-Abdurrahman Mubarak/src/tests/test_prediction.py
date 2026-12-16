"""Unit tests for `maf_ppvo.prediction` against MATLAB R2025b golden outputs."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.prediction import (
    calculate_predicted,
    predit_dc,
    select_calculate_predicted,
)

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_predit_dc_against_matlab():
    """Verify `predit_dc` matches MATLAB `predit_DC.m` on all outputs."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    info8_s1 = data["info8_s1"]
    inf5_odd = info8_s1[::2, :5]
    F_odd = info8_s1[::2, 5:]

    ERR, CP_M, Num_ER, k, NC = predit_dc(inf5_odd, 40, F_odd)

    assert k == int(data["k_dc"].squeeze())
    assert np.array_equal(Num_ER, data["Num_ER_dc"].reshape(-1))
    assert np.array_equal(NC, data["NC_dc"])
    assert np.array_equal(ERR, data["ERR_dc"])
    assert np.allclose(CP_M, data["CP_M_dc"], rtol=1e-12, atol=0.0)


def test_select_calculate_predicted_against_matlab():
    """Verify `select_calculate_predicted` matches MATLAB `Select_Calculate_predicted.m`."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    info8_s1 = data["info8_s1"]
    inf5 = info8_s1[:, :5]
    F = info8_s1[:, 5:]

    BN, BTP, BACC = select_calculate_predicted(inf5, F, 40, 15)
    assert BN == int(data["BN_s"].squeeze())
    assert BTP == int(data["BTP_s"].squeeze())
    assert np.isclose(BACC, float(data["BACC_s"].squeeze()), rtol=1e-12, atol=0.0)


def test_calculate_predicted_against_matlab():
    """Verify `calculate_predicted` matches MATLAB `Calculate_predicted.m` on odd and even splits."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    info8_s1 = data["info8_s1"]
    inf5 = info8_s1[:, :5]
    F = info8_s1[:, 5:]
    BN = int(data["BN_s"].squeeze())
    BTP = int(data["BTP_s"].squeeze())

    FPre, FE, FID, FCP_ID, FSig, FIdx, FKey = calculate_predicted(inf5[::2, :], F[::2, :], 40, BN, BTP)
    assert np.array_equal(FPre, data["FPre_s"].reshape(-1))
    assert np.array_equal(FE, data["FE_s"].reshape(-1))
    assert np.array_equal(FID, data["FID_s"])
    assert np.array_equal(FCP_ID, data["FCP_ID_s"].reshape(-1))
    assert np.array_equal(FSig, data["FSig_s"].reshape(-1))
    assert np.array_equal(FIdx, data["FIdx_s"].reshape(-1))
    assert np.allclose(FKey, data["FKey_s"].reshape(-1), rtol=1e-12, atol=0.0)

    BPre, BE, BID, BCP_ID, BSig, BIdx, BKey = calculate_predicted(inf5[1::2, :], F[1::2, :], 40, BN, BTP)
    assert np.array_equal(BPre, data["BPre_s"].reshape(-1))
    assert np.array_equal(BE, data["BE_s"].reshape(-1))
    assert np.array_equal(BID, data["BID_s"])
    assert np.array_equal(BCP_ID, data["BCP_ID_s"].reshape(-1))
    assert np.array_equal(BSig, data["BSig_s"].reshape(-1))
    assert np.array_equal(BIdx, data["BIdx_s"].reshape(-1))
    assert np.allclose(BKey, data["BKey_s"].reshape(-1), rtol=1e-12, atol=0.0)


def test_numba_vs_pure_python_equivalence():
    """Verify `use_numba=True` and `use_numba=False` produce identical bit-for-bit outputs."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    info8_s1 = data["info8_s1"]
    inf5_odd = info8_s1[::2, :5]
    F_odd = info8_s1[::2, 5:]
    BN = int(data["BN_s"].squeeze())
    BTP = int(data["BTP_s"].squeeze())

    res_nb = predit_dc(inf5_odd, 40, F_odd, use_numba=True)
    res_py = predit_dc(inf5_odd, 40, F_odd, use_numba=False)
    assert res_nb[3] == res_py[3]
    for a, b in zip(res_nb[:3], res_py[:3]):
        assert np.array_equal(a, b)
    assert np.array_equal(res_nb[4], res_py[4])

    calc_nb = calculate_predicted(inf5_odd, F_odd, 40, BN, BTP, use_numba=True)
    calc_py = calculate_predicted(inf5_odd, F_odd, 40, BN, BTP, use_numba=False)
    for a, b in zip(calc_nb, calc_py):
        assert np.array_equal(a, b)

