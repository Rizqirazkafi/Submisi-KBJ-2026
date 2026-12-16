"""Secret data extraction and lossless image recovery (`Extract_data.m`).

Sources:
- `MAF_PPVO/Extract_data.m` (lines 1–110):
  - `Extract_data` (lines 1–10)
  - `extract_layer` (lines 12–38)
  - `advance` (lines 40–71)
  - `inv_pair` (lines 73–89)
  - `dec_bits` (lines 91–110)
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, List, Optional, Tuple, Union

import numpy as np

from maf_ppvo.config import AblationConfig, resolve_config
from maf_ppvo.embed import LayerSideInfo, SideInfo
from maf_ppvo.layers import ctx_bounds, get_some_matrix_eight_neighborhood, sort_layer
from maf_ppvo.mapping import get_loc_code


_LOC_CODE = get_loc_code()
_OFFS = np.array(
    [
        [0, 0],
        [1, 0],
        [0, 1],
        [1, 1],
    ],
    dtype=np.int64,
)
_BIN_RC_1BASED = [(0, 0)] * 17
for _i in range(1, 17):
    _pos = np.argwhere(_LOC_CODE == _i)[0]
    _BIN_RC_1BASED[_i] = (int(_pos[0]) + 1, int(_pos[1]) + 1)


@dataclass
class SeqState:
    """State `St(q)` for odd (`q=1`) or even (`q=2`) subsequence during backward layer extraction.

    Source: `MAF_PPVO/Extract_data.m` (lines 16–21).
    """

    M: np.ndarray
    val: np.ndarray
    p: int
    rE: int
    wait: int
    a: int


@dataclass
class PairBuffer:
    """Pair synchronization buffer `PR` during backward layer extraction.

    Source: `MAF_PPVO/Extract_data.m` (lines 22–24).
    Note: Arrays have shape `(2, K + 2)` / `(K + 2,)` so 1-based pair index `k` in `1..K`
    can be indexed directly at `k`.
    """

    K: int
    have: np.ndarray
    e: np.ndarray
    sig: np.ndarray
    idx: np.ndarray
    done: np.ndarray
    bits: List[np.ndarray]


def dec_bits(A: Union[np.ndarray, List[int]], code: int) -> np.ndarray:
    """Decode embedded secret bit(s) from sorted outgoing direction set `A` and used direction `code`.

    Source: `MAF_PPVO/Extract_data.m` (`dec_bits`, lines 91–110).
    Paper reference: Section 3.4, Section 3.5 (Step 4: inverse of `embedding()` in `Secret_data_embedding.m`).

    Parameters
    ----------
    A : array_like of int
        Sorted outgoing direction codes in `{0, 1, 2, 3}` for the source 2D bin.
    code : int
        Direction code `map(lab)` actually taken by the expanded pair.

    Returns
    -------
    np.ndarray
        1D `float64` array of decoded bits (`[]`, `[0]`, `[1]`, `[1, 0]`, or `[1, 1]`).
    """
    key = "".join(str(int(x)) for x in A)
    c = int(code)

    if key == "012":
        tab = [(1, [1, 0]), (2, [1, 1]), (0, [0])]
    elif key == "013":
        tab = [(1, [1, 0]), (3, [1, 1]), (0, [0])]
    elif key == "023":
        tab = [(3, [1, 0]), (2, [1, 1]), (0, [0])]
    elif key == "123":
        tab = [(1, [1, 0]), (3, [1, 1]), (2, [0])]
    elif key == "01":
        tab = [(1, [0]), (0, [1])]
    elif key == "02":
        tab = [(2, [0]), (0, [1])]
    elif key == "03":
        tab = [(3, [0]), (0, [1])]
    elif key == "12":
        tab = [(1, [0]), (2, [1])]
    elif key == "13":
        tab = [(1, [0]), (3, [1])]
    elif key == "23":
        tab = [(3, [0]), (2, [1])]
    else:
        return np.empty(0, dtype=np.float64)

    for tab_code, bits_list in tab:
        if tab_code == c:
            return np.array(bits_list, dtype=np.float64)

    return np.empty(0, dtype=np.float64)


def inv_pair(
    e1: float,
    e2: float,
    map_vec: np.ndarray,
) -> Tuple[int, int, np.ndarray]:
    """Invert 2D mapping on an expanded error pair `(e1, e2)` to recover `(o1, o2)` and secret bits.

    Source: `MAF_PPVO/Extract_data.m` (`inv_pair`, lines 73–89).
    Paper reference: Section 3.4, Section 3.5 (Step 4: inverse 2D mapping).

    Indexing note:
    - `e1, e2` are non-negative integers in `{0, 1, 2, 3}`.
    - `loc(e1 + 1, e2 + 1)` (1-based) maps to `_LOC_CODE[int(e1), int(e2)]` (0-based).
    - `map(lab)` (1-based `lab` in `1..16`) maps to `map_vec[lab - 1]`.

    Parameters
    ----------
    e1, e2 : float or int
        Modified prediction errors in `{0, 1, 2, 3}` from odd and even sequences.
    map_vec : np.ndarray
        1D array of length 16 containing the layer's 2D mapping `P.map`.

    Returns
    -------
    o1, o2 : int
        Restored original prediction errors in `{0, 1, 2}`.
    bits : np.ndarray
        1D `float64` array of extracted secret bits for this pair.
    """
    e1_i = int(e1)
    e2_i = int(e2)
    map_1d = np.asarray(map_vec, dtype=np.int64).reshape(-1)

    lab = int(_LOC_CODE[e1_i, e2_i])
    code = int(map_1d[lab - 1])

    o1 = e1_i - int(_OFFS[code, 0])
    o2 = e2_i - int(_OFFS[code, 1])
    bin_id = int(_LOC_CODE[o1, o2])

    A: List[int] = []
    for i in range(1, 17):
        r, c = _BIN_RC_1BASED[i]
        t = int(map_1d[i - 1])
        r -= int(_OFFS[t, 0])
        c -= int(_OFFS[t, 1])
        if r >= 1 and c >= 1 and int(_LOC_CODE[r - 1, c - 1]) == bin_id:
            A.append(t)

    A.sort()
    bits = dec_bits(A, code)
    return o1, o2, bits


def advance(
    St: List[SeqState],
    PR: PairBuffer,
    w: int,
    P: Union[LayerSideInfo, Any],
    LL: int,
    config: Optional[AblationConfig] = None,
    use_numba: bool = True,
) -> Tuple[List[SeqState], PairBuffer]:
    """Advance backward pointer `s.p` on subsequence `w` (`1` or `2`) until waiting for a pair or finished.

    Source: `MAF_PPVO/Extract_data.m` (`advance`, lines 40–71).
    Paper references:
    - Section 3.5 (Data extraction and image recovery, Steps 3–5)
    - Discrepancy D-06 (`README_PATCH.md`): recomputes `[Pmax, Pmin, cpm] = ctx_bounds(...)`
      from already-recovered context pixels `p+1 .. p+LL` and skips pixels with `cpm > P.T`.

    Indexing note:
    - `w` is 1-based (`1` for odd sequence, `2` for even sequence); in 0-based `St`, index is `w - 1`,
      and `o = 3 - w` has 0-based index `o - 1`.
    - `s.p` is a **1-based** index into `s.M` and `s.val` (`s.val[p - 1]`).
    - `k = s.a - s.rE + 1` is a **1-based** pair index in `1 .. K`.

    Parameters
    ----------
    St : list of 2 SeqState
        Subsequence states for odd (`St[0]`) and even (`St[1]`).
    PR : PairBuffer
        Shared pairwise synchronization state.
    w : int
        1-based subsequence index (`1` or `2`).
    P : LayerSideInfo
        Layer side information (`BN`, `BTP`, `T`, `a`, `last`, `map`).
    LL : int
        Context search range (`40`).

    Returns
    -------
    St : list of 2 SeqState
        Updated subsequence states.
    PR : PairBuffer
        Updated pairwise synchronization buffer.
    """
    w0 = w - 1
    o = 3 - w
    o0 = o - 1
    s = St[w0]
    K = PR.K

    BN = int(P["BN"] if isinstance(P, dict) else P.BN)
    BTP = int(P["BTP"] if isinstance(P, dict) else P.BTP)
    T = float(P["T"] if isinstance(P, dict) else P.T)
    map_vec = P["map"] if isinstance(P, dict) else P.map

    while True:
        if s.wait > 0:
            if PR.done[s.wait]:
                s.wait = 0
                s.p = s.p - 1
            else:
                break
        if s.p < 1:
            break

        p = s.p
        Pmax, Pmin, cpm = ctx_bounds(s.M, s.val, p, LL, BN, BTP, use_numba=use_numba, config=config)
        if cpm > T:
            s.p = p - 1
            continue

        y = float(s.val[p - 1])
        if y > Pmin and y < Pmax:
            s.p = p - 1
            continue

        if y >= Pmax:
            e = y - Pmax
            sg = 1.0
        else:
            e = Pmin - y
            sg = -1.0

        if e >= 4.0:
            s.val[p - 1] = y - sg
            s.p = p - 1
            continue

        s.rE = s.rE + 1
        k = s.a - s.rE + 1
        if k > K:
            s.p = p - 1
            continue

        PR.have[w0, k] = True
        PR.e[w0, k] = e
        PR.sig[w0, k] = sg
        PR.idx[w0, k] = p

        if PR.have[o0, k]:
            o1, o2, b = inv_pair(PR.e[0, k], PR.e[1, k], map_vec)
            d0 = PR.e[0, k] - o1
            d1 = PR.e[1, k] - o2
            d = (d0, d1)

            idx_w = int(PR.idx[w0, k]) - 1
            idx_o = int(PR.idx[o0, k]) - 1
            s.val[idx_w] = s.val[idx_w] - PR.sig[w0, k] * d[w0]
            St[o0].val[idx_o] = St[o0].val[idx_o] - PR.sig[o0, k] * d[o0]
            PR.done[k] = True
            PR.bits[k] = b
            s.p = p - 1
        else:
            s.wait = k
            break

    St[w0] = s
    return St, PR


def extract_layer(
    Y: np.ndarray,
    Level: int,
    P: Union[LayerSideInfo, Any],
    LL: int,
    config: Optional[AblationConfig] = None,
    use_numba: bool = True,
) -> Tuple[np.ndarray, np.ndarray]:
    """Recover original pixels and extract secret bits for a single layer `Level`.

    Source: `MAF_PPVO/Extract_data.m` (`extract_layer`, lines 12–38).
    Paper reference: Section 3.5 (Data extraction and image recovery, Steps 2–5).

    Parameters
    ----------
    Y : np.ndarray
        2D `float64` image array at current extraction stage.
    Level : int
        1-based layer index (`4, 3, 2, 1`).
    P : LayerSideInfo
        Layer side information struct for `Level`.
    LL : int
        Context search range (`40`).
    config : AblationConfig, optional
        Ablation switches; `None` == baseline.
    use_numba : bool, default=True
        Use Numba-accelerated kernel if available.

    Returns
    -------
    X : np.ndarray
        2D `float64` image array with layer `Level` restored.
    bits : np.ndarray
        1D `float64` array of secret bits extracted from layer `Level`.
    """
    cfg = resolve_config(config)
    info8 = get_some_matrix_eight_neighborhood(
        Y,
        Level,
        predictor_mode=cfg.predictor_mode,
        alpha_formula=cfg.alpha_formula,
    )
    inf5 = info8[:, :5]
    F = info8[:, 5:]

    sel = (slice(0, None, 2), slice(1, None, 2))
    last_arr = np.asarray(P["last"] if isinstance(P, dict) else P.last, dtype=np.int64).reshape(-1)
    a_arr = np.asarray(P["a"] if isinstance(P, dict) else P.a, dtype=np.int64).reshape(-1)

    St: List[SeqState] = []
    for q in range(2):
        M = sort_layer(np.hstack([inf5[sel[q], :], F[sel[q], :]]))
        St.append(
            SeqState(
                M=M,
                val=M[:, 2].copy(),
                p=int(last_arr[q]),
                rE=0,
                wait=0,
                a=int(a_arr[q]),
            )
        )

    K = int(min(a_arr[0], a_arr[1]))
    PR = PairBuffer(
        K=K,
        have=np.zeros((2, K + 2), dtype=bool),
        e=np.zeros((2, K + 2), dtype=np.float64),
        sig=np.zeros((2, K + 2), dtype=np.float64),
        idx=np.zeros((2, K + 2), dtype=np.int64),
        done=np.zeros(K + 2, dtype=bool),
        bits=[np.empty(0, dtype=np.float64) for _ in range(K + 2)],
    )

    guard = 0
    while not (St[0].p < 1 and St[0].wait == 0 and St[1].p < 1 and St[1].wait == 0):
        St, PR = advance(St, PR, 1, P, LL, config=cfg, use_numba=use_numba)
        St, PR = advance(St, PR, 2, P, LL, config=cfg, use_numba=use_numba)
        guard += 1
        if guard > 1_000_000:
            raise RuntimeError("Dekoder macet: informasi sisi tidak konsisten.")

    X = np.asarray(Y, dtype=np.float64).copy()
    for q in range(2):
        M = St[q].M
        rows0 = M[:, 0].astype(np.int64) - 1
        cols0 = M[:, 1].astype(np.int64) - 1
        X[rows0, cols0] = St[q].val

    if K > 0:
        bits = np.concatenate(PR.bits[1 : K + 1])
    else:
        bits = np.empty(0, dtype=np.float64)
    return X, bits


def extract_data(
    Y: np.ndarray,
    side: Union[SideInfo, Any],
    config: Optional[AblationConfig] = None,
    use_numba: bool = True,
) -> Tuple[np.ndarray, np.ndarray]:
    """Recover the original cover image `X` and embedded secret bits from stego image `Y` and `side`.

    Source: `MAF_PPVO/Extract_data.m` (`Extract_data`, lines 1–10).
    Paper reference: Section 3.5 (Data extraction and image recovery: layers 4 -> 1 and LM restoration).

    Indexing note:
    - Layers are processed in reverse order `Level = 4, 3, 2, 1`, while extracted layer bit
      vectors are concatenated in forward order `[bl{1:4}]`.
    - `X(side.lmIdx) = side.lmVal` uses **1-based column-major linear indexing** (`order='F'`).

    Parameters
    ----------
    Y : np.ndarray
        2D `float64` stego image array of shape `(H, W)`.
    side : SideInfo
        Side information struct produced by `embed_data`.
    config : AblationConfig, optional
        Ablation configuration switch. If None, tries to read from `side.config`.
    use_numba : bool, default=True
        Use Numba-accelerated kernel if available.

    Returns
    -------
    X : np.ndarray
        2D `float64` recovered cover image array of shape `(H, W)`.
    bits : np.ndarray
        1D `float64` array of all extracted secret bits across the 4 layers.
    """
    X = np.asarray(Y, dtype=np.float64).copy()
    LL = int(side["LL"] if isinstance(side, dict) else side.LL)
    layers = side["layer"] if isinstance(side, dict) else side.layer
    lmIdx = np.asarray(side["lmIdx"] if isinstance(side, dict) else side.lmIdx, dtype=np.int64).reshape(-1)
    lmVal = np.asarray(side["lmVal"] if isinstance(side, dict) else side.lmVal, dtype=np.float64).reshape(-1)

    if config is None:
        cfg = getattr(side, "config", None)
        if cfg is None and isinstance(side, dict):
            cfg = side.get("config", None)
    else:
        cfg = config
    cfg = resolve_config(cfg)

    bl: List[np.ndarray] = [np.empty(0, dtype=np.float64) for _ in range(4)]
    for Level in (4, 3, 2, 1):
        X, bl[Level - 1] = extract_layer(X, Level, layers[Level - 1], LL, config=cfg, use_numba=use_numba)

    bits = np.concatenate(bl)
    if lmIdx.size > 0:
        flat_f = X.ravel(order="F")
        flat_f[lmIdx - 1] = lmVal
        X = flat_f.reshape(X.shape, order="F")

    return X, bits


# MATLAB-named alias
Extract_data = extract_data
