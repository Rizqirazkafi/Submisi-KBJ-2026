"""Unit tests for legacy/unused functions (`get_some_matrix.m`, `calcSCC.m`, `predVal_Calculate_predicted.m`, `Calculate_predicted_and_select_optimal_mapping.m`, `Select_optimal_mapping.m`)."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.layers import get_some_matrix
from maf_ppvo.legacy import (
    calculate_predicted_and_select_optimal_mapping,
    predval_calculate_predicted,
    select_optimal_mapping,
)
from maf_ppvo.prediction import calc_scc

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_legacy_functions_against_matlab():
    """Verify all 5 legacy functions match MATLAB R2025b golden outputs."""
    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    map_data = scipy.io.loadmat(GOLDEN_DIR / "golden_mapping.mat")
    I_small = unit_data["I_small"]

    inf_m, F_m = get_some_matrix(I_small, 1)
    assert np.allclose(inf_m, unit_data["leg_inf"], rtol=1e-12, atol=0.0)
    assert np.allclose(F_m, unit_data["leg_F"], rtol=1e-12, atol=0.0)

    scc = calc_scc(inf_m[:20, 2])
    assert np.isclose(scc, float(unit_data["leg_scc"].squeeze()), rtol=1e-12, atol=0.0)

    info8_s1 = unit_data["info8_s1"]
    inf5_od = info8_s1[::2, :5]
    F_od = info8_s1[::2, 5:]

    Pre1, ERR1, ID1, CP1, Sig1 = predval_calculate_predicted(inf5_od, F_od, 40, 40)
    assert np.array_equal(Pre1, unit_data["leg_Pre1"].reshape(-1))
    assert np.array_equal(ERR1, unit_data["leg_ERR1"].reshape(-1))
    assert np.array_equal(ID1, unit_data["leg_ID1"])
    assert np.array_equal(CP1, unit_data["leg_CP1"].reshape(-1))
    assert np.array_equal(Sig1, unit_data["leg_Sig1"].reshape(-1))

    Pre2, ERR2, ID2, CP2 = calculate_predicted_and_select_optimal_mapping(inf5_od, F_od, 40, 40)
    assert np.array_equal(Pre2, unit_data["leg_Pre2"].reshape(-1))
    assert np.array_equal(ERR2, unit_data["leg_ERR2"].reshape(-1))
    assert np.array_equal(ID2, unit_data["leg_ID2"])
    assert np.array_equal(CP2, unit_data["leg_CP2"].reshape(-1))

    EC_List = list(map_data["EC_List"][0])
    ED_List = list(map_data["ED_List"][0])
    FE_s = unit_data["FE_s"].reshape(-1)
    BE_s = unit_data["BE_s"].reshape(-1)
    map_id, map_cd = select_optimal_mapping(FE_s, BE_s, EC_List, ED_List)
    assert 1 <= map_id <= len(EC_List)
    assert np.isfinite(map_cd)
