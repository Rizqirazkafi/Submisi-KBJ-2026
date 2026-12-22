"""Optional Numba-accelerated kernels proven bit-for-bit identical (`np.array_equal`) to the pure-NumPy loops.

Per `prompt.md` Section 3 (Fase B) & Section 6:
- Pure-NumPy loop implementations remain available and tested.
- Numba kernels are used after unit tests pass and are verified via `np.array_equal`
  against the pure-NumPy loop versions on all intermediate tensors.
"""

from __future__ import annotations

from typing import Tuple
import numpy as np

try:
    from numba import njit

    HAS_NUMBA = True
except ImportError:  # pragma: no cover
    HAS_NUMBA = False

    def njit(*args, **kwargs):
        def _decorator(func):
            return func

        if len(args) == 1 and callable(args[0]):
            return args[0]
        return _decorator


_DEFAULT_N_VALUES_ARR = np.array([8, 12, 16, 20, 24, 28, 32, 36, 40], dtype=np.int64)


@njit(cache=True)
def _matlab_round_scalar(x: float) -> float:
    if x > 0.0:
        return np.floor(x + 0.5)
    elif x < 0.0:
        return -np.floor(-x + 0.5)
    return 0.0


@njit(cache=True)
def _stable_argsort_1d(arr: np.ndarray) -> np.ndarray:
    """Stable insertion argsort matching `np.argsort(arr, kind='stable')` including `NaN` placement at end."""
    n = arr.shape[0]
    idx = np.arange(n, dtype=np.int64)
    for p in range(1, n):
        cur_idx = idx[p]
        cur_val = arr[cur_idx]
        cur_isnan = np.isnan(cur_val)
        q = p - 1
        while q >= 0:
            prev_val = arr[idx[q]]
            prev_isnan = np.isnan(prev_val)
            # Move prev right only if prev > cur (or prev is NaN and cur is not NaN)
            if (not cur_isnan) and (prev_isnan or (prev_val > cur_val)):
                idx[q + 1] = idx[q]
                q -= 1
            else:
                break
        idx[q + 1] = cur_idx
    return idx


@njit(cache=True)
def _stable_sort_1d_copy(arr: np.ndarray) -> np.ndarray:
    """Stable insertion sort on a 1D float64 slice."""
    n = arr.shape[0]
    out = arr.copy()
    for p in range(1, n):
        cur_val = out[p]
        q = p - 1
        while q >= 0 and out[q] > cur_val:
            out[q + 1] = out[q]
            q -= 1
        out[q + 1] = cur_val
    return out


@njit(cache=True)
def ctx_order_numba(
    M: np.ndarray,
    val_1d: np.ndarray,
    i: int,
    LL: int,
    lam_fd: float = 0.4,
    lam_daa: float = 0.4,
    lam_cpaa: float = 0.2,
    use_maf: bool = True,
) -> Tuple[np.ndarray, np.ndarray]:
    """Numba implementation of `ctx_order` (`ctx_order.m` lines 1–36).

    Ablation switches (see `maf_ppvo.config.AblationConfig`):
    - `lam_fd, lam_daa, lam_cpaa`: weights of Eq. (16) (`ctx_order.m` line 26). A weight equal
      to `0.0` omits its term entirely. Defaults reproduce the baseline bit-for-bit.
    - `use_maf=False`: return the window `i+1 .. i+LL` in sequence order (no MAF ranking).
    """
    if not use_maf:
        c0 = np.empty(LL, dtype=np.float64)
        cp0 = np.empty(LL, dtype=np.float64)
        for j in range(LL):
            c0[j] = val_1d[i + j]
            cp0[j] = M[i + j, 4]
        return c0, cp0

    idx0 = i - 1
    Fd = np.empty(LL, dtype=np.float64)
    DAA = np.empty(LL, dtype=np.float64)
    CPAA = np.empty(LL, dtype=np.float64)

    m_i_3 = M[idx0, 3]
    m_i_4 = M[idx0, 4]

    min_Fd = np.inf
    max_Fd = -np.inf
    min_DAA = np.inf
    max_DAA = -np.inf
    min_CPAA = np.inf
    max_CPAA = -np.inf

    for j in range(LL):
        row = i + j
        s2 = 0.0
        for col in range(5, 18):
            d = M[row, col] - M[idx0, col]
            s2 += d * d
        fd_j = np.sqrt(s2)
        daa_j = abs(m_i_3 - val_1d[row])
        cpaa_j = abs(m_i_4 - M[row, 4])

        Fd[j] = fd_j
        DAA[j] = daa_j
        CPAA[j] = cpaa_j

        if fd_j < min_Fd:
            min_Fd = fd_j
        if fd_j > max_Fd:
            max_Fd = fd_j
        if daa_j < min_DAA:
            min_DAA = daa_j
        if daa_j > max_DAA:
            max_DAA = daa_j
        if cpaa_j < min_CPAA:
            min_CPAA = cpaa_j
        if cpaa_j > max_CPAA:
            max_CPAA = cpaa_j

    denom_Fd = max_Fd - min_Fd
    denom_DAA = max_DAA - min_DAA
    denom_CPAA = max_CPAA - min_CPAA

    D = np.empty(LL, dtype=np.float64)
    for j in range(LL):
        if denom_Fd == 0.0:
            n_fd = np.nan
        else:
            n_fd = (Fd[j] - min_Fd) / denom_Fd

        if denom_DAA == 0.0:
            n_daa = np.nan
        else:
            n_daa = (DAA[j] - min_DAA) / denom_DAA

        if denom_CPAA == 0.0:
            n_cpaa = np.nan
        else:
            n_cpaa = (CPAA[j] - min_CPAA) / denom_CPAA

        # Eq. (16): D = l1*Fd + l2*DAA + l3*CPAA, summed left-to-right as in MATLAB.
        # `0.0 + x == x` exactly, so the baseline (all weights non-zero) is bit-identical
        # to the former literal `0.4*n_fd + 0.4*n_daa + 0.2*n_cpaa`.
        d_val = 0.0
        if lam_fd != 0.0:
            d_val = d_val + lam_fd * n_fd
        if lam_daa != 0.0:
            d_val = d_val + lam_daa * n_daa
        if lam_cpaa != 0.0:
            d_val = d_val + lam_cpaa * n_cpaa
        D[j] = d_val

    ID = _stable_argsort_1d(D)
    c = np.empty(LL, dtype=np.float64)
    cp = np.empty(LL, dtype=np.float64)
    for j in range(LL):
        row = i + ID[j]
        c[j] = val_1d[row]
        cp[j] = M[row, 4]

    return c, cp


@njit(cache=True)
def ctx_bounds_numba(
    M: np.ndarray,
    val_1d: np.ndarray,
    i: int,
    LL: int,
    BN: int,
    t: int,
    lam_fd: float = 0.4,
    lam_daa: float = 0.4,
    lam_cpaa: float = 0.2,
    use_maf: bool = True,
) -> Tuple[float, float, float]:
    """Numba implementation of `ctx_bounds` (`ctx_bounds.m` lines 1–23)."""
    c, cp = ctx_order_numba(M, val_1d, i, LL, lam_fd, lam_daa, lam_cpaa, use_maf)
    v = _stable_sort_1d_copy(c[:BN])

    s_max = 0.0
    s_min = 0.0
    for idx in range(t):
        s_min += v[idx]
        s_max += v[BN - t + idx]

    Pmax = _matlab_round_scalar(s_max / t)
    Pmin = _matlab_round_scalar(s_min / t)
    if Pmax == Pmin:
        Pmin = Pmin - 1.0

    s_cp = 0.0
    for idx in range(BN):
        s_cp += cp[idx]
    cpm = (s_cp + M[i - 1, 4]) / (BN + 1.0)
    return Pmax, Pmin, cpm


@njit(cache=True)
def predit_dc_numba(
    M: np.ndarray,
    LL: int,
    lam_fd: float = 0.4,
    lam_daa: float = 0.4,
    lam_cpaa: float = 0.2,
    use_maf: bool = True,
    n_values: np.ndarray = _DEFAULT_N_VALUES_ARR,
    t_max: int = 10,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, int, np.ndarray]:
    """Numba implementation of the inner loop of `predit_DC` (`predit_DC.m` lines 6–29)."""
    L = M.shape[0]
    val = M[:, 2]
    n_targets = max(L - LL, 0)

    n_candidates = 0
    for idx in range(n_values.shape[0]):
        j1 = n_values[idx]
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
        c, cp = ctx_order_numba(M, val, i, LL, lam_fd, lam_daa, lam_cpaa, use_maf)
        PP = M[i - 1, 2]
        m_i_5 = M[i - 1, 4]
        k = 0
        for idx in range(n_values.shape[0]):
            j1 = n_values[idx]
            TP = min(j1 // 2, t_max)
            v = _stable_sort_1d_copy(c[:j1])
            s_cp = 0.0
            for p_i in range(j1):
                s_cp += cp[p_i]
            cpm_val = (s_cp + m_i_5) / (j1 + 1.0)

            for j2 in range(2, TP + 1, 2):
                col = k
                k += 1
                NC[0, col] = float(j1)
                NC[1, col] = float(j2)

                s_max = 0.0
                s_min = 0.0
                for s_i in range(j2):
                    s_min += v[s_i]
                    s_max += v[j1 - j2 + s_i]
                Pmax = _matlab_round_scalar(s_max / j2)
                Pmin = _matlab_round_scalar(s_min / j2)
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


@njit(cache=True)
def calculate_predicted_numba(
    M: np.ndarray,
    LL: int,
    BN: int,
    BTP: int,
    lam_fd: float = 0.4,
    lam_daa: float = 0.4,
    lam_cpaa: float = 0.2,
    use_maf: bool = True,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray, np.ndarray]:
    """Numba implementation of the loop in `Calculate_predicted` (`Calculate_predicted.m` lines 5–23)."""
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
        Pmax, Pmin, cpm = ctx_bounds_numba(M, val, i, LL, BN, BTP, lam_fd, lam_daa, lam_cpaa, use_maf)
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
        ID_OP[k, 0] = M[i - 1, 0]
        ID_OP[k, 1] = M[i - 1, 1]
        SeqIdx[k] = i
        CP_M[k] = cpm
        k += 1

    return Pre_V[:k], ERR[:k], ID_OP[:k, :], Sig_flag[:k], SeqIdx[:k], CP_M[:k]


@njit(cache=True)
def select_optimal_3mapping_numba(
    p1: np.ndarray,
    p2: np.ndarray,
    EC_arr: np.ndarray,
    ED_arr: np.ndarray,
    messLen: int,
) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Numba implementation of the mapping evaluation loop in `Select_optimal_3mapping.m` (lines 17–80)."""
    Map_N = EC_arr.shape[0]
    pair_L = p1.shape[0]

    MapVery_EC = np.zeros(Map_N, dtype=np.float64)
    MapVery_UC = np.zeros(Map_N, dtype=np.float64)
    MapVery_ED = np.zeros(Map_N, dtype=np.float64)

    for n in range(Map_N):
        C = 0.0
        D = 0.0
        EC = EC_arr[n]
        ED = ED_arr[n]

        uc = 0
        for r_i in range(3):
            for c_i in range(3):
                if EC[r_i, c_i] > 0.0:
                    uc += 1
        MapVery_UC[n] = float(uc)

        for i in range(pair_L):
            v1 = p1[i]
            v2 = p2[i]
            if v1 == 0.5 and v2 == 0.5:
                C += EC[0, 0]
                D += ED[0, 0]
            elif v1 == 0.5 and v2 == 1.5:
                C += EC[0, 1]
                D += ED[0, 1]
            elif v1 == 0.5 and v2 == 2.5:
                C += EC[0, 2]
                D += ED[0, 2]
            elif v1 == 1.5 and v2 == 0.5:
                C += EC[1, 0]
                D += ED[1, 0]
            elif v1 == 2.5 and v2 == 0.5:
                C += EC[2, 0]
                D += ED[2, 0]
            elif v1 == 1.5 and v2 == 1.5:
                C += EC[1, 1]
                D += ED[1, 1]
            elif v1 == 1.5 and v2 == 2.5:
                C += EC[1, 2]
                D += ED[1, 2]
            elif v1 == 2.5 and v2 == 1.5:
                C += EC[2, 1]
                D += ED[2, 1]
            elif v1 == 2.5 and v2 == 2.5:
                C += EC[2, 2]
                D += ED[2, 2]

            if C > messLen:
                break

        MapVery_EC[n] = C
        if C == 0.0:
            if D == 0.0:
                MapVery_ED[n] = np.nan
            elif D > 0.0:
                MapVery_ED[n] = np.inf
            else:
                MapVery_ED[n] = -np.inf
        else:
            MapVery_ED[n] = D / C

    return MapVery_EC, MapVery_UC, MapVery_ED

