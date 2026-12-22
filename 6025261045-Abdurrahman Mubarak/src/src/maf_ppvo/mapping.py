"""2D prediction-error histogram (2D PEH) mapping construction, validation, and adaptive selection.

Sources:
- `MAF_PPVO/checkValid.m` (lines 1–60)
- `MAF_PPVO/Construct_Map.m` (lines 1–119)
- `MAF_PPVO/Select_optimal_3mapping.m` (lines 1–100)
- `MAF_PPVO/Secret_data_embedding.m` (`Build_Map`, lines 178–219)
"""

from __future__ import annotations

from typing import List, Optional, Tuple

import numpy as np

from maf_ppvo._numba_kernels import HAS_NUMBA, select_optimal_3mapping_numba



_DEFAULT_LOC = np.rot90(
    np.array(
        [
            [10, 12, 14, 16],
            [5, 7, 9, 15],
            [2, 4, 8, 13],
            [1, 3, 6, 11],
        ],
        dtype=np.int64,
    ),
    3,
)

# Precomputed 1-based (row, col) for bins 1..16 in _DEFAULT_LOC
_DEFAULT_BIN_RC = [(0, 0)] * 17
for _b in range(1, 17):
    _p = np.argwhere(_DEFAULT_LOC == _b)[0]
    _DEFAULT_BIN_RC[_b] = (int(_p[0]) + 1, int(_p[1]) + 1)


def get_loc_code() -> np.ndarray:
    """Return the 4x4 2D-bin location code matrix `locCode` (`rot90(..., 3)`).

    Source: `MAF_PPVO/Construct_Map.m` (lines 3–7), `Secret_data_embedding.m` (lines 180–184),
    `Extract_data.m` (line 77).
    Paper reference: Section 3.4, Fig. 6.
    """
    return _DEFAULT_LOC.copy()


def check_valid(
    childin: np.ndarray,
    locCode: np.ndarray,
) -> Tuple[int, List[np.ndarray]]:
    """Validate a 16-bin 2D mapping configuration.

    Source: `MAF_PPVO/checkValid.m` (lines 1–60).
    Paper reference: Section 3.4, Fig. 6 (reversibility and expansion constraints on 16 2D-bins).

    Indexing note:
    - `i` iterates `1 .. 16` (1-based bin label in `locCode`).
    - `row, col` are 1-based coordinates in `locCode` (`1..4`); `row < 1 || col < 1` checks
      if the source bin falls outside the first quadrant.
    - `childout` is a 9-element list (0-based `0..8` corresponding to 1-based `startBin = 1..9`),
      where each entry is a 1D `int64` array of 1-based destination bin numbers `i`.

    Parameters
    ----------
    childin : np.ndarray
        1D array of length 16 containing direction codes `{0, 1, 2, 3}`.
    locCode : np.ndarray
        2D array of shape `(4, 4)` containing 1-based bin labels `1..16`.

    Returns
    -------
    flag : int
        `1` if the mapping is valid, `0` otherwise.
    childout : list of np.ndarray
        List of 9 1D arrays containing the 1-based destination bins `i` originating from each
        core bin `1..9`.
    """
    childin_1d = np.asarray(childin, dtype=np.int64).reshape(-1)
    loc = np.asarray(locCode, dtype=np.int64)
    use_default = loc is _DEFAULT_LOC or np.array_equal(loc, _DEFAULT_LOC)

    flag = 1
    childout_lists: List[List[int]] = [[] for _ in range(9)]

    for i in range(1, 17):
        temp = int(childin_1d[i - 1])
        if use_default:
            row, col = _DEFAULT_BIN_RC[i]
        else:
            pos = np.argwhere(loc == i)
            row = int(pos[0, 0]) + 1
            col = int(pos[0, 1]) + 1

        if temp == 0:
            pass
        elif temp == 1:
            row = row - 1
        elif temp == 2:
            col = col - 1
        elif temp == 3:
            row = row - 1
            col = col - 1

        if row < 1 or col < 1:
            flag = 0
            break

        startBin = int(loc[row - 1, col - 1])
        childout_lists[startBin - 1].append(i)

    status = np.zeros(16, dtype=np.int64)
    for i in range(9):
        for index in childout_lists[i]:
            status[index - 1] += 1

    for index in range(16):
        if status[index] < 1:
            flag = 0
            break
        if status[index] >= 2:
            flag = 0
            break

    for i in range(4):
        if len(childout_lists[i]) < 2:
            flag = 0
            break

    childout = [np.array(lst, dtype=np.int64) for lst in childout_lists]
    return flag, childout


# MATLAB-named alias
checkValid = check_valid


def mapping_h(
    mapList: np.ndarray,
    locCode: np.ndarray,
) -> Tuple[List[np.ndarray], List[np.ndarray], List[np.ndarray], np.ndarray]:
    """Compute capacity/distortion matrices and retain mappings with maximum 2D-bin utilization.

    Source: `MAF_PPVO/Construct_Map.m` (`Mapping_H`, lines 58–119).
    Paper references:
    - Section 3.4, page 7 (2D-bin utilization filtering yielding `N_M = 239` mappings in `MS`)
    - Section 4.4, Equations (22)–(23) (`N_M = 239`)
    - Discrepancy D-11: Line 103 of `Construct_Map.m` writes `Unit_CD_List{1,n} = Unit_CD`
      (using outer loop index `n` instead of filtered counter `nn`), which we replicate exactly.

    Parameters
    ----------
    mapList : np.ndarray
        2D array of shape `(r, 16)` containing valid candidate mappings.
    locCode : np.ndarray
        2D array of shape `(4, 4)` containing 1-based bin labels `1..16`.

    Returns
    -------
    EC_List : list of np.ndarray
        List of 239 `(3, 3)` `float64` capacity matrices `EC = log2(T_EC)`.
    Unit_CD_List : list of np.ndarray
        List of 239 `(3, 3)` `float64` unit distortion matrices (or empty `(0, 0)` arrays where
        MATLAB's `Unit_CD_List{1,n}` left cells unassigned).
    ED_List : list of np.ndarray
        List of 239 `(3, 3)` `float64` distortion matrices `ED = T_ED ./ T_EC`.
    new_mapList : np.ndarray
        2D `float64` array of shape `(239, 16)` containing the filtered mappings.
    """
    r, c = mapList.shape
    loc = np.asarray(locCode, dtype=np.int64)

    # Pre-locate (row0, col0) for each bin i = 1..16
    bin_rows = np.zeros(17, dtype=np.int64)
    bin_cols = np.zeros(17, dtype=np.int64)
    for i in range(1, 17):
        pos = np.argwhere(loc == i)[0]
        bin_rows[i] = int(pos[0])
        bin_cols[i] = int(pos[1])

    new_mapList = np.zeros((r, c), dtype=np.float64)
    R_2Dbin = np.zeros(r, dtype=np.float64)
    EC_List: List[Optional[np.ndarray]] = [None] * r
    ED_List: List[Optional[np.ndarray]] = [None] * r
    Unit_CD_List: List[np.ndarray] = [np.empty((0, 0), dtype=np.float64) for _ in range(r)]

    nn = 0  # 0-based index corresponding to MATLAB's 1-based `nn`
    for n in range(r):
        childin = mapList[n, :]
        T_EC = np.zeros((3, 3), dtype=np.float64)
        T_ED = np.zeros((3, 3), dtype=np.float64)

        for i in range(1, 17):
            temp = int(childin[i - 1])
            row0 = bin_rows[i]
            col0 = bin_cols[i]
            if temp == 0:
                T_EC[row0, col0] += 1.0
            elif temp == 1:
                row0 -= 1
                T_EC[row0, col0] += 1.0
                T_ED[row0, col0] += 1.0
            elif temp == 2:
                col0 -= 1
                T_EC[row0, col0] += 1.0
                T_ED[row0, col0] += 1.0
            elif temp == 3:
                row0 -= 1
                col0 -= 1
                T_EC[row0, col0] += 1.0
                T_ED[row0, col0] += 2.0

        with np.errstate(divide="ignore", invalid="ignore"):
            EC = np.log2(T_EC)
            s = np.sum(EC.ravel(order="F"))
            if (
                s > 0
                and EC[0, 0] > 0
                and EC[0, 1] > 0
                and EC[1, 0] > 0
                and EC[1, 1] > 0
            ):
                R_2Dbin[nn] = float(np.count_nonzero(EC > 0)) / 9.0
                ED = T_ED / T_EC
                Unit_CD = ED / EC
                new_mapList[nn, :] = childin
                EC_List[nn] = EC
                ED_List[nn] = ED
                # Replicate MATLAB line 103: `Unit_CD_List{1,n} = Unit_CD;`
                Unit_CD_List[n] = Unit_CD
                nn += 1

    new_mapList = new_mapList[:nn, :]
    EC_List_cut = [
        EC_List[idx] if EC_List[idx] is not None else np.empty((0, 0), dtype=np.float64)
        for idx in range(nn)
    ]
    ED_List_cut = [
        ED_List[idx] if ED_List[idx] is not None else np.empty((0, 0), dtype=np.float64)
        for idx in range(nn)
    ]
    Unit_CD_List_cut: List[np.ndarray] = Unit_CD_List[:nn]
    R_2Dbin = R_2Dbin[:nn]

    RID = np.argsort(-R_2Dbin, kind="stable")
    RVal = R_2Dbin[RID]
    keep = RID[RVal == RVal[0]]

    new_mapList = new_mapList[keep, :]
    EC_List_out = [EC_List_cut[i] for i in keep]
    ED_List_out = [ED_List_cut[i] for i in keep]
    Unit_CD_List_out = [Unit_CD_List_cut[i] for i in keep]

    return EC_List_out, Unit_CD_List_out, ED_List_out, new_mapList


_CACHED_CONSTRUCT_MAP: Optional[
    Tuple[np.ndarray, List[np.ndarray], List[np.ndarray], List[np.ndarray]]
] = None


def construct_map() -> Tuple[np.ndarray, List[np.ndarray], List[np.ndarray], List[np.ndarray]]:
    """Construct the candidate 2D mappings and their capacity/distortion tables.

    Source: `MAF_PPVO/Construct_Map.m` (`Construct_Map`, lines 1–56).
    Paper references:
    - Section 3.4, Fig. 6 (16-bin 2D mapping patterns and prohibited directions)
    - Section 4.4, Equations (22)–(23) (`N_M = 236` retained mappings in code;
      paper states 239 — see Discrepancy D-14)

    Returns
    -------
    mapList : np.ndarray
        2D `float64` array of shape `(236, 16)`.
    EC_List : list of np.ndarray
        List of 236 `(3, 3)` `float64` capacity matrices.
    Unit_CD_List : list of np.ndarray
        List of 236 `(3, 3)` `float64` unit distortion matrices.
    ED_List : list of np.ndarray
        List of 236 `(3, 3)` `float64` distortion matrices.
    """
    global _CACHED_CONSTRUCT_MAP
    if _CACHED_CONSTRUCT_MAP is not None:
        m_list, ec_l, ucd_l, ed_l = _CACHED_CONSTRUCT_MAP
        return (
            m_list.copy(),
            [arr.copy() for arr in ec_l],
            [arr.copy() for arr in ucd_l],
            [arr.copy() for arr in ed_l],
        )

    mapList = np.zeros((1000, 16), dtype=np.float64)
    locCode = get_loc_code()

    i1 = 0
    index = 0
    for i2 in (0, 2):
        for i3 in (0, 1):
            for i4 in (0, 1, 2, 3):
                for i5 in (0, 2):
                    for i6 in (0, 1):
                        for i7 in (0, 1, 2, 3):
                            for i8 in (0, 1, 2, 3):
                                for i9 in (0, 1, 2, 3):
                                    for i10 in (2,):
                                        for i11 in (1,):
                                            for i12 in (2, 3):
                                                for i13 in (1, 3):
                                                    for i14 in (2, 3):
                                                        for i15 in (1, 3):
                                                            for i16 in (3,):
                                                                childin2 = np.array(
                                                                    [
                                                                        i1,
                                                                        i2,
                                                                        i3,
                                                                        i4,
                                                                        i5,
                                                                        i6,
                                                                        i7,
                                                                        i8,
                                                                        i9,
                                                                        i10,
                                                                        i11,
                                                                        i12,
                                                                        i13,
                                                                        i14,
                                                                        i15,
                                                                        i16,
                                                                    ],
                                                                    dtype=np.float64,
                                                                )
                                                                flag, _ = check_valid(childin2, locCode)
                                                                if flag == 0:
                                                                    continue
                                                                mapList[index, :] = childin2
                                                                index += 1

    mapList = mapList[:index, :]
    EC_List, Unit_CD_List, ED_List, mapList = mapping_h(mapList, locCode)
    _CACHED_CONSTRUCT_MAP = (mapList, EC_List, Unit_CD_List, ED_List)
    return (
        mapList.copy(),
        [arr.copy() for arr in EC_List],
        [arr.copy() for arr in Unit_CD_List],
        [arr.copy() for arr in ED_List],
    )


# MATLAB-named aliases
Mapping_H = mapping_h
Construct_Map = construct_map


def select_optimal_3mapping(
    Fron_ERR: np.ndarray,
    Back_ERR: np.ndarray,
    EC_List: List[np.ndarray],
    ED_List: List[np.ndarray],
    messLen: int,
    use_numba: bool = True,
) -> Tuple[int, float]:
    """Select the optimal 2D mapping (1-based index in `1..236`) minimizing distortion per capacity.

    Source: `MAF_PPVO/Select_optimal_3mapping.m` (lines 1–100).
    Paper references:
    - Section 3.4, Equation (20) (expansion set `ES = {e | 0 <= e <= 2}`)
    - Section 3.4, Equation (21) (adaptive 2D mapping selection)
    - Discrepancy D-09, D-10, D-14:
      - `(-4 < ERR) & (ERR < 3)` with `pairs = abs(pairs + 0.5)` maps `{0, 1, 2}` to `{0.5, 1.5, 2.5}`.
      - For each mapping `n = 1..Map_N`, accumulation over pairs stops as soon as `C > messLen`.
      - `MapVery_UC(n) = length(find(EC > 0))` (which is 7 for all 236 mappings), and
        `Best_Map_ID` is chosen as the 1-based mapping index with minimum `MapVery_ED = D / C`.

    Indexing note:
    - Returns **1-based** `Best_Map_ID` (`1 .. 236`) matching MATLAB `side.layer(k).mapID`
      and `mapList(Best_Map_ID, :)`.

    Parameters
    ----------
    Fron_ERR : np.ndarray
        1D array of filtered odd-sequence prediction errors (`FKey <= T`).
    Back_ERR : np.ndarray
        1D array of filtered even-sequence prediction errors (`BKey <= T`).
    EC_List : list of np.ndarray
        List of 236 `(3, 3)` capacity matrices from `construct_map`.
    ED_List : list of np.ndarray
        List of 236 `(3, 3)` distortion matrices from `construct_map`.
    messLen : int
        Target payload per layer (`Pylod`).
    use_numba : bool, default=True
        Use the Numba-compiled kernel (`select_optimal_3mapping_numba`) when available.

    Returns
    -------
    Best_Map_ID : int
        1-based index (`1 .. 236`) of the selected optimal mapping.
    Best_Map_CD : float
        Distortion per unit embedding capacity `MapVery_ED(Best_Map_ID)` of the selected mapping.
    """
    fron_1d = np.asarray(Fron_ERR, dtype=np.float64).reshape(-1)
    back_1d = np.asarray(Back_ERR, dtype=np.float64).reshape(-1)
    Map_N = len(EC_List)

    Fron_Band = fron_1d[(-4.0 < fron_1d) & (fron_1d < 3.0)]
    Back_Band = back_1d[(-4.0 < back_1d) & (back_1d < 3.0)]

    LPE = min(Fron_Band.size, Back_Band.size)
    set1 = Fron_Band[:LPE]
    set2 = Back_Band[:LPE]
    p1 = np.ascontiguousarray(np.abs(set1 + 0.5), dtype=np.float64)
    p2 = np.ascontiguousarray(np.abs(set2 + 0.5), dtype=np.float64)
    pair_L = LPE

    if use_numba and HAS_NUMBA:
        EC_arr = np.ascontiguousarray(np.stack(EC_List, axis=0), dtype=np.float64)
        ED_arr = np.ascontiguousarray(np.stack(ED_List, axis=0), dtype=np.float64)
        with np.errstate(divide="ignore", invalid="ignore"):
            MapVery_EC, MapVery_UC, MapVery_ED = select_optimal_3mapping_numba(
                p1, p2, EC_arr, ED_arr, int(messLen)
            )
    else:
        MapVery_EC = np.zeros(Map_N, dtype=np.float64)
        MapVery_UC = np.zeros(Map_N, dtype=np.float64)
        MapVery_ED = np.zeros(Map_N, dtype=np.float64)

        for n in range(Map_N):
            C = 0.0
            D = 0.0
            EC = EC_List[n]
            ED = ED_List[n]
            H = np.zeros((3, 3), dtype=np.float64)
            Shift = 0
            MapVery_UC[n] = float(np.count_nonzero(EC > 0))

            for i in range(pair_L):
                v1 = p1[i]
                v2 = p2[i]
                if v1 == 0.5 and v2 == 0.5:  # 1
                    H[0, 0] += 1.0
                    C += EC[0, 0]
                    D += ED[0, 0]
                elif v1 == 0.5 and v2 == 1.5:  # 2
                    H[0, 1] += 1.0
                    C += EC[0, 1]
                    D += ED[0, 1]
                elif v1 == 0.5 and v2 == 2.5:  # 5
                    H[0, 2] += 1.0
                    C += EC[0, 2]
                    D += ED[0, 2]
                elif v1 == 1.5 and v2 == 0.5:  # 3
                    H[1, 0] += 1.0
                    C += EC[1, 0]
                    D += ED[1, 0]
                elif v1 == 2.5 and v2 == 0.5:  # 6
                    H[2, 0] += 1.0
                    C += EC[2, 0]
                    D += ED[2, 0]
                elif v1 == 1.5 and v2 == 1.5:  # 4
                    H[1, 1] += 1.0
                    C += EC[1, 1]
                    D += ED[1, 1]
                elif v1 == 1.5 and v2 == 2.5:  # 7
                    H[1, 2] += 1.0
                    C += EC[1, 2]
                    D += ED[1, 2]
                elif v1 == 2.5 and v2 == 1.5:  # 8
                    H[2, 1] += 1.0
                    C += EC[2, 1]
                    D += ED[2, 1]
                elif v1 == 2.5 and v2 == 2.5:  # 9
                    H[2, 2] += 1.0
                    C += EC[2, 2]
                    D += ED[2, 2]
                elif v1 > 2.5 or v2 > 2.5:
                    Shift += 1

                if C > messLen:
                    break

            MapVery_EC[n] = C
            with np.errstate(divide="ignore", invalid="ignore"):
                MapVery_ED[n] = D / C

    CID = np.argsort(-MapVery_UC, kind="stable")
    CVal = MapVery_UC[CID]
    TemID = CID[CVal == CVal[0]]
    TemDC = MapVery_ED[TemID]
    IID = np.argsort(TemDC, kind="stable")
    ID_0based = int(TemID[IID[0]])

    # 1-based Best_Map_ID matching MATLAB
    Best_Map_ID = ID_0based + 1
    Best_Map_CD = float(MapVery_ED[ID_0based])
    return Best_Map_ID, Best_Map_CD


def build_map(childin: np.ndarray) -> Tuple[int, List[np.ndarray]]:
    """Build the 9-bin outgoing direction table `Map` from a 16-element mapping vector.

    Source: `MAF_PPVO/Secret_data_embedding.m` (`Build_Map`, lines 178–219).
    Paper reference: Section 3.4, Fig. 6 (2D mapping expansion directions `{0, 1, 2, 3}`).

    Indexing note:
    - Unlike `check_valid` (which appends destination bin `i`), `build_map` appends the
      direction code `temp` (`0, 1, 2, 3`) to `childout[startBin - 1]`.
    - Returns a 9-element list (0-based `0..8` corresponding to 1-based `Map{1}..Map{9}`).

    Parameters
    ----------
    childin : np.ndarray
        1D array of length 16 containing direction codes `{0, 1, 2, 3}`.

    Returns
    -------
    flag : int
        `1` if all shifted coordinates stay within `row >= 1, col >= 1`, else `0`.
    childout : list of np.ndarray
        List of 9 1D `int64` arrays where `childout[startBin - 1]` contains the outgoing
        direction codes `temp` for 1-based `startBin` in `1..9`.
    """
    childin_1d = np.asarray(childin, dtype=np.int64).reshape(-1)
    locCode = get_loc_code()

    flag = 1
    childout_lists: List[List[int]] = [[] for _ in range(9)]

    for i in range(1, 17):
        temp = int(childin_1d[i - 1])
        pos = np.argwhere(locCode == i)
        row = int(pos[0, 0]) + 1
        col = int(pos[0, 1]) + 1

        if temp == 0:
            pass
        elif temp == 1:
            row -= 1
        elif temp == 2:
            col -= 1
        elif temp == 3:
            row -= 1
            col -= 1

        if row < 1 or col < 1:
            flag = 0
            break

        startBin = int(locCode[row - 1, col - 1])
        childout_lists[startBin - 1].append(temp)

    childout = [np.array(lst, dtype=np.int64) for lst in childout_lists]
    return flag, childout


# MATLAB-named aliases
Select_optimal_3mapping = select_optimal_3mapping
Build_Map = build_map


