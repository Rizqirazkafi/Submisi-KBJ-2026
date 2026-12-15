"""Ablation-study configuration switches for MAF-PPVO (Tier 1).

Every field defaults to the **current baseline behaviour** (bit-identical to the MATLAB
reference in `MAF_PPVO/`). A default-constructed :class:`AblationConfig` must therefore
reproduce `tests/golden/golden_full_stego.mat` and `tests/golden/regression_results.npz`
exactly; any non-default value is an ablation variant.

The configuration is stored in :class:`maf_ppvo.embed.SideInfo` (`side.config`) by
`embed_data`, and `extract_data` reads it back from there, so the decoder always uses the
same switches as the encoder (every variant stays reversible by construction).

See `docs/ABLATION.md` for the exact variant definitions and the results.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional, Tuple

PREDICTOR_MODES = ("fusion", "awp", "tmp", "average")
ALPHA_FORMULAS = ("matlab", "paper")
LAYER_SEARCH_MODES = ("layer1", "all", "narrow")
DEFAULT_LAMBDAS: Tuple[float, float, float] = (0.4, 0.4, 0.2)
DEFAULT_L: int = 40
DEFAULT_N_VALUES: Tuple[int, ...] = (8, 12, 16, 20, 24, 28, 32, 36, 40)
DEFAULT_T_MAX: int = 10
DEFAULT_LAYER_SEARCH: str = "layer1"
DEFAULT_NARROW_DN: int = 8
DEFAULT_NARROW_DT: int = 2

# Number of candidate 2D mappings produced by `construct_map()` (Discrepancy D-14).
N_MAPPINGS = 236

# 1-based ID (in the 236-mapping list of `construct_map()`) of the mapping that the MATLAB
# author labels "Most classic Method 129" (`Secret_data_embedding.m` line 17). Its 16-element
# vector `[0 0 1 2 2 1 2 1 1 2 1 3 1 3 1 3]` is the one searched for in the commented-out
# debug block of `Construct_Map.m` (lines 68-70). See docs/ABLATION.md (variant D1).
CLASSIC_MAP_ID = 129
CLASSIC_MAP_VECTOR = (0, 0, 1, 2, 2, 1, 2, 1, 1, 2, 1, 3, 1, 3, 1, 3)


@dataclass(frozen=True)
class AblationConfig:
    """Switches for the Tier-1 and Tier-2 ablation study. Defaults == baseline (MATLAB) behaviour.

    Attributes
    ----------
    predictor_mode : {"fusion", "awp", "tmp", "average"}, default "fusion"
        Which pixel predictor produces the predicted value `pred` (column 4 of the layer
        matrix, 0-based column 3). `pred` drives the global sort (`sort_layer.m`) and the
        DAA attribute of MAF (`ctx_order.m` line 14).

        - ``"fusion"``: ``pred = round(alpha*predDir + (1-alpha)*predTrim)``
          (`get_some_matrix_Eight_neighborhood.m` lines 69-75; paper Sec. 3.1, Eq. 9-10).
        - ``"awp"``: ``pred = round(predDir)`` — anti-gradient weighted predictor only
          (MATLAB lines 57-61; paper Sec. 3.1, Eq. 7-8).
        - ``"tmp"``: ``pred = round(predTrim)`` — trimmed-mean predictor only
          (MATLAB lines 65-66, ``mean(v(2:7))``; paper Sec. 3.1, text before Eq. 9, D-02).
        - ``"average"``: ``pred = round(mean(P1..P8))`` — simple 8-neighbor average predictor
          (`get_some_matrix_Eight_neighborhood.m` line 41 `MeV`).
    alpha_formula : {"matlab", "paper"}, default "matlab"
        Which formula produces the fusion coefficient `alpha` when `predictor_mode="fusion"`.
        - ``"matlab"``: ``alpha = (Gavg - Gmin) / (Gavg + eps)``
          (`get_some_matrix_Eight_neighborhood.m` line 72, Discrepancy D-01).
        - ``"paper"``: ``alpha = Gavg / (Gavg + Gmin + eps)`` with ``eps = 1.0``
          (paper Sec. 3.1, Eq. 10).
    lambdas : tuple of 3 floats, default (0.4, 0.4, 0.2)
        Fusion weights ``(lambda_Fd, lambda_DAA, lambda_CPAA)`` of the MAF score
        ``D = l1*Fd + l2*DAA + l3*CPAA`` (`ctx_order.m` line 26; paper Sec. 3.2, Eq. 16).
        A term whose weight is exactly ``0`` is *omitted* from the sum.
    use_maf : bool, default True
        If ``False``, MAF ranking is skipped: the context of the pixel at global position
        ``i`` is the window ``i+1 .. i+L`` of the globally sorted sequence in sequence
        order (no Fd/DAA/CPAA scoring, no sort by ``D``). Replaces `ctx_order.m` lines 11-30
        (paper Sec. 3.2).
    fixed_map_id : int or None, default None
        If set (1-based, ``1..236``), `select_optimal_3mapping` is skipped and this mapping
        is used in every layer (`Secret_data_embedding.m` lines 9-13; paper Sec. 3.4, Eq. 21).

    Tier 2 Parameters:
    -----------------
    L : int, default 40
        Length of candidate context window (MATLAB `LL = 40`; paper Sec. 3.2 Table 2, Fig. 8).
        Must satisfy: `L >= 8`.
    n_values : tuple of ints, default (8, 12, 16, 20, 24, 28, 32, 36, 40)
        Candidate context sizes `n` for (n*, t*) parameter search (paper Sec. 3.3, Fig. 9).
        Condition: `n <= L`. Any candidate `n > L` is filtered out into `dropped_n_values`.
    t_max : int, default 10
        Maximum extreme pixel count `t` in candidate search (MATLAB code `min(j1/2, 10)`, D-07).
        When set to 12, candidate `t` range becomes `{2, ..., min(12, floor(n/2))}` as in Eq. 19.
    fixed_n : int or None, default None
    fixed_t : int or None, default None
        If both are set, skips the (n*, t*) parameter search entirely and uses `(fixed_n, fixed_t)`
        for all layers. Must satisfy: `fixed_n <= L` and `fixed_t <= floor(fixed_n / 2)`.
    """

    predictor_mode: str = "fusion"
    alpha_formula: str = "matlab"
    lambdas: Tuple[float, float, float] = DEFAULT_LAMBDAS
    use_maf: bool = True
    fixed_map_id: Optional[int] = None

    # --- Tier 2 Parameters ---
    L: int = DEFAULT_L
    n_values: Tuple[int, ...] = DEFAULT_N_VALUES
    t_max: int = DEFAULT_T_MAX
    fixed_n: Optional[int] = None
    fixed_t: Optional[int] = None

    # --- Proposed Method H1 (Layerwise Search) Parameters ---
    layer_search: str = DEFAULT_LAYER_SEARCH
    narrow_dn: int = DEFAULT_NARROW_DN
    narrow_dt: int = DEFAULT_NARROW_DT

    # --- Computed in __post_init__ (derived attributes) ---
    effective_n_values: Tuple[int, ...] = field(init=False, default=DEFAULT_N_VALUES)
    dropped_n_values: Tuple[int, ...] = field(init=False, default=())

    def __post_init__(self) -> None:
        if self.predictor_mode not in PREDICTOR_MODES:
            raise ValueError(f"predictor_mode must be one of {PREDICTOR_MODES}, got {self.predictor_mode!r}")
        if self.alpha_formula not in ALPHA_FORMULAS:
            raise ValueError(f"alpha_formula must be one of {ALPHA_FORMULAS}, got {self.alpha_formula!r}")
        if self.layer_search not in LAYER_SEARCH_MODES:
            raise ValueError(f"layer_search must be one of {LAYER_SEARCH_MODES}, got {self.layer_search!r}")
        narrow_dn_val = int(self.narrow_dn)
        if narrow_dn_val < 0:
            raise ValueError(f"narrow_dn must be >= 0, got {narrow_dn_val}")
        object.__setattr__(self, "narrow_dn", narrow_dn_val)
        narrow_dt_val = int(self.narrow_dt)
        if narrow_dt_val < 0:
            raise ValueError(f"narrow_dt must be >= 0, got {narrow_dt_val}")
        object.__setattr__(self, "narrow_dt", narrow_dt_val)
        lam = tuple(float(x) for x in self.lambdas)
        if len(lam) != 3:
            raise ValueError(f"lambdas must have 3 elements, got {self.lambdas!r}")
        if all(x == 0.0 for x in lam):
            raise ValueError("at least one lambda must be non-zero")
        object.__setattr__(self, "lambdas", lam)
        object.__setattr__(self, "use_maf", bool(self.use_maf))
        if self.fixed_map_id is not None:
            mid = int(self.fixed_map_id)
            if not (1 <= mid <= N_MAPPINGS):
                raise ValueError(f"fixed_map_id must be in 1..{N_MAPPINGS}, got {self.fixed_map_id!r}")
            object.__setattr__(self, "fixed_map_id", mid)

        # Tier 2 validation: L
        L_val = int(self.L)
        if L_val < 8:
            raise ValueError(f"L must be >= 8, got {L_val}")
        object.__setattr__(self, "L", L_val)

        # Tier 2 validation: n_values and filtering n <= L
        raw_n = tuple(int(x) for x in self.n_values)
        if not raw_n:
            raise ValueError("n_values cannot be empty")
        effective_n = tuple(x for x in raw_n if x <= L_val)
        dropped_n = tuple(x for x in raw_n if x > L_val)
        if not effective_n:
            raise ValueError(f"All candidate n in {raw_n} exceed L ({L_val})")
        object.__setattr__(self, "n_values", raw_n)
        object.__setattr__(self, "effective_n_values", effective_n)
        object.__setattr__(self, "dropped_n_values", dropped_n)

        # Tier 2 validation: t_max
        t_max_val = int(self.t_max)
        if t_max_val < 2:
            raise ValueError(f"t_max must be >= 2, got {t_max_val}")
        object.__setattr__(self, "t_max", t_max_val)

        # Tier 2 validation: fixed_n and fixed_t
        if (self.fixed_n is None) != (self.fixed_t is None):
            raise ValueError(
                f"fixed_n and fixed_t must both be set or both be None, got fixed_n={self.fixed_n!r}, fixed_t={self.fixed_t!r}"
            )
        if self.fixed_n is not None and self.fixed_t is not None:
            fn = int(self.fixed_n)
            ft = int(self.fixed_t)
            if fn > L_val:
                raise ValueError(f"fixed_n ({fn}) must be <= L ({L_val})")
            if ft > fn // 2:
                raise ValueError(
                    f"Invalid fixed parameters: fixed_t ({ft}) must be <= floor(fixed_n / 2) ({fn // 2})"
                )
            if ft < 1:
                raise ValueError(f"fixed_t must be >= 1, got {ft}")
            object.__setattr__(self, "fixed_n", fn)
            object.__setattr__(self, "fixed_t", ft)

    # Convenience -----------------------------------------------------------------------
    @property
    def is_baseline(self) -> bool:
        return (
            self.predictor_mode == "fusion"
            and self.alpha_formula == "matlab"
            and self.lambdas == DEFAULT_LAMBDAS
            and self.use_maf is True
            and self.fixed_map_id is None
            and self.L == DEFAULT_L
            and self.effective_n_values == DEFAULT_N_VALUES
            and self.t_max == DEFAULT_T_MAX
            and self.fixed_n is None
            and self.fixed_t is None
            and self.layer_search == "layer1"
            and self.narrow_dn == DEFAULT_NARROW_DN
            and self.narrow_dt == DEFAULT_NARROW_DT
        )

    def as_dict(self) -> dict:
        return {
            "predictor_mode": self.predictor_mode,
            "alpha_formula": self.alpha_formula,
            "lambdas": list(self.lambdas),
            "use_maf": self.use_maf,
            "fixed_map_id": self.fixed_map_id,
            "L": self.L,
            "n_values": list(self.n_values),
            "effective_n_values": list(self.effective_n_values),
            "dropped_n_values": list(self.dropped_n_values),
            "t_max": self.t_max,
            "fixed_n": self.fixed_n,
            "fixed_t": self.fixed_t,
            "layer_search": self.layer_search,
            "narrow_dn": self.narrow_dn,
            "narrow_dt": self.narrow_dt,
        }


DEFAULT_CONFIG = AblationConfig()


def resolve_config(config: Optional[AblationConfig]) -> AblationConfig:
    """Return `config`, or the baseline :data:`DEFAULT_CONFIG` when ``None``."""
    if config is None:
        return DEFAULT_CONFIG
    if not isinstance(config, AblationConfig):
        raise TypeError(f"expected AblationConfig, got {type(config).__name__}")
    return config
