"""Secret data embedding and 4-layer adaptive CP_M threshold search (`Embed_data.m`, `Secret_data_embedding.m`).

Sources:
- `MAF_PPVO/Secret_data_embedding.m` (lines 1–325)
- `MAF_PPVO/Embed_data.m` (lines 1–66)
"""

from __future__ import annotations

from dataclasses import dataclass, field
import time
from typing import Any, Dict, List, Optional, Sequence, Tuple, Union

import numpy as np

from maf_ppvo.config import DEFAULT_CONFIG, AblationConfig, resolve_config
from maf_ppvo.io_utils import imcpsnr, ssim_matlab
from maf_ppvo.layers import get_some_matrix_eight_neighborhood
from maf_ppvo.mapping import build_map, construct_map, select_optimal_3mapping
from maf_ppvo.prediction import calculate_predicted, select_calculate_predicted


@dataclass
class EmbedInfo:
    """Structure returned as `info` (`ie`) by `Secret_data_embedding`.

    Matches MATLAB struct fields: `fn_end`, `bb_end`, `mapID`, `map`, `bits`.
    """

    fn_end: int
    bb_end: int
    mapID: int
    map: np.ndarray
    bits: np.ndarray

    def __getitem__(self, key: str):
        return getattr(self, key)


@dataclass
class LayerSideInfo:
    """Per-layer side information stored in `side.layer(Level)`.

    Matches MATLAB struct fields in `Embed_data.m` (lines 49–50):
    `BN`, `BTP`, `T`, `a`, `last`, `map`, `mapID`, `bits`.
    """

    BN: int
    BTP: int
    T: float
    a: np.ndarray
    last: np.ndarray
    map: np.ndarray
    mapID: int
    bits: np.ndarray

    def __getitem__(self, key: str):
        return getattr(self, key)


@dataclass
class SideInfo:
    """Complete side information struct `side` returned by `Embed_data` and consumed by `Extract_data`.

    Matches MATLAB struct fields in `Embed_data.m` (lines 6–7, 49–50):
    `LL`, `payload`, `lmIdx` (1-based column-major linear indices), `lmVal`, `layer` (list of 4 `LayerSideInfo`).

    Python-only additions (no MATLAB counterpart):
    - `config`: the `AblationConfig` used by the encoder. `extract_data` reads it from here so
      the decoder always runs with the same switches (default == baseline).
    - `stats`: encoder diagnostics for the ablation study (e.g. layer-1 error counts);
      never read by the decoder.
    """

    LL: int
    payload: int
    lmIdx: np.ndarray
    lmVal: np.ndarray
    layer: List[LayerSideInfo] = field(default_factory=list)
    config: AblationConfig = DEFAULT_CONFIG
    stats: Dict[str, Any] = field(default_factory=dict)

    def __getitem__(self, key: str):
        return getattr(self, key)


def embedding(
    A: np.ndarray,
    stego_dct: np.ndarray,
    num: int,
    msg: np.ndarray,
    Row1: int,
    Col1: int,
    Row2: int,
    Col2: int,
    Modify_Sig: np.ndarray,
) -> Tuple[np.ndarray, int]:
    """Modify a pixel pair in `stego_dct` according to outgoing direction set `A` and message bits.

    Source: `MAF_PPVO/Secret_data_embedding.m` (`embedding`, lines 223–324).
    Paper reference: Section 3.4, Fig. 6 & Fig. 7 (2D PEH pairwise expansion rules).

    Indexing note:
    - `num` is a **1-based** index into `msg` (`msg(num)` -> `msg[num - 1]`,
      `msg(num + 1)` -> `msg[num]`).
    - `Row1, Col1, Row2, Col2` are **1-based** image coordinates (`stego_dct[Row1 - 1, Col1 - 1]`).
    - `Modify_Sig` has 2 elements: `Modify_Sig[0]` for `(Row1, Col1)` and `Modify_Sig[1]` for `(Row2, Col2)`.

    Parameters
    ----------
    A : np.ndarray
        1D array of outgoing direction codes in `{0, 1, 2, 3}` for the current 2D bin.
    stego_dct : np.ndarray
        2D `float64` image array modified in-place.
    num : int
        Current 1-based bit pointer in `msg`.
    msg : np.ndarray
        1D array of message bits (`0` or `1`).
    Row1, Col1 : int
        1-based coordinates of the odd-sequence pixel.
    Row2, Col2 : int
        1-based coordinates of the even-sequence pixel.
    Modify_Sig : np.ndarray
        1D array `[sig1, sig2]` of modification signs (`+1` or `-1`).

    Returns
    -------
    stego_dct : np.ndarray
        Modified 2D `float64` image array.
    num : int
        Updated 1-based bit pointer.
    """
    sA = tuple(int(x) for x in np.sort(np.asarray(A, dtype=np.int64)))
    r1 = int(Row1) - 1
    c1 = int(Col1) - 1
    r2 = int(Row2) - 1
    c2 = int(Col2) - 1
    sig1 = float(Modify_Sig[0])
    sig2 = float(Modify_Sig[1])

    if sA == (0, 1, 2):
        if msg[num - 1] == 1 and msg[num] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 2
        elif msg[num - 1] == 1 and msg[num] == 1:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 2
        else:
            num += 1
    elif sA == (0, 1, 3):
        if msg[num - 1] == 1 and msg[num] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 2
        elif msg[num - 1] == 1 and msg[num] == 1:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 2
        else:
            num += 1
    elif sA == (0, 2, 3):
        if msg[num - 1] == 1 and msg[num] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 2
        elif msg[num - 1] == 1 and msg[num] == 1:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 2
        else:
            num += 1
    elif sA == (1, 2, 3):
        if msg[num - 1] == 1 and msg[num] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 2
        elif msg[num - 1] == 1 and msg[num] == 1:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 2
        else:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 1
    elif sA == (0, 1):
        if msg[num - 1] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 1
        else:
            num += 1
    elif sA == (0, 2):
        if msg[num - 1] == 0:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 1
        else:
            num += 1
    elif sA == (0, 3):
        if msg[num - 1] == 0:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 1
        else:
            num += 1
    elif sA == (1, 2):
        if msg[num - 1] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 1
        else:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 1
    elif sA == (1, 3):
        if msg[num - 1] == 0:
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 1
        else:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 1
    elif sA == (2, 3):
        if msg[num - 1] == 0:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
            num += 1
        else:
            stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
            num += 1
    elif sA == (0,):
        pass
    elif sA == (1,):
        stego_dct[r1, c1] = stego_dct[r1, c1] + sig1
    elif sA == (2,):
        stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
    elif sA == (3,):
        stego_dct[r2, c2] = stego_dct[r2, c2] + sig2
        stego_dct[r1, c1] = stego_dct[r1, c1] + sig1

    return stego_dct, num


def secret_data_embedding(
    I: np.ndarray,
    Fron_ERR: np.ndarray,
    Fron_ID_OP: np.ndarray,
    Back_ERR: np.ndarray,
    Back_ID_OP: np.ndarray,
    mapList: np.ndarray,
    EC_List: List[np.ndarray],
    ED_List: List[np.ndarray],
    Fron_Sig: np.ndarray,
    Back_Sig: np.ndarray,
    Secret_L: int,
    msg: Optional[np.ndarray] = None,
    fixedMapID: Optional[int] = None,
    use_numba: bool = True,
) -> Tuple[np.ndarray, int, EmbedInfo]:
    """Embed secret data into a single pixel layer using hybrid 2D PEH expansion and 1D shifting.

    Source: `MAF_PPVO/Secret_data_embedding.m` (lines 1–176).
    Paper references:
    - Section 2.2, Section 3.4, Equations (3)–(4), Equation (20), Fig. 1 & Fig. 7
    - Section 3.5 (Data embedding steps 4–6)
    - Discrepancy D-09 & D-12:
      - `(-4 < TERR) & (TERR < 3)` identifies expansion set `ES` (`e in {0, 1, 2}`);
        `(-3 > TERR) | (TERR > 2)` identifies shift set `SS` (`e >= 3`).
      - `fn` and `bb` start at `1` (1-based) and loop terminates when `num >= Secret_L`,
        `fn >= ERR_L`, or `bb >= ERR_L`, where `ERR_L = min(len(Fron_ERR), len(Back_ERR))`.
      - Because `num` starts at `1` and stops when `num >= Secret_L`, the number of embedded
        bits in the layer is `num - 1` (`info.bits = msg(1:num-1)`).

    Parameters
    ----------
    I : np.ndarray
        2D `float64` image array of shape `(H, W)`.
    Fron_ERR, Back_ERR : np.ndarray
        1D arrays of filtered odd and even prediction errors.
    Fron_ID_OP, Back_ID_OP : np.ndarray
        2D arrays of 1-based `(row, col)` coordinates for odd and even errors.
    mapList : np.ndarray
        2D array of shape `(236, 16)` from `construct_map`.
    EC_List, ED_List : list of np.ndarray
        Capacity and distortion matrix lists from `construct_map`.
    Fron_Sig, Back_Sig : np.ndarray
        1D arrays of modification signs (`+1` or `-1`) for odd and even errors.
    Secret_L : int
        Target payload per layer (`Pylod`).
    msg : np.ndarray, optional
        1D array of secret bits (`0` or `1`) of length `>= Secret_L + 2`. If `None`,
        generated using `np.random.default_rng(0).integers(0, 2, size=Secret_L + 2)`.
    fixedMapID : int, optional
        Optional 1-based mapping index override (`1..236`). If `None` or empty, selected via
        `select_optimal_3mapping`.

    Returns
    -------
    stego : np.ndarray
        Modified 2D `float64` image array.
    num : int
        Final 1-based bit pointer (`num - 1` bits embedded).
    info : EmbedInfo
        Information struct containing `fn_end`, `bb_end`, `mapID`, `map`, `bits`.
    """
    fron_err = np.asarray(Fron_ERR, dtype=np.float64).reshape(-1)
    back_err = np.asarray(Back_ERR, dtype=np.float64).reshape(-1)
    fron_id = np.asarray(Fron_ID_OP, dtype=np.float64).reshape(-1, 2)[:, :2]
    back_id = np.asarray(Back_ID_OP, dtype=np.float64).reshape(-1, 2)[:, :2]
    fron_sig = np.asarray(Fron_Sig, dtype=np.float64).reshape(-1)
    back_sig = np.asarray(Back_Sig, dtype=np.float64).reshape(-1)

    if fixedMapID is not None and not (isinstance(fixedMapID, Sequence) and len(fixedMapID) == 0):
        Best_Map_ID = int(fixedMapID)
    else:
        Best_Map_ID, _ = select_optimal_3mapping(fron_err, back_err, EC_List, ED_List, Secret_L, use_numba=use_numba)

    Opmit_Map = mapList[Best_Map_ID - 1, :].copy()
    _, Map = build_map(Opmit_Map)

    stego = np.asarray(I, dtype=np.float64).copy()
    if msg is None or (isinstance(msg, np.ndarray) and msg.size == 0):
        rng = np.random.default_rng(0)
        msg_arr = rng.integers(0, 2, size=int(Secret_L) + 2, dtype=np.int64).astype(np.float64)
    else:
        msg_arr = np.asarray(msg, dtype=np.float64).reshape(-1)

    num = 1
    ERR_L = min(fron_err.size, back_err.size)
    eX = np.inf
    eY = np.inf
    n1 = n2 = n3 = n4 = n5 = n6 = n7 = n8 = n9 = n10 = 0
    fn = 1
    bb = 1
    bb2 = 0

    Row1 = Col1 = Row2 = Col2 = 0

    while fn < ERR_L:
        Modify_Sig = np.zeros(2, dtype=np.float64)
        while eX == np.inf:
            XRID = fn
            TERR = fron_err[XRID - 1]
            if (-4.0 < TERR) and (TERR < 3.0) and (eX == np.inf):
                eX = TERR
                Row1 = int(fron_id[XRID - 1, 0])
                Col1 = int(fron_id[XRID - 1, 1])
                Modify_Sig[0] = fron_sig[XRID - 1]
                fn += 1
            elif (-3.0 > TERR) or (TERR > 2.0):
                Row1 = int(fron_id[XRID - 1, 0])
                Col1 = int(fron_id[XRID - 1, 1])
                F_Sig = fron_sig[XRID - 1]
                stego[Row1 - 1, Col1 - 1] = stego[Row1 - 1, Col1 - 1] + F_Sig
                n10 += 1
                fn += 1

            if eX != np.inf:
                break
            if fn >= ERR_L:
                break

        while eY == np.inf:
            YRID = bb
            B_TERR = back_err[YRID - 1]
            if (-4.0 < B_TERR) and (B_TERR < 3.0) and (eY == np.inf):
                eY = B_TERR
                Row2 = int(back_id[YRID - 1, 0])
                Col2 = int(back_id[YRID - 1, 1])
                Modify_Sig[1] = back_sig[YRID - 1]
                bb += 1
            elif (-3.0 > B_TERR) or (B_TERR > 2.0):
                Row2 = int(back_id[YRID - 1, 0])
                Col2 = int(back_id[YRID - 1, 1])
                B_Sig = back_sig[YRID - 1]
                stego[Row2 - 1, Col2 - 1] = stego[Row2 - 1, Col2 - 1] + B_Sig
                bb2 += 1
                bb += 1

            if eY != np.inf:
                break
            if bb >= ERR_L:
                break

        if (eX != np.inf) and (eY != np.inf):
            e1 = abs(eX + 0.5)
            e2 = abs(eY + 0.5)

            if e1 == 0.5 and e2 == 0.5:
                A = Map[0]
                n1 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 0.5 and e2 == 1.5:
                A = Map[1]
                n2 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 0.5 and e2 == 2.5:
                A = Map[4]
                n5 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 1.5 and e2 == 0.5:
                A = Map[2]
                n3 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 2.5 and e2 == 0.5:
                A = Map[5]
                n6 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 1.5 and e2 == 1.5:
                A = Map[3]
                n4 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 1.5 and e2 == 2.5:
                A = Map[6]
                n7 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 2.5 and e2 == 1.5:
                A = Map[7]
                n8 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf
            elif e1 == 2.5 and e2 == 2.5:
                A = Map[8]
                n9 += 1
                stego, num = embedding(A, stego, num, msg_arr, Row1, Col1, Row2, Col2, Modify_Sig)
                eX = np.inf
                eY = np.inf

        if num >= Secret_L:
            break
        if fn >= ERR_L:
            break
        if bb >= ERR_L:
            break

    info = EmbedInfo(
        fn_end=fn,
        bb_end=bb,
        mapID=Best_Map_ID,
        map=Opmit_Map,
        bits=msg_arr[: num - 1].copy(),
    )
    return stego, num, info


# MATLAB-named alias
Secret_data_embedding = secret_data_embedding


def embed_with_t(
    T: float,
    Io: np.ndarray,
    FE: np.ndarray,
    FID: np.ndarray,
    FSig: np.ndarray,
    FKey: np.ndarray,
    BE: np.ndarray,
    BID: np.ndarray,
    BSig: np.ndarray,
    BKey: np.ndarray,
    mapList: np.ndarray,
    EC_List: List[np.ndarray],
    ED_List: List[np.ndarray],
    Pylod: int,
    msg: np.ndarray,
    use_numba: bool = True,
    fixed_map_id: Optional[int] = None,
) -> Tuple[np.ndarray, int, EmbedInfo]:
    """Filter odd/even errors by `CP_M <= T` (preserving global order) and run `secret_data_embedding`.

    Source: `MAF_PPVO/Embed_data.m` (`embed_with_T`, lines 62–66).
    Paper reference: `NO-PAPER-COUNTERPART` (`README_PATCH.md`, Discrepancy D-06: `cp` mode).

    `fixed_map_id` (ablation switch `AblationConfig.fixed_map_id`) is forwarded as
    `fixedMapID` (`Secret_data_embedding.m` lines 9–13); `None` == baseline (adaptive selection).
    """
    fk = FKey <= T
    bk = BKey <= T
    return secret_data_embedding(
        Io,
        FE[fk],
        FID[fk, :],
        BE[bk],
        BID[bk, :],
        mapList,
        EC_List,
        ED_List,
        FSig[fk],
        BSig[bk],
        Pylod,
        msg=msg,
        fixedMapID=fixed_map_id,
        use_numba=use_numba,
    )


def embed_data(
    I: np.ndarray,
    purecapacity: int,
    msg: Optional[Union[Sequence[np.ndarray], np.ndarray]] = None,
    use_numba: bool = True,
    config: Optional[AblationConfig] = None,
) -> Tuple[np.ndarray, np.ndarray, SideInfo]:
    """Embed secret data across 4 layers with binary search on `CP_M` threshold `T`.

    Source: `MAF_PPVO/Embed_data.m` (`Embed_data`, lines 1–60).
    Paper references:
    - Section 3.5 (Complete data embedding procedure: LM preprocessing, 4 layers, metrics)
    - Discrepancy D-06 (`README_PATCH.md`): binary search on `sk = unique([FKey; BKey])`
      for smallest threshold `T` achieving `num >= Pylod`.
    - Discrepancy D-13: side information returned in `SideInfo` struct `side`.
    - Intentional per-layer capacity (`prompt.md` Section 2): `Pylod = ceil(purecapacity / 4)`,
      each layer embeds `num - 1 = Pylod - 1` bits (e.g., `4 * 2499 = 9996` bits for `10000`).

    Indexing note:
    - `side.lmIdx` stores **1-based** column-major linear indices (`find(II==255 | II==0)`).
    - `side.layer[k].last` stores **1-based** global sequence indices `FI(fe)` and `BI(be)`.
    - `performance` has shape `(5, 100)` with column 0 equal to `[Capacy, SSIMV, psnr, BN, elapsedTime]`.

    Parameters
    ----------
    I : np.ndarray
        2D `float64` original image array of shape `(H, W)`.
    purecapacity : int
        Target total payload in bits (e.g. `10000`, `20000`).
    msg : sequence of 4 np.ndarray, or 1D np.ndarray, optional
        Explicit message bits per layer (or flat array). If `None`, generated via
        `np.random.default_rng(0).integers(0, 2, size=Pylod + 2)` per layer.
    config : AblationConfig, optional
        Ablation switches (`predictor_mode`, `lambdas`, `use_maf`, `fixed_map_id`); `None` ==
        baseline. Stored in `side.config` so `extract_data` uses the same configuration.

    Returns
    -------
    performance : np.ndarray
        2D `float64` array of shape `(5, 100)`.
    stego : np.ndarray
        2D `float64` stego image array of shape `(H, W)`.
    side : SideInfo
        Side information required by `extract_data`.
    """
    performance = np.zeros((5, 100), dtype=np.float64)
    II = np.asarray(I, dtype=np.float64).copy()

    # Column-major 1-based linear indices for location map: `find(II==255 | II==0)`
    flat_col_major = II.ravel(order="F")
    lm_idx0 = np.flatnonzero((flat_col_major == 255.0) | (flat_col_major == 0.0))
    lmIdx = (lm_idx0 + 1).astype(np.int64)
    lmVal = flat_col_major[lm_idx0].copy()

    II[II == 255.0] = 254.0
    II[II == 0.0] = 1.0

    cfg = resolve_config(config)
    side = SideInfo(LL=int(cfg.L), payload=int(purecapacity), lmIdx=lmIdx, lmVal=lmVal, layer=[])
    side.config = cfg
    fixed_map_id = cfg.fixed_map_id

    mapList, EC_List, _, ED_List = construct_map()
    t_start = time.perf_counter()

    Pylod = int(np.ceil(purecapacity / 4.0))
    LL = side.LL
    Io = II.copy()
    Capacy = 0
    ok = True
    BN = 0
    BTP = 0
    L1_BN = 0
    L1_BTP = 0

    default_rng = np.random.default_rng(0) if msg is None else None

    search_time_per_layer: List[float] = []
    n_star_per_layer: List[int] = []
    t_star_per_layer: List[int] = []
    eper_per_layer: List[float] = []

    for Level in range(1, 5):
        info8 = get_some_matrix_eight_neighborhood(
            Io,
            Level,
            predictor_mode=cfg.predictor_mode,
            alpha_formula=cfg.alpha_formula,
        )
        inf5 = info8[:, :5]
        F = info8[:, 5:]

        t_search_layer = 0.0
        if cfg.fixed_n is not None and cfg.fixed_t is not None:
            BN = int(cfg.fixed_n)
            BTP = int(cfg.fixed_t)
            if Level == 1:
                L1_BN, L1_BTP = BN, BTP
        elif Level == 1:
            t_s = time.perf_counter()
            BN, BTP, _ = select_calculate_predicted(
                inf5, F, LL, Pylod, use_numba=use_numba, config=cfg
            )
            t_search_layer = time.perf_counter() - t_s
            L1_BN, L1_BTP = BN, BTP
        elif cfg.layer_search == "all":
            # H1a: full grid search on current layer's inf5 and F
            t_s = time.perf_counter()
            BN, BTP, _ = select_calculate_predicted(
                inf5, F, LL, Pylod, use_numba=use_numba, config=cfg
            )
            t_search_layer = time.perf_counter() - t_s
        elif cfg.layer_search == "narrow":
            # H1b: narrow search around Layer 1's (L1_BN, L1_BTP)
            allowed_n = tuple(
                x for x in cfg.effective_n_values
                if abs(x - L1_BN) <= cfg.narrow_dn and x <= LL
            )
            allowed_pairs = set()
            for cand_n in allowed_n:
                max_cand_t = min(cand_n // 2, cfg.t_max)
                for cand_t in range(2, max_cand_t + 1, 2):
                    if abs(cand_t - L1_BTP) <= cfg.narrow_dt:
                        allowed_pairs.add((cand_n, cand_t))
            allowed_pairs.add((L1_BN, L1_BTP))

            t_s = time.perf_counter()
            BN, BTP, _ = select_calculate_predicted(
                inf5,
                F,
                LL,
                Pylod,
                use_numba=use_numba,
                config=cfg,
                candidate_n=allowed_n,
                allowed_pairs=allowed_pairs,
            )
            t_search_layer = time.perf_counter() - t_s
        else:
            # cfg.layer_search == "layer1" (baseline behavior: reuse Layer 1 parameters)
            BN = L1_BN
            BTP = L1_BTP

        search_time_per_layer.append(t_search_layer)
        n_star_per_layer.append(BN)
        t_star_per_layer.append(BTP)

        od = slice(0, None, 2)
        ev = slice(1, None, 2)
        _, FE, FID, _, FSig, FIdx, FKey = calculate_predicted(
            inf5[od, :], F[od, :], LL, BN, BTP, use_numba=use_numba, config=cfg
        )
        _, BE, BID, _, BSig, BIdx, BKey = calculate_predicted(
            inf5[ev, :], F[ev, :], LL, BN, BTP, use_numba=use_numba, config=cfg
        )

        n_tot = int(FE.size + BE.size)
        ne = int(np.count_nonzero(FE < 3.0) + np.count_nonzero(BE < 3.0))
        eper_val = float(ne / n_tot) if n_tot > 0 else 0.0
        eper_per_layer.append(eper_val)

        if Level == 1:
            side.stats["N_total_L1"] = n_tot
            side.stats["Ne_L1"] = ne
            side.stats["EPER_L1"] = eper_val

        if msg is None:
            layer_msg = default_rng.integers(0, 2, size=Pylod + 2, dtype=np.int64).astype(np.float64) # type: ignore[union-attr]
        elif isinstance(msg, (list, tuple)):
            layer_msg = np.asarray(msg[Level - 1], dtype=np.float64).reshape(-1)
        else:
            msg_1d = np.asarray(msg, dtype=np.float64).reshape(-1)
            if msg_1d.ndim == 2 and msg_1d.shape[0] == 4:
                layer_msg = msg_1d[Level - 1, :]
            elif msg_1d.size >= 4 * (Pylod + 2):
                span = Pylod + 2
                layer_msg = msg_1d[(Level - 1) * span : Level * span]
            else:
                layer_msg = msg_1d

        # Binary search for smallest T in unique([FKey; BKey]) with capacity >= Pylod
        sk = np.unique(np.concatenate([FKey, BKey]))
        if sk.size == 0:
            T = float(np.inf)
        else:
            lo = 1
            hi = int(sk.size)
            _, numhi, _ = embed_with_t(
                float(sk[hi - 1]),
                Io,
                FE,
                FID,
                FSig,
                FKey,
                BE,
                BID,
                BSig,
                BKey,
                mapList,
                EC_List,
                ED_List,
                Pylod,
                layer_msg,
                use_numba=use_numba,
                fixed_map_id=fixed_map_id,
            )
            if numhi >= Pylod:
                while lo < hi:
                    mid = (lo + hi) // 2
                    _, nm, _ = embed_with_t(
                        float(sk[mid - 1]),
                        Io,
                        FE,
                        FID,
                        FSig,
                        FKey,
                        BE,
                        BID,
                        BSig,
                        BKey,
                        mapList,
                        EC_List,
                        ED_List,
                        Pylod,
                        layer_msg,
                        use_numba=use_numba,
                        fixed_map_id=fixed_map_id,
                    )
                    if nm >= Pylod:
                        hi = mid
                    else:
                        lo = mid + 1
            T = float(sk[hi - 1])

        st, num, ie = embed_with_t(
            T,
            Io,
            FE,
            FID,
            FSig,
            FKey,
            BE,
            BID,
            BSig,
            BKey,
            mapList,
            EC_List,
            ED_List,
            Pylod,
            layer_msg,
            use_numba=use_numba,
            fixed_map_id=fixed_map_id,
        )
        fk = FKey <= T
        bk = BKey <= T
        if num < Pylod:
            ok = False

        fe = ie.fn_end - 1
        be = ie.bb_end - 1
        FEs = FE[fk]
        BEs = BE[bk]
        FI = FIdx[fk]
        BI = BIdx[bk]

        last = np.array([0, 0], dtype=np.int64)
        if fe > 0:
            last[0] = int(FI[fe - 1])
        if be > 0:
            last[1] = int(BI[be - 1])

        a_vec = np.array(
            [
                int(np.sum(FEs[:fe] < 3.0)),
                int(np.sum(BEs[:be] < 3.0)),
            ],
            dtype=np.int64,
        )

        side.layer.append(
            LayerSideInfo(
                BN=BN,
                BTP=BTP,
                T=T,
                a=a_vec,
                last=last,
                map=ie.map.copy(),
                mapID=ie.mapID,
                bits=ie.bits.copy(),
            )
        )
        Capacy += num - 1
        Io = st

    side.stats["n_star_per_layer"] = n_star_per_layer
    side.stats["t_star_per_layer"] = t_star_per_layer
    side.stats["search_time_per_layer"] = search_time_per_layer
    side.stats["time_search_total"] = float(sum(search_time_per_layer))
    side.stats["eper_per_layer"] = eper_per_layer

    stego = Io
    if not ok:
        return performance, stego, side

    elapsedTime = time.perf_counter() - t_start
    psnr, _ = imcpsnr(stego, I)
    SSIMV = ssim_matlab(stego, I, dynamic_range=255.0)
    l1_bn = float(side.layer[0].BN) if side.layer else float(BN)
    performance[:, 0] = [float(Capacy), float(SSIMV), float(psnr), l1_bn, float(elapsedTime)]
    return performance, stego, side


# MATLAB-named aliases
embed_with_T = embed_with_t
Embed_data = embed_data

