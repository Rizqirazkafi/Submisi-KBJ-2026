"""PPVO prediction error calculation and parameter optimization (n*, t*).

Sources:
- `MAF_PPVO/predit_DC.m` (lines 1–30)
- `MAF_PPVO/Select_Calculate_predicted.m` (lines 1–60)
- `MAF_PPVO/Calculate_predicted.m` (lines 1–26)
"""

from __future__ import annotations

from typing import Optional, Sequence, Set, Tuple

import numpy as np

from maf_ppvo._numba_kernels import (
    HAS_NUMBA,
    calculate_predicted_numba,
    predit_dc_numba,
)
from maf_ppvo.config import AblationConfig, resolve_config
from maf_ppvo.io_utils import matlab_round
from maf_ppvo.layers import ctx_bounds, ctx_order, sort_layer


def predit_dc(
    inf5: np.ndarray,
    LL: int,
    F: np.ndarray,
    use_numba: bool = True,
    config: Optional[AblationConfig] = None,
    candidate_n: Optional[Sequence[int]] = None,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, int, np.ndarray]:
    """Evaluate prediction errors and context complexities across all 39 candidate (n, t) pairs.

    Source: `MAF_PPVO/predit_DC.m` (lines 1–30).
    Paper references:
    - Section 3.3, Equation (17) (order-statistic mean bounds `Pmax`, `Pmin`)
    - Section 3.3, Equation (19) (candidate grid search over `n` and `t`)
    - Discrepancy D-07: `TP = min(j1 / 2, 10)` restricts `t` to `{2, 4, 6, 8, 10}` (max 10,
      giving `k = 39` candidate pairs stored in columns `0..38` of size-100 arrays).

    Indexing note:
    - `i` iterates `1 .. L - LL` (1-based) and is passed to `ctx_order(M, val, i, LL)`.
    - `M(i, 3)` -> `M[i - 1, 2]`; `M(i, 5)` -> `M[i - 1, 4]`.
    - `Num_ER` has shape `(100,)` (matching MATLAB `1 x 100`), `NC` has shape `(2, 100)`,
      `ERR` and `CP_M` have shape `(L - LL, 100)`.

    Parameters
    ----------
    inf5 : np.ndarray
        2D array of shape `(L, 5)` (first 5 columns of `info8` for odd or even subsequence).
    LL : int
        Context search range (`40`).
    F : np.ndarray
        2D array of shape `(L, 13)` (feature columns `6:18` of `info8`).
    config : AblationConfig, optional
        Ablation switches (`lambdas`, `use_maf`) forwarded to the MAF context ordering;
        `None` == baseline.

    Returns
    -------
    ERR : np.ndarray
        2D `float64` array of shape `(L - LL, 100)` containing prediction errors.
    CP_M : np.ndarray
        2D `float64` array of shape `(L - LL, 100)` containing context complexities.
    Num_ER : np.ndarray
        1D `float64` array of shape `(100,)` containing counts of valid errors per candidate.
    k : int
        Number of evaluated `(n, t)` combinations (`39` when `L > LL`, else `0`).
    NC : np.ndarray
        2D `float64` array of shape `(2, 100)` where row 0 is `j1` (`n`) and row 1 is `j2` (`t`).
    """
    M = sort_layer(np.hstack([inf5, F]))
    cfg = resolve_config(config)
    if candidate_n is not None:
        n_values = tuple(int(x) for x in candidate_n)
    else:
        n_values = getattr(cfg, "effective_n_values", (8, 12, 16, 20, 24, 28, 32, 36, 40))
    t_max = int(getattr(cfg, "t_max", 10))
    n_arr = np.array(n_values, dtype=np.int64)

    if use_numba and HAS_NUMBA:
        lam_fd, lam_daa, lam_cpaa = cfg.lambdas
        ERR, CP_M, Num_ER, k, NC = predit_dc_numba(
            M, int(LL), lam_fd, lam_daa, lam_cpaa, cfg.use_maf, n_arr, t_max
        )
        return ERR, CP_M, Num_ER, int(k), NC

    L = M.shape[0]
    val = M[:, 2]
    n_targets = max(L - LL, 0)

    n_candidates = 0
    for j1 in n_values:
        tp = min(j1 // 2, t_max)
        if tp >= 2:
            n_candidates += tp // 2
    max_cols = max(100, n_candidates)

    ERR = np.zeros((n_targets, max_cols), dtype=np.float64)
    CP_M = np.zeros((n_targets, max_cols), dtype=np.float64)
    Num_ER = np.zeros(max_cols, dtype=np.float64)
    NC = np.zeros((2, max_cols), dtype=np.float64)
    k = 0

    for i in range(1, n_targets + 1):
        c, cp = ctx_order(M, val, i, LL, use_numba=False, config=cfg)
        PP = M[i - 1, 2]
        m_i_5 = M[i - 1, 4]
        k = 0
        for j1 in n_values:
            TP = min(j1 // 2, t_max)
            v = np.sort(c[:j1], kind="stable")
            cpm_val = (np.sum(cp[:j1], dtype=np.float64) + m_i_5) / (j1 + 1.0)
            for j2 in range(2, TP + 1, 2):
                col = k
                k += 1
                NC[0, col] = float(j1)
                NC[1, col] = float(j2)
                Pmax = float(matlab_round(np.mean(v[j1 - j2 : j1])))
                Pmin = float(matlab_round(np.mean(v[:j2])))
                if Pmax == Pmin:
                    Pmin = Pmin - 1.0
                if PP >= Pmax:
                    row_idx = int(Num_ER[col])
                    Num_ER[col] = row_idx + 1
                    ERR[row_idx, col] = PP - Pmax
                    CP_M[row_idx, col] = cpm_val
                elif PP <= Pmin:
                    row_idx = int(Num_ER[col])
                    Num_ER[col] = row_idx + 1
                    ERR[row_idx, col] = Pmin - PP
                    CP_M[row_idx, col] = cpm_val

    return ERR, CP_M, Num_ER, k, NC


# MATLAB-named alias
predit_DC = predit_dc


def select_calculate_predicted(
    resorted_pre_sorted_inf_matrix: np.ndarray,
    F: np.ndarray,
    LL: int,
    Serit_L: int,
    use_numba: bool = True,
    config: Optional[AblationConfig] = None,
    candidate_n: Optional[Sequence[int]] = None,
    allowed_pairs: Optional[Set[Tuple[int, int]]] = None,
) -> Tuple[int, int, float]:
    """Select optimal prediction parameters (n*, t*) = (BN, BTP) on Layer 1.

    Source: `MAF_PPVO/Select_Calculate_predicted.m` (lines 1–60).
    Paper references:
    - Section 3.3, Equations (18)–(19), Fig. 7 (odd/even split & EPER optimization)
    - Discrepancy D-08:
      1. `FsubER` and `BsubER` are sorted by `FsubCP` and `BsubCP` ascending before
         finding effective errors.
      2. `[FVAl, FEID] = find(-1 < FsubER & FsubER < 2)` returns 1-based row indices
         of errors in `{0, 1}` (since `FsubER >= 0`).
      3. For `CL = min(len(FVAl), len(BVAl)) > Serit_L`, `ACC = (Serit_L * 2) / (FSLL + BSLL)`
         where `FSLL = FVAl(Serit_L)` (1-based) is the 1-based position of the `Serit_L`-th
         effective error.
      4. If no candidate satisfies `CL > Serit_L` (`BACC == -inf`), fallback picks the first
         candidate maximizing `Num_CL`.

    Indexing note:
    - `odd = 1:2:row` -> `0::2`; `even = 2:2:row` -> `1::2`.
    - `FVAl` contains 1-based indices (`np.flatnonzero(...) + 1`), and `FVAl(Serit_L)` (1-based)
      is accessed at 0-based index `int(Serit_L) - 1`.

    Parameters
    ----------
    resorted_pre_sorted_inf_matrix : np.ndarray
        2D array `inf5` of shape `(row, 5)`.
    F : np.ndarray
        2D feature array of shape `(row, 13)`.
    LL : int
        Context search range (`40`).
    Serit_L : int
        Target payload per layer (`Pylod = ceil(purecapacity / 4)`).
    config : AblationConfig, optional
        Ablation switches forwarded to `predit_dc`; `None` == baseline.

    Returns
    -------
    BN : int
        Selected context size `n*`.
    BTP : int
        Selected extreme-pixel count `t*`.
    BACC : float
        Maximum `ACC` value achieved (or `-inf` if fallback triggered).
    """
    cfg = resolve_config(config)
    if cfg.fixed_n is not None and cfg.fixed_t is not None:
        return int(cfg.fixed_n), int(cfg.fixed_t), float("nan")

    inf5 = np.asarray(resorted_pre_sorted_inf_matrix, dtype=np.float64)
    F_arr = np.asarray(F, dtype=np.float64)
    serit_int = int(Serit_L)

    odd = slice(0, None, 2)
    even = slice(1, None, 2)

    FERR, FCP_M, FNum_ER, k, NC = predit_dc(
        inf5[odd, :], LL, F_arr[odd, :], use_numba=use_numba, config=config, candidate_n=candidate_n
    )
    BERR, BCP_M, BNum_ER, k, NC = predit_dc(
        inf5[even, :], LL, F_arr[even, :], use_numba=use_numba, config=config, candidate_n=candidate_n
    )

    max_k = max(100, k)
    Num_ACC = np.zeros(max_k, dtype=np.float64)
    Num_CL = np.zeros(max_k, dtype=np.float64)
    BACC = -np.inf
    BN = 0
    BTP = 0

    for j3 in range(k):
        cand_n = int(NC[0, j3])
        cand_t = int(NC[1, j3])
        if allowed_pairs is not None and (cand_n, cand_t) not in allowed_pairs:
            continue

        f_num = int(FNum_ER[j3])
        b_num = int(BNum_ER[j3])

        FsubER = FERR[:f_num, j3]
        FsubCP = FCP_M[:f_num, j3]

        BsubER = BERR[:b_num, j3]
        BsubCP = BCP_M[:b_num, j3]

        FCP_ID = np.argsort(FsubCP, kind="stable")
        FsubER = FsubER[FCP_ID]

        BCP_ID = np.argsort(BsubCP, kind="stable")
        BsubER = BsubER[BCP_ID]

        # 1-based row indices from MATLAB `[FVAl, FEID] = find(-1 < FsubER & FsubER < 2)`
        FVAl = np.flatnonzero((-1.0 < FsubER) & (FsubER < 2.0)) + 1
        BVAl = np.flatnonzero((-1.0 < BsubER) & (BsubER < 2.0)) + 1

        CL = min(FVAl.size, BVAl.size)
        Num_CL[j3] = float(CL)

        if CL > serit_int:
            FSLL = float(FVAl[serit_int - 1])
            BSLL = float(BVAl[serit_int - 1])
            ACC = (serit_int * 2.0) / (FSLL + BSLL)
            Num_ACC[j3] = ACC
            if ACC > BACC:
                BACC = float(ACC)
                BN = cand_n
                BTP = cand_t

    if BACC == -np.inf:
        # Fallback: pick candidate with largest CL among allowed candidates
        best_cl = -1.0
        best_j3 = -1
        for j3 in range(k):
            cand_n = int(NC[0, j3])
            cand_t = int(NC[1, j3])
            if allowed_pairs is not None and (cand_n, cand_t) not in allowed_pairs:
                continue
            if Num_CL[j3] > best_cl:
                best_cl = Num_CL[j3]
                best_j3 = j3

        if best_j3 >= 0:
            BN = int(NC[0, best_j3])
            BTP = int(NC[1, best_j3])
        else:
            CId = int(np.argmax(Num_CL))
            BN = int(NC[0, CId])
            BTP = int(NC[1, CId])

    return BN, BTP, float(BACC)


# MATLAB-named alias
Select_Calculate_predicted = select_calculate_predicted


def calculate_predicted(
    inf_matrix: np.ndarray,
    F: np.ndarray,
    LL: int,
    BN: int,
    BTP: int,
    use_numba: bool = True,
    config: Optional[AblationConfig] = None,
) -> Tuple[
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
    np.ndarray,
]:
    """Calculate PPVO predictions, prediction errors, modification signs, sequence indices, and CP_M keys.

    Source: `MAF_PPVO/Calculate_predicted.m` (lines 1–26).
    Paper references:
    - Section 2.1, Equation (2) (PPVO prediction error calculation outside `(x_l, x_u)`)
    - Section 3.3, Equation (17) (order-statistic mean bounds `Pmax`, `Pmin`)
    - Discrepancy D-06 & D-09: `ERR >= 0` is stored in global sequence order along with
      `Sig_flag` (`+1` for `PP >= Pmax`, `-1` for `PP <= Pmin`), 1-based global index `SeqIdx`,
      and context complexity `Key = CP_M`.

    Indexing note:
    - `i` iterates `1 .. n` (1-based) and is stored directly in `SeqIdx` (1-based) to match
      MATLAB's `SeqIdx`, `last`, and decoder pointer `p`.
    - `ID_OP` stores 1-based `(row, col)` image coordinates from `M(i, 1:2)`.
    - `CP_ID` stores 1-based indices (`np.argsort(CP_M, kind='stable') + 1`).

    Parameters
    ----------
    inf_matrix : np.ndarray
        2D array of shape `(L, 5)` (odd or even half of `info8[:, :5]`).
    F : np.ndarray
        2D array of shape `(L, 13)` (odd or even half of `info8[:, 5:]`).
    LL : int
        Context search range (`40`).
    BN : int
        Selected context size `n*`.
    BTP : int
        Selected extreme-pixel count `t*`.
    use_numba : bool, default=True
        Use Numba-accelerated kernel if available (proven `np.array_equal` to loop version).
    config : AblationConfig, optional
        Ablation switches (`lambdas`, `use_maf`) forwarded to `ctx_bounds`; `None` == baseline.

    Returns
    -------
    Pre_V : np.ndarray
        1D `float64` array of shape `(k,)` containing prediction bounds (`Pmax` or `Pmin`).
    ERR : np.ndarray
        1D `float64` array of shape `(k,)` containing non-negative prediction errors.
    ID_OP : np.ndarray
        2D `float64` array of shape `(k, 2)` containing 1-based `(row, col)` coordinates.
    CP_ID : np.ndarray
        1D `int64` array of shape `(k,)` containing 1-based indices sorting `CP_M` ascending.
    Sig_flag : np.ndarray
        1D `float64` array of shape `(k,)` containing modification directions (`+1.0` or `-1.0`).
    SeqIdx : np.ndarray
        1D `int64` array of shape `(k,)` containing 1-based indices `i` in `M`.
    Key : np.ndarray
        1D `float64` array of shape `(k,)` containing `CP_M` values.
    """
    M = sort_layer(np.hstack([inf_matrix, F]))
    cfg = resolve_config(config)
    if use_numba and HAS_NUMBA:
        lam_fd, lam_daa, lam_cpaa = cfg.lambdas
        Pre_V, ERR, ID_OP, Sig_flag, SeqIdx, CP_M = calculate_predicted_numba(
            M, int(LL), int(BN), int(BTP), lam_fd, lam_daa, lam_cpaa, cfg.use_maf
        )
        CP_ID = np.argsort(CP_M, kind="stable") + 1
        return Pre_V, ERR, ID_OP, CP_ID, Sig_flag, SeqIdx, CP_M

    L = M.shape[0]
    val = M[:, 2]
    n = max(L - LL, 0)

    Pre_V = np.zeros(n, dtype=np.float64)
    ERR = np.zeros(n, dtype=np.float64)
    ID_OP = np.zeros((n, 2), dtype=np.float64)
    Sig_flag = np.zeros(n, dtype=np.float64)
    SeqIdx = np.zeros(n, dtype=np.int64)
    CP_M = np.zeros(n, dtype=np.float64)

    k = 0
    for i in range(1, n + 1):
        Pmax, Pmin, cpm = ctx_bounds(M, val, i, LL, BN, BTP, use_numba=False, config=cfg)
        PP = val[i - 1]
        if PP >= Pmax:
            Pre_V[k] = Pmax
            ERR[k] = PP - Pmax
            Sig_flag[k] = 1.0
        elif PP <= Pmin:
            Pre_V[k] = Pmin
            ERR[k] = Pmin - PP
            Sig_flag[k] = -1.0
        else:
            continue
        ID_OP[k, :] = M[i - 1, :2]
        SeqIdx[k] = i
        CP_M[k] = cpm
        k += 1

    Pre_V = Pre_V[:k]
    ERR = ERR[:k]
    ID_OP = ID_OP[:k, :]
    Sig_flag = Sig_flag[:k]
    SeqIdx = SeqIdx[:k]
    CP_M = CP_M[:k]
    CP_ID = np.argsort(CP_M, kind="stable") + 1
    Key = CP_M
    return Pre_V, ERR, ID_OP, CP_ID, Sig_flag, SeqIdx, Key


# MATLAB-named alias
Calculate_predicted = calculate_predicted


def calc_scc(context: np.ndarray) -> float:
    """[LEGACY / UNUSED] Compute mean absolute difference of sorted context pixels (`calcSCC.m`).

    Source: `MAF_PPVO/calcSCC.m` (lines 1–23).
    Paper reference: `NO-PAPER-COUNTERPART` (unused legacy helper).

    Parameters
    ----------
    context : array_like
        1D or 2D array of reference context pixel values.

    Returns
    -------
    float
        Mean absolute adjacent difference of sorted `context` (`0.0` if `len < 2`).
    """
    ctx = np.asarray(context, dtype=np.float64).ravel(order="F")
    ctx = np.sort(ctx, kind="stable")
    if ctx.size < 2:
        return 0.0
    diff_val = np.abs(np.diff(ctx))
    return float(np.mean(diff_val))


# MATLAB-named alias
calcSCC = calc_scc



