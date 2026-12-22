"""Layer extraction, global sorting, and Multi-Attribute Fusion (MAF) context selection.

Sources:
- `MAF_PPVO/get_some_matrix_Eight_neighborhood.m` (lines 1–99)
- `MAF_PPVO/sort_layer.m` (lines 1–23)
- `MAF_PPVO/ctx_order.m` (lines 1–36)
- `MAF_PPVO/ctx_bounds.m` (lines 1–23)
"""

from __future__ import annotations

from typing import Optional, Tuple

import numpy as np

from maf_ppvo._numba_kernels import HAS_NUMBA, ctx_bounds_numba, ctx_order_numba
from maf_ppvo.config import ALPHA_FORMULAS, PREDICTOR_MODES, AblationConfig, resolve_config
from maf_ppvo.io_utils import matlab_round


def get_some_matrix_eight_neighborhood(
    to_be_processed_img: np.ndarray,
    level: int,
    predictor_mode: str = "fusion",
    alpha_formula: str = "matlab",
) -> np.ndarray:
    """Extract target pixels, multi-predictor fusion predictions, complexities, and 13-D features for a layer.

    Source: `MAF_PPVO/get_some_matrix_Eight_neighborhood.m` (lines 1–99).
    Paper references:
    - Section 2.1, Section 3.1, Fig. 2 & Fig. 3 (4-layer partition & 16 contextual neighbors)
    - Section 3.1, Equations (5)–(10) (4-directional predictions, gradients, AWP, TMP, fusion weight alpha)
    - Section 3.1, Equation (11) (local texture complexity vartheta from 40 adjacent pairs)
    - Section 3.2, Equation (12) (13-dimensional feature vector F(x))

    Indexing note:
    - `level` is 1-based (`1, 2, 3, 4`).
    - MATLAB loops `for i = 3 : height - 2` and `for j = 3 : width - 2` (1-based inclusive),
      storing 1-based row `i` in column 0 (`inf_matrix(k, 1)`) and 1-based col `j` in
      column 1 (`inf_matrix(k, 2)`). We preserve 1-based `(i, j)` in columns `0` and `1`
      of the returned matrix so all intermediate arrays match MATLAB element-for-element.
    - In TMP (`get_some_matrix_Eight_neighborhood.m` line 66), `v(2:7)` (1-based inclusive)
      selects elements at 0-based indices `1..6` (`v[1:7]`).

    Parameters
    ----------
    to_be_processed_img : np.ndarray
        2D `float64` image array of shape `(height, width)`.
    level : int
        Layer index in `{1, 2, 3, 4}` (1-based).
    predictor_mode : {"fusion", "awp", "tmp", "average"}, default "fusion"
        Ablation switch (`AblationConfig.predictor_mode`). `"fusion"` is the baseline
        (MATLAB lines 69–75, Eq. 9–10); `"awp"` uses `round(predDir)` (lines 57–61, Eq. 7–8);
        `"tmp"` uses `round(predTrim)` (lines 65–66); `"average"` uses `MeV = round(mean(P1..P8))`
        (line 41). Only column 3 (`pred`) changes.
    alpha_formula : {"matlab", "paper"}, default "matlab"
        Ablation switch for fusion coefficient alpha (`AblationConfig.alpha_formula`).
        `"matlab"` uses `(Gavg - Gmin) / (Gavg + eps)`; `"paper"` uses Eq. (10)
        `Gavg / (Gavg + Gmin + eps)` with `eps = 1.0`.

    Returns
    -------
    np.ndarray
        2D `float64` matrix of shape `(K, 18)` (`[inf_matrix, F]`), where:
        - col 0: 1-based row index `i`
        - col 1: 1-based col index `j`
        - col 2: target pixel value `to_be_processed_img(i, j)`
        - col 3: rounded fused prediction `pred` (Eq. 9–10, discrepancy D-01)
        - col 4: local texture complexity `vartheta` (Eq. 11)
        - cols 5..17: 13-D feature vector `[P1..P8, MeV, Ph, Pv, Pd1, Pd2]` (Eq. 12, discrepancy D-03)
    """
    img = np.asarray(to_be_processed_img, dtype=np.float64)
    height, width = img.shape
    if predictor_mode not in PREDICTOR_MODES:
        raise ValueError(f"predictor_mode must be one of {PREDICTOR_MODES}, got {predictor_mode!r}")
    if alpha_formula not in ALPHA_FORMULAS:
        raise ValueError(f"alpha_formula must be one of {ALPHA_FORMULAS}, got {alpha_formula!r}")

    La = int(np.fmod(level - 1, 2))
    Lb = int(np.floor((level - 1) / 2.0))

    # 1-based i in 3..height-2 with rem(i, 2) == La
    i_1based = np.arange(3, height - 1, dtype=np.int64)
    i_1based = i_1based[(i_1based % 2) == La]
    # 1-based j in 3..width-2 with rem(j, 2) == Lb
    j_1based = np.arange(3, width - 1, dtype=np.int64)
    j_1based = j_1based[(j_1based % 2) == Lb]

    # Outer loop is i (rows), inner loop is j (cols) -> row-major meshgrid (indexing='ij')
    ii_1, jj_1 = np.meshgrid(i_1based, j_1based, indexing="ij")
    i_flat = ii_1.ravel(order="C")
    j_flat = jj_1.ravel(order="C")
    K = i_flat.size

    if K == 0:
        return np.zeros((0, 18), dtype=np.float64)

    # Convert to 0-based indices for numpy array indexing
    r = i_flat - 1
    c = j_flat - 1

    P1 = img[r - 1, c]
    P2 = img[r, c - 1]
    P3 = img[r + 1, c]
    P4 = img[r, c + 1]
    P5 = img[r - 1, c - 1]
    P6 = img[r + 1, c - 1]
    P7 = img[r + 1, c + 1]
    P8 = img[r - 1, c + 1]
    P9 = img[r - 2, c - 1]
    P10 = img[r - 1, c - 2]
    P11 = img[r + 1, c - 2]
    P12 = img[r + 2, c - 1]
    P13 = img[r + 2, c + 1]
    P14 = img[r + 1, c + 2]
    P15 = img[r - 1, c + 2]
    P16 = img[r - 2, c + 1]

    # Line 41: MeV = round(mean([P1,P2,P3,P4,P5,P6,P7,P8]))
    MeV = matlab_round((P1 + P2 + P3 + P4 + P5 + P6 + P7 + P8) / 8.0)

    # Lines 44–48: Four-way prediction (Eq. 5)
    b = P1
    d = P2
    g = P3
    e = P4
    a = P5
    f = P6
    h = P7
    c_nb = P8

    Ph = (d + e) / 2.0
    Pv = (b + g) / 2.0
    Pd1 = (a + h) / 2.0
    Pd2 = (c_nb + f) / 2.0

    # Lines 51–54: Four direction gradient (Eq. 6)
    Gh = np.abs(d - e)
    Gv = np.abs(b - g)
    Gd1 = np.abs(a - h)
    Gd2 = np.abs(c_nb - f)

    # Lines 57–61: Anti-gradient weight & Direction weighted prediction (Eq. 7 & Eq. 8)
    eps = 1.0
    w_h = 1.0 / (Gh + eps)
    w_v = 1.0 / (Gv + eps)
    w_d1 = 1.0 / (Gd1 + eps)
    w_d2 = 1.0 / (Gd2 + eps)

    w_sum = w_h + w_v + w_d1 + w_d2
    predDir = (w_h * Ph + w_v * Pv + w_d1 * Pd1 + w_d2 * Pd2) / w_sum

    # Lines 65–66: Trimmed Mean (sort [a,b,c,d,e,f,g,h], mean of v(2:7))
    neighbors8 = np.stack([a, b, c_nb, d, e, f, g, h], axis=1)
    v = np.sort(neighbors8, axis=1, kind="stable")
    predTrim = np.sum(v[:, 1:7], axis=1) / 6.0

    # Lines 69–75: Adaptive fusion weight & Final predicted value (Eq. 9 & Eq. 10, D-01)
    grads = np.stack([Gh, Gv, Gd1, Gd2], axis=1)
    Gmin = np.min(grads, axis=1)
    Gavg = (Gh + Gv + Gd1 + Gd2) / 4.0
    if alpha_formula == "paper":
        # Paper Sec. 3.1, Eq. (10): alpha = Gavg / (Gavg + Gmin + eps)
        alpha = Gavg / (Gavg + Gmin + eps)
    else:
        # MATLAB baseline: alpha = (Gavg - Gmin) / (Gavg + eps)
        alpha = (Gavg - Gmin) / (Gavg + eps)
    alpha = np.clip(alpha, 0.0, 1.0)

    if predictor_mode == "fusion":
        pred = matlab_round(alpha * predDir + (1.0 - alpha) * predTrim)
    elif predictor_mode == "awp":
        # Ablation A1: anti-gradient weighted predictor only (Eq. 7–8), `pred = round(predDir)`
        pred = matlab_round(predDir)
    elif predictor_mode == "tmp":
        # Ablation A2: trimmed-mean predictor only, `pred = round(predTrim)`
        pred = matlab_round(predTrim)
    elif predictor_mode == "average":
        # Ablation A0: simple 8-neighbor average predictor, `pred = round(mean(P1..P8))`
        pred = MeV
    else:
        raise ValueError(f"Unknown predictor_mode: {predictor_mode!r}")

    # Lines 86–87: Local texture complexity (Eq. 11)
    complexity = (
        np.abs(P9 - P16)
        + np.abs(P10 - P5)
        + np.abs(P5 - P1)
        + np.abs(P1 - P8)
        + np.abs(P8 - P15)
        + np.abs(P2 - P4)
        + np.abs(P11 - P6)
        + np.abs(P6 - P3)
        + np.abs(P3 - P7)
        + np.abs(P7 - P14)
        + np.abs(P12 - P13)
        + np.abs(P10 - P11)
        + np.abs(P9 - P5)
        + np.abs(P5 - P2)
        + np.abs(P2 - P6)
        + np.abs(P6 - P12)
        + np.abs(P1 - P3)
        + np.abs(P16 - P8)
        + np.abs(P8 - P4)
        + np.abs(P4 - P7)
        + np.abs(P7 - P13)
        + np.abs(P15 - P14)
        + np.abs(P9 - P10)
        + np.abs(P16 - P1)
        + np.abs(P1 - P2)
        + np.abs(P2 - P11)
        + np.abs(P8 - P6)
        + np.abs(P15 - P4)
        + np.abs(P4 - P3)
        + np.abs(P3 - P12)
        + np.abs(P14 - P13)
        + np.abs(P16 - P15)
        + np.abs(P9 - P1)
        + np.abs(P1 - P4)
        + np.abs(P4 - P14)
        + np.abs(P5 - P7)
        + np.abs(P10 - P2)
        + np.abs(P2 - P3)
        + np.abs(P3 - P13)
        + np.abs(P11 - P12)
    )

    out = np.empty((K, 18), dtype=np.float64)
    out[:, 0] = i_flat.astype(np.float64)
    out[:, 1] = j_flat.astype(np.float64)
    out[:, 2] = img[r, c]
    out[:, 3] = pred
    out[:, 4] = complexity
    out[:, 5] = P1
    out[:, 6] = P2
    out[:, 7] = P3
    out[:, 8] = P4
    out[:, 9] = P5
    out[:, 10] = P6
    out[:, 11] = P7
    out[:, 12] = P8
    out[:, 13] = MeV
    out[:, 14] = Ph
    out[:, 15] = Pv
    out[:, 16] = Pd1
    out[:, 17] = Pd2
    return out


# MATLAB-named alias
get_some_matrix_Eight_neighborhood = get_some_matrix_eight_neighborhood


def sort_layer(M: np.ndarray) -> np.ndarray:
    """Globally sort a layer matrix by predicted value and alternating complexity order.

    Source: `MAF_PPVO/sort_layer.m` (lines 1–23).
    Paper reference: Section 3.1 (page 4, last paragraph: global sorting).

    Indexing & discrepancy notes:
    - Column 3 (0-based) is `M(:, 4)` (predicted value `pred`).
    - Column 4 (0-based) is `M(:, 5)` (local complexity `vartheta`).
    - `sortrows([M(seg,5) (1:m)'], [-1 2])` sorts descending by complexity while
      breaking ties in ascending order of local index `1:m`; `np.argsort(-M[seg, 4], kind='stable')`
      replicates this behavior identically.
    - Discrepancy D-04: The loop `for i = 2:n` only sorts `mark:i-1` when `M(i,4) ~= M(i-1,4)`,
      so the final segment `mark:n` is left in its initial index order, matching MATLAB.

    Parameters
    ----------
    M : np.ndarray
        2D `float64` matrix of shape `(n, 18)` (`[inf5, F]`).

    Returns
    -------
    np.ndarray
        Globally sorted 2D `float64` matrix of shape `(n, 18)`.
    """
    M_arr = np.asarray(M, dtype=np.float64)
    n = M_arr.shape[0]
    if n == 0:
        return M_arr.copy()

    o = np.argsort(M_arr[:, 3], kind="stable")
    M_out = M_arr[o, :].copy()

    mark = 0
    d = 1
    for i in range(1, n):
        if M_out[i, 3] != M_out[i - 1, 3]:
            seg = slice(mark, i)
            if d == 1:
                s = np.argsort(M_out[seg, 4], kind="stable")
            else:
                s = np.argsort(-M_out[seg, 4], kind="stable")
            M_out[seg, :] = M_out[seg, :][s, :]
            mark = i
            d = -d

    return M_out


def ctx_order(
    M: np.ndarray,
    val: np.ndarray,
    i: int,
    LL: int,
    use_numba: bool = True,
    config: Optional[AblationConfig] = None,
) -> Tuple[np.ndarray, np.ndarray]:
    """Rank candidate context pixels using Multi-Attribute Fusion (MAF).

    Source: `MAF_PPVO/ctx_order.m` (lines 1–36).
    Paper references:
    - Section 3.2, paragraph 1 (candidate context window `i+1 : i+L`, `L = 40`)
    - Section 3.2, Equations (12)–(13) (pixel-value similarity `Fd`)
    - Section 3.2, Equation (14) (absolute prediction-value difference `DAA`)
    - Section 3.2, Equation (15) (absolute local complexity difference `CPAA`)
    - Section 3.2, Equation (16) (multi-attribute fusion `D = 0.4*Fd + 0.4*DAA + 0.2*CPAA`, Fig. 4–5)

    Indexing & discrepancy notes:
    - `i` is a **1-based** index into `M` and `val` (`1 <= i <= size(M, 1) - LL`), matching
      MATLAB's `i` / `p` (`SeqIdx` and `last`).
    - Target row in 0-based indexing is `i - 1`; candidate window `w = i+1 : i+LL` (1-based
      inclusive) maps to 0-based slice `slice(i, i + LL)`.
    - `M(:, 6:end)` (1-based) maps to `M[:, 5:]` (0-based, 13 columns).
    - `M(:, 4)` and `M(:, 5)` (1-based) map to `M[:, 3]` and `M[:, 4]` (0-based).
    - Discrepancy D-05: Min-max normalization has no `eps` denominator guard; `0/0 -> NaN`
      is preserved via `np.errstate(divide='ignore', invalid='ignore')`.

    Parameters
    ----------
    M : np.ndarray
        Globally sorted layer matrix of shape `(N, 18)`.
    val : np.ndarray
        1D array of shape `(N,)` (or `(N, 1)`) containing current pixel intensities.
    i : int
        1-based index of the current target pixel (`1 <= i <= N - LL`).
    LL : int
        Context search range (`40`).
    use_numba : bool, default=True
        Use Numba-accelerated kernel if available (proven `np.array_equal` to loop version).
    config : AblationConfig, optional
        Ablation switches; `None` == baseline. Uses `config.lambdas` (Eq. 16, `ctx_order.m`
        line 26; a zero weight omits its term) and `config.use_maf` (`False` returns the
        window `i+1 .. i+LL` in global-sequence order, skipping lines 11–30).

    Returns
    -------
    c : np.ndarray
        1D `float64` array of shape `(LL,)` with candidate pixel values ordered by `D` ascending.
    cp : np.ndarray
        1D `float64` array of shape `(LL,)` with candidate complexities ordered by `D` ascending.
    """
    cfg = resolve_config(config)
    lam_fd, lam_daa, lam_cpaa = cfg.lambdas
    val_1d = np.asarray(val, dtype=np.float64).reshape(-1)
    if use_numba and HAS_NUMBA:
        return ctx_order_numba(M, val_1d, int(i), int(LL), lam_fd, lam_daa, lam_cpaa, cfg.use_maf)

    idx0 = i - 1
    w = slice(i, i + LL)

    if not cfg.use_maf:
        # Ablation B1: no MAF ranking, context = next LL pixels of the sorted sequence.
        return val_1d[w].copy(), M[w, 4].copy()

    diff_F = M[w, 5:] - M[idx0, 5:]
    Fd = np.sqrt(np.sum(diff_F * diff_F, axis=1))
    DAA = np.abs(M[idx0, 3] - val_1d[w])
    CPAA = np.abs(M[idx0, 4] - M[w, 4])

    with np.errstate(divide="ignore", invalid="ignore"):
        Fd = (Fd - np.min(Fd)) / (np.max(Fd) - np.min(Fd))
        DAA = (DAA - np.min(DAA)) / (np.max(DAA) - np.min(DAA))
        CPAA = (CPAA - np.min(CPAA)) / (np.max(CPAA) - np.min(CPAA))

    # Eq. (16) with configurable weights, summed left-to-right (`0.0 + x == x` exactly, so the
    # baseline equals the former literal `0.4 * Fd + 0.4 * DAA + 0.2 * CPAA` bit-for-bit).
    D = np.zeros(Fd.shape, dtype=np.float64)
    if lam_fd != 0.0:
        D = D + lam_fd * Fd
    if lam_daa != 0.0:
        D = D + lam_daa * DAA
    if lam_cpaa != 0.0:
        D = D + lam_cpaa * CPAA
    ID = np.argsort(D, kind="stable")

    c = val_1d[w][ID]
    cp = M[w, 4][ID]
    return c, cp


def ctx_bounds(
    M: np.ndarray,
    val: np.ndarray,
    i: int,
    LL: int,
    BN: int,
    t: int,
    use_numba: bool = True,
    config: Optional[AblationConfig] = None,
) -> Tuple[float, float, float]:
    """Compute high/low PPVO prediction bounds (Pmax, Pmin) and context complexity (cpm).

    Source: `MAF_PPVO/ctx_bounds.m` (lines 1–23).
    Paper references:
    - Section 2.1, Equation (1) (if `x_u == x_l`, adjust `x_l = x_l - 1`)
    - Section 3.3, Equation (17) (averages of smallest `t` and largest `t` context pixels, rounded)
    - Discrepancy D-06 (`NO-PAPER-COUNTERPART`): `cpm = (sum(cp(1:BN)) + M(i,5)) / (BN + 1)`

    Indexing note:
    - `i` is a **1-based** row index into `M` and `val` (`M(i, 5)` -> `M[i - 1, 4]`).
    - `c(1:BN)` -> `c[:BN]`.
    - `v(end-t+1:end)` -> `v[BN - t : BN]`; `v(1:t)` -> `v[:t]`.

    Parameters
    ----------
    M : np.ndarray
        Globally sorted layer matrix of shape `(N, 18)`.
    val : np.ndarray
        1D array of current pixel values of length `N`.
    i : int
        1-based index of the current target pixel (`1 <= i <= N - LL`).
    LL : int
        Context search range (`40`).
    BN : int
        Number of selected context pixels `n` (`8..40`).
    t : int
        Number of extreme context pixels averaged (`2..10`).
    use_numba : bool, default=True
        Use Numba-accelerated kernel if available (proven `np.array_equal` to loop version).
    config : AblationConfig, optional
        Ablation switches forwarded to `ctx_order` (`lambdas`, `use_maf`); `None` == baseline.

    Returns
    -------
    Pmax : float
        Upper prediction value `x_u`.
    Pmin : float
        Lower prediction value `x_l`.
    cpm : float
        Mean texture complexity `CP_M` of target pixel and `BN` selected contexts.
    """
    BN_int = int(BN)
    t_int = int(t)
    cfg = resolve_config(config)
    if use_numba and HAS_NUMBA:
        val_1d = np.asarray(val, dtype=np.float64).reshape(-1)
        lam_fd, lam_daa, lam_cpaa = cfg.lambdas
        return ctx_bounds_numba(
            M, val_1d, int(i), int(LL), BN_int, t_int, lam_fd, lam_daa, lam_cpaa, cfg.use_maf
        )

    c, cp = ctx_order(M, val, i, LL, use_numba=False, config=cfg)
    v = np.sort(c[:BN_int], kind="stable")
    Pmax = float(matlab_round(np.mean(v[BN_int - t_int : BN_int])))
    Pmin = float(matlab_round(np.mean(v[:t_int])))
    if Pmax == Pmin:
        Pmin = Pmin - 1.0
    cpm = float((np.sum(cp[:BN_int], dtype=np.float64) + M[i - 1, 4]) / (BN_int + 1.0))
    return Pmax, Pmin, cpm


def get_some_matrix(
    to_be_processed_img: np.ndarray,
    level: int,
) -> Tuple[np.ndarray, np.ndarray]:
    """[LEGACY / UNUSED] Extract layer matrix and 18-D features using Warped Distance prediction.

    Source: `MAF_PPVO/get_some_matrix.m` (lines 1–112).
    Paper reference: Section 2.1 (Related work: Non-local PPVO, Fan et al., 2025).
    Status: Legacy (unused in active `main.m -> Embed_data -> Extract_data` pipeline;
    superseded by `get_some_matrix_eight_neighborhood`).

    Parameters
    ----------
    to_be_processed_img : np.ndarray
        2D `float64` image array of shape `(height, width)`.
    level : int
        1-based layer index in `{1, 2, 3, 4}`.

    Returns
    -------
    inf_matrix : np.ndarray
        2D `float64` array of shape `(K, 5)`.
    F : np.ndarray
        2D `float64` array of shape `(K, 18)`.
    """
    img = np.asarray(to_be_processed_img, dtype=np.float64)
    height, width = img.shape
    max_k = (height * width) // 4
    inf_matrix = np.zeros((max_k, 5), dtype=np.float64)
    F = np.zeros((max_k, 18), dtype=np.float64)

    k = 0
    a = int(np.fmod(level - 1, 2))
    b = int(np.floor((level - 1) / 2.0))

    c = 2.0
    s1 = 0.5
    gama = 0.2
    k_Euclid = 0.5
    sqrt2 = np.sqrt(2.0)

    for i in range(3, height - 1):
        for j in range(3, width - 1):
            if (i % 2 == a) and (j % 2 == b):
                r = i - 1
                col = j - 1
                P1 = img[r - 1, col]
                P2 = img[r, col - 1]
                P3 = img[r + 1, col]
                P4 = img[r, col + 1]
                P5 = img[r - 1, col - 1]
                P6 = img[r + 1, col - 1]
                P7 = img[r + 1, col + 1]
                P8 = img[r - 1, col + 1]
                P9 = img[r - 2, col - 1]
                P10 = img[r - 1, col - 2]
                P11 = img[r + 1, col - 2]
                P12 = img[r + 2, col - 1]
                P13 = img[r + 2, col + 1]
                P14 = img[r + 1, col + 2]
                P15 = img[r - 1, col + 2]
                P16 = img[r - 2, col + 1]

                A1 = (abs(P4 - P9) - abs(P1 - P14)) / 255.0
                A2 = (abs(P3 - P10) - abs(P13 - P2)) / 255.0
                A3 = (abs(P2 - P16) - abs(P11 - P1)) / 255.0
                A4 = (abs(P3 - P15) - abs(P12 - P4)) / 255.0

                A5 = (abs(P2 - P9) - abs(P12 - P2)) / 255.0
                A6 = (abs(P4 - P16) - abs(P13 - P4)) / 255.0
                A7 = (abs(P1 - P10) - abs(P15 - P1)) / 255.0
                A8 = (abs(P3 - P11) - abs(P14 - P3)) / 255.0

                S1 = s1 - c * A1 * (s1 - 1.0)
                S2 = s1 - c * A2 * (s1 - 1.0)
                S3 = s1 - c * A3 * (s1 - 1.0)
                S4 = s1 - c * A4 * (s1 - 1.0)

                S5 = s1 - c * A5 * (s1 - 1.0)
                S6 = s1 - c * A6 * (s1 - 1.0)
                S7 = s1 - c * A7 * (s1 - 1.0)
                S8 = s1 - c * A8 * (s1 - 1.0)

                denom1 = 1.0 - (S4 - S3) * (S2 - S1)
                s_ = (S1 + (S2 - S1) * S3) / denom1
                t_ = (S3 + (S4 - S3) * S1) / denom1
                s_ = s_ * sqrt2
                t_ = t_ * sqrt2

                denom2 = 1.0 - (S8 - S7) * (S6 - S5)
                a_ = (S5 + (S6 - S5) * S7) / denom2
                b_ = (S7 + (S8 - S7) * S5) / denom2

                H_l = 1.0 / np.sqrt(1.0 + gama * (abs(P1 - P10) + abs(P3 - P11)))
                H_r = 1.0 / np.sqrt(1.0 + gama * (abs(P1 - P15) + abs(P3 - P14)))
                V_u = 1.0 / np.sqrt(1.0 + gama * (abs(P2 - P9) + abs(P4 - P16)))
                V_l = 1.0 / np.sqrt(1.0 + gama * (abs(P2 - P12) + abs(P4 - P13)))
                U_45 = 1.0 / np.sqrt(1.0 + gama * (abs(P1 - P16) + abs(P4 - P15)))
                U_135 = 1.0 / np.sqrt(1.0 + gama * (abs(P1 - P9) + abs(P2 - P10)))
                L_45 = 1.0 / np.sqrt(1.0 + gama * (abs(P2 - P11) + abs(P3 - P12)))
                L_135 = 1.0 / np.sqrt(1.0 + gama * (abs(P3 - P13) + abs(P4 - P14)))

                w_hl = H_l * (1.0 - b_)
                w_hr = H_r * b_
                w_vu = V_u * (1.0 - a_)
                w_vl = V_l * a_
                w_u135 = U_135 * (sqrt2 - s_) * k_Euclid
                w_l135 = L_135 * s_ * k_Euclid
                w_l45 = L_45 * t_ * k_Euclid
                w_u45 = U_45 * (sqrt2 - t_) * k_Euclid

                D = w_hl + w_hr + w_vu + w_vl + w_u45 + w_u135 + w_l45 + w_l135
                pred = float(
                    matlab_round(
                        (
                            w_hl * P2
                            + w_hr * P4
                            + w_vu * P1
                            + w_vl * P3
                            + w_u45 * P8
                            + w_u135 * P5
                            + w_l45 * P6
                            + w_l135 * P7
                        )
                        / D
                    )
                )

                inf_matrix[k, 0] = float(i)
                inf_matrix[k, 1] = float(j)
                inf_matrix[k, 2] = img[r, col]
                inf_matrix[k, 3] = pred
                inf_matrix[k, 4] = (
                    abs(P10 - P5)
                    + abs(P5 - P1)
                    + abs(P1 - P8)
                    + abs(P8 - P15)
                    + abs(P11 - P6)
                    + abs(P6 - P3)
                    + abs(P3 - P7)
                    + abs(P7 - P14)
                    + abs(P9 - P5)
                    + abs(P5 - P2)
                    + abs(P2 - P6)
                    + abs(P6 - P12)
                    + abs(P16 - P8)
                    + abs(P8 - P4)
                    + abs(P4 - P7)
                    + abs(P7 - P12)
                    + abs(P9 - P10)
                    + abs(P16 - P1)
                    + abs(P1 - P2)
                    + abs(P2 - P11)
                    + abs(P15 - P4)
                    + abs(P4 - P3)
                    + abs(P3 - P12)
                    + abs(P14 - P13)
                    + abs(P16 - P15)
                    + abs(P9 - P1)
                    + abs(P1 - P4)
                    + abs(P4 - P14)
                    + abs(P10 - P2)
                    + abs(P2 - P3)
                    + abs(P3 - P13)
                    + abs(P11 - P12)
                )

                p_list = [P1, P2, P3, P4, P5, P6, P7, P8, P9, P10, P11, P12, P13, P14, P15, P16]
                MeV = sum(p_list[:8]) / 8.0
                GMea = sum(p_list) / 16.0
                F[k, :16] = p_list
                F[k, 16] = MeV
                F[k, 17] = GMea
                k += 1

    return inf_matrix[:k, :], F[:k, :]




