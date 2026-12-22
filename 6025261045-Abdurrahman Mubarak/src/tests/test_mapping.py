"""Unit tests for `maf_ppvo.mapping` against MATLAB R2025b golden outputs."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.mapping import (
    build_map,
    check_valid,
    construct_map,
    get_loc_code,
    select_optimal_3mapping,
)

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_check_valid_against_matlab():
    """Verify `check_valid` and `get_loc_code` match MATLAB `checkValid.m`."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_mapping.mat")
    expected_loc = data["locCode"]
    loc = get_loc_code()
    assert np.array_equal(loc, expected_loc)

    mapList = data["mapList"]
    flag1, childout1 = check_valid(mapList[0, :], loc)
    assert flag1 == int(data["flag_valid1"].squeeze())
    expected_childout1 = data["childout_valid1"][0]
    for b in range(9):
        assert np.array_equal(childout1[b], expected_childout1[b].reshape(-1))

    flag_inv, childout_inv = check_valid([0, 0, 0, 0, 0, 0, 0, 0, 0, 2, 1, 2, 1, 2, 1, 3], loc)
    assert flag_inv == int(data["flag_invalid"].squeeze())
    expected_childout_inv = data["childout_invalid"][0]
    for b in range(9):
        assert np.array_equal(childout_inv[b], expected_childout_inv[b].reshape(-1))


def test_construct_map_against_matlab():
    """Verify `construct_map` matches MATLAB `Construct_Map.m` across all 236 mappings."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_mapping.mat")
    expected_mapList = data["mapList"]
    expected_EC_List = data["EC_List"][0]
    expected_ED_List = data["ED_List"][0]
    expected_Unit_CD_List = data["Unit_CD_List"][0]

    mapList, EC_List, Unit_CD_List, ED_List = construct_map()
    assert mapList.shape == expected_mapList.shape == (236, 16)
    assert np.array_equal(mapList, expected_mapList)
    assert len(EC_List) == 236
    assert len(ED_List) == 236
    assert len(Unit_CD_List) == 236

    for i in range(236):
        assert np.allclose(EC_List[i], expected_EC_List[i], rtol=1e-12, atol=0.0, equal_nan=True)
        assert np.allclose(ED_List[i], expected_ED_List[i], rtol=1e-12, atol=0.0, equal_nan=True)
        assert Unit_CD_List[i].size == expected_Unit_CD_List[i].size
        if Unit_CD_List[i].size > 0:
            assert np.allclose(
                Unit_CD_List[i],
                expected_Unit_CD_List[i],
                rtol=1e-12,
                atol=0.0,
                equal_nan=True,
            )


def test_select_optimal_3mapping_and_build_map_against_matlab():
    """Verify `select_optimal_3mapping` and `build_map` match MATLAB."""
    map_data = scipy.io.loadmat(GOLDEN_DIR / "golden_mapping.mat")
    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")

    mapList = map_data["mapList"]
    EC_List = list(map_data["EC_List"][0])
    ED_List = list(map_data["ED_List"][0])
    FE_s = unit_data["FE_s"].reshape(-1)
    BE_s = unit_data["BE_s"].reshape(-1)

    Best_Map_ID, Best_Map_CD = select_optimal_3mapping(FE_s, BE_s, EC_List, ED_List, 15, use_numba=True)
    Best_Map_ID_py, Best_Map_CD_py = select_optimal_3mapping(FE_s, BE_s, EC_List, ED_List, 15, use_numba=False)
    assert Best_Map_ID == Best_Map_ID_py == int(unit_data["Best_Map_ID_s"].squeeze())
    assert Best_Map_CD == Best_Map_CD_py
    assert np.isclose(Best_Map_CD, float(unit_data["Best_Map_CD_s"].squeeze()), rtol=1e-12, atol=0.0)


    flag, childout = build_map(mapList[Best_Map_ID - 1, :])
    assert flag == 1
    assert len(childout) == 9
    assert sum(len(c) for c in childout) == 16
