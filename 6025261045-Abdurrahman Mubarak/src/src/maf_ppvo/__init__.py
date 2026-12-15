"""MAF-PPVO: Reversible Data Hiding based on Multi-Attribute Fusion Context Selection PPVO.

Python port of the MATLAB reference implementation (`MAF_PPVO/`) for:
Mao et al., "PPVO based on multi-attribute fusion context selection for reversible data hiding",
Expert Systems With Applications, Vol. 334 (2027) 134584.
"""

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double, imwrite_double
from maf_ppvo.main import run_main, run_test_multi

__all__ = [
    "AblationConfig",
    "embed_data",
    "extract_data",
    "imread_double",
    "imwrite_double",
    "run_main",
    "run_test_multi",
    "io_utils",
    "layers",
    "prediction",
    "mapping",
    "embed",
    "extract",
]
