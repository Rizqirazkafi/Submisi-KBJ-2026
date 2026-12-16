# Reproduction Guide (`src/`)

This directory contains an **independent Python/Numba reimplementation** inspired by the MAF-PPVO methodology of Mao et al. (2027), together with our fusion-weight rules (`Rule A`, `Rule B`, `Rule C`), inter-layer `(n, t)` search strategies (`V0`, `H1a`, `H1b`, pilot `H1c`), in-band border-pixel side-information auditing, and dataset/analysis scripts. Original author MATLAB scripts are not included in this repository; for the original MATLAB implementation, please refer to the upstream repository at:
https://github.com/mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding

## 1. Environment Setup

```bash
cd src
python -m venv .venv
# Linux / macOS:
source .venv/bin/activate
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1

pip install -r requirements.txt
pip install -e . --no-build-isolation
```

Verified reference environment:
- Python `3.10.6`
- `numpy==1.26.2`, `scipy==1.15.3`, `numba==0.68.1`, `Pillow==10.1.0`, `matplotlib==3.8.2`
- `scikit-image>=0.18.0`, `pytest>=7.0.0`

## 2. Automated Verification Tests

Run the core unit and reversibility test suite from `src/`:

```bash
pytest tests/test_io_utils.py tests/test_layers.py tests/test_prediction.py tests/test_mapping.py tests/test_embed.py tests/test_extract.py tests/test_reversibility_and_reference.py -v
```

> Note: `tests/test_legacy.py` and `tests/test_h1c_pre_pilot.py` expect benchmark CSV files under `src/results/` if invoked directly before running experiments. Experimental outputs archived for the paper are stored in `../results/`.

## 3. Reproducing Main Experiments

All commands below assume working directory `src/`:

1. **Full 3x3 factorial experiment (32 images, Seeds 1-4, 10,000 & 20,000 bits):**
   ```bash
   python scripts/run_unified_combined.py
   python scripts/analyze_unified_combined.py
   ```
2. **Dataset-grouped analysis & Holm-adjusted Wilcoxon statistics:**
   ```bash
   python scripts/analyze_unified_datasets.py
   ```
3. **Rule B fixed-weight screening (`Seed 0`) & Kodak `lambda*` selection:**
   ```bash
   python scripts/run_lambda_seed0.py
   python scripts/select_lambda_star.py
   python scripts/run_confirm_lambda_seed0.py
   python scripts/select_lambda_star_confirm.py
   python scripts/run_kodak_lambda.py
   ```
4. **Attribute & non-lambda ablations (`B1-B5`, `C1-C2`, `D1`, `E1`, `F1`):**
   ```bash
   python scripts/run_ablation.py
   ```
5. **Runtime benchmark (`V0`, `H1a`, `H1b`):**
   ```bash
   python scripts/benchmark_timing_h1.py
   ```
6. **In-band border-pixel side-information audit:**
   ```bash
   python scripts/run_side_info_sensitivity.py
   python scripts/run_side_info_sensitivity_32bit.py
   ```
7. **Regenerate manuscript figures (`../paper/latex/figures/`):**
   ```bash
   python ../paper/latex/figures/reproduce_figures.py
   ```
