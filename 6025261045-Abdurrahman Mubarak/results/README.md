# Experimental Results Catalog & Findings

This directory contains all structured experimental outputs, statistical aggregations, raw run logs, and rendered figures supporting:

> **How Much Adaptivity Does MAF-PPVO Need? Analysis of Multi-Attribute Fusion Weights and Inter-Layer Parameters with Side-Information Auditing**

Files are organized into thematic subfolders by experimental stage so each CSV file's purpose is immediately clear.

---

## Directory Overview

```text
results/
├── README.md                              # You are here: key findings, folder guide, and file schemas
├── 01_main_factorial/                     # Core 3x3 factorial matrix (Rule A/B/C x V0/H1a/H1b, 32 images)
│   ├── combined_matrix/                   # Combined 10k & 20k runs (Seeds 0-4), OOM summary (Seeds 1-4), 20k lambda*
│   └── dataset_summaries/                 # Dataset-grouped stats (Standard-5, Confirm-3, Kodak-24, External-27)
├── 02_per_dataset_runs/                   # Raw per-image Seed 0 screening and Seeds 0-4 evaluation CSVs
│   ├── standard5/                         # 5 standard BMPs (Airplane, Baboon, Barbara, Boat, Peppers)
│   ├── confirm3/                          # 3 USC-SIPI confirmatory images (5.2.08, 5.2.09, 5.2.10)
│   └── kodak24/                           # 24 Kodak suite images (kodim01-kodim24)
├── 03_ablations/                          # Component, attribute, and grid ablation studies
│   ├── structural_and_attributes/         # V0, A0-A3, B1-B5, D1, E1-*, F1, and ablation_summary.csv
│   ├── parameter_grids/                   # Fixed-grid sensitivity sweeps: C1 (n), C2 (t), C3 (window L)
│   └── multiseed_and_layer/               # Multi-seed B1-B5 repeatability and per-layer H1 toggles
├── 04_audits_and_mechanisms/              # Metadata overhead audits & diagnostic mechanism experiments
│   ├── in_band_metadata_audit/            # Border-pixel in-band distortion measurements (+4b to +32b)
│   └── mechanism_and_generalization/      # ACC-PSNR correlation, 10k->20k transfer, USC-8 mechanism, payload curve
├── figures/                               # High-resolution PNG previews (250 DPI) of all 8 manuscript figures
└── logs/                                  # Raw stdout logs for runtime benchmarks, ablations, & pytest checks
```

---

## Summary of Main Findings

### 1. Weight Adaptation (`Rule A`, `Rule B`, `Rule C`) vs. Baseline `A+V0` (`Seeds 1-4`, `32` Images)
From [`01_main_factorial/combined_matrix/combined_summary.md`](01_main_factorial/combined_matrix/combined_summary.md) (`256` target evaluations = `32 images x 4 seeds x 2 payloads`):

| Method | Metadata (vs. `V0`) | Valid Runs | Mean PSNR (dB) | Gross Delta vs. `A+V0` (dB) | Wins / Losses / Ties (`n=32`) |
| :--- | :---: | :---: | :---: | :---: | :---: |
| `A+V0` (Baseline) | `+0b` | `256/256` | `61.3395` | `+0.0000` | `0 / 0 / 32` |
| `A+H1a` (Full per-layer) | `+18b` | `256/256` | `61.3580` | `+0.0185` | `27 / 3 / 2` |
| `A+H1b` (Windowed per-layer) | `+18b` | `256/256` | `61.3540` | `+0.0145` | `27 / 2 / 3` |
| `B+V0` (Single fixed weights) | `+0b` | `252/256` | `61.5408` | `+0.0337` | `22 / 7 / 3` |
| `B+H1a` | `+18b` | `252/256` | `61.5594` | `+0.0523` | `25 / 6 / 1` |
| `B+H1b` | `+18b` | `252/256` | `61.5581` | `+0.0510` | `26 / 5 / 1` |
| `C+V0` (Per-image weights) | `+4b` | `256/256` | `61.4094` | `+0.0699` | `30 / 0 / 2` |
| `C+H1a` | `+22b` | `256/256` | `61.4187` | `+0.0792` | `30 / 1 / 1` |
| `C+H1b` | `+22b` | `256/256` | `61.4159` | `+0.0764` | `30 / 1 / 1` |

- **Fixed vs. Per-Image Weights:** Roughly half of the overall weight-tuning improvement (`+0.0337 dB` gross across valid runs) is achieved by one fixed weight vector `Rule B` (`lambda = (0.4, 0.2, 0.4)`) at `0` extra metadata bits and `1x` encoder runtime, though `Rule B` fails capacity on *Baboon* at `20,000` bits (`4/256` runs). Per-image `Rule C` adds a further `+0.0347 dB` matched (`C+V0` vs. `B+V0`), reaching `+0.0699 dB` gross (`256/256` valid) and an estimated `+0.0603 dB` net after deducting `+4`-bit border-pixel metadata overhead—at roughly `11x` nominal encoder calibration time (`44.77 s` at `10k`; `106.22 s` at `20k`) and evaluated on the same cover image (`Seed 0` selection, `Seeds 1-4` message evaluation).
- **Dataset Breakdown (`10,000` bits, `Seeds 1-2`):** From [`01_main_factorial/dataset_summaries/lambda_summary_by_dataset.csv`](01_main_factorial/dataset_summaries/lambda_summary_by_dataset.csv), on the held-out `OUT_OF_SAMPLE_27` (`Confirm-3 + Kodak-24`), `Rule B` achieves `+0.0384 dB` gross (`16/4/7` win/loss/tie) and `Rule C` reaches `+0.0751 dB` gross (`20/2/5`), with `C - B = +0.0367 dB` (`p = 5.14e-03`).
- **Inter-Layer Search (`H1a` vs. `H1b`):** Re-selecting `(n, t)` at every layer yields `+0.0185 dB` (`H1a`) and `+0.0145 dB` (`H1b`) gross, which drops to near-zero/negative (`-0.0002` to `-0.0042 dB` estimated net) once `+18` in-band metadata bits are included in the border pixels. Windowed `H1b` cuts search time relative to `H1a` (up to `24.7%` savings), while still costing `~2.97x` baseline search time.
- **Attribute Ablation (`Standard-5`, `10k`):** From [`03_ablations/structural_and_attributes/ablation_summary.csv`](03_ablations/structural_and_attributes/ablation_summary.csv), removing multi-attribute fusion (`B1`, `-0.121 dB`), using only local variance `DAA` (`B3`, `-0.116 dB`), or only `CPAA` (`B4`, `-0.080 dB`) degrades PSNR vs. baseline `V0`, while similarity-only `Fd` (`B2`, `+0.028 dB`) and equal weights (`B5`, `+0.023 dB`) improve `10k` mean PSNR (`B2` fails *Baboon* at `20k`).
- **Exact Reversibility:** Every capacity-feasible run across all experiments records error `EER = 0` (`identical = True`).

---

## Detailed Folder & File Guide

### `01_main_factorial/`
Contains the master 3x3 factorial matrix evaluating every combination of weight rule (`Rule A`, `Rule B`, `Rule C`) and parameter search (`V0`, `H1a`, `H1b`) across all 32 images.
- `combined_matrix/combined_all_datasets.csv` — Master per-run table (`PSNR`, `SSIM`, `capacity`, `n_star_per_layer`, `t_star_per_layer`, `side_info_bits`, `time_search`, `time_embed_total`, `time_extract`, `EER`, `identical`).
- `combined_matrix/combined_summary_table.csv` & `combined_summary.md` — Out-of-message (`Seeds 1-4`) statistical summaries (`10k`, `20k`, `COMBINED`), Wilcoxon/sign/t-test p-values, and synergy tests (`B+H1*` vs `B+V0`, `C+H1*` vs `C+V0`, `C+V0` vs `B+V0`).
- `combined_matrix/{B,C}_{V0,H1a,H1b}_all.csv` — Per-method raw output logs across all 32 images before final merge.
- `combined_matrix/lambda_20k_seed0.csv` & `lambda_star_20k.json` — `Seed 0` candidate weight screening and frozen `lambda*` selections at `20,000` bits.
- `dataset_summaries/lambda_all_datasets.csv`, `lambda_per_image_rules.csv`, `lambda_summary_by_dataset.csv` — `10,000`-bit (`Seeds 1-2`) dataset-grouped analysis (`Standard-5`, `Confirm-3`, `Kodak-24`, `OUT_OF_SAMPLE_27`).
- `dataset_summaries/h1_all_datasets.csv`, `h1_per_image_stats.csv`, `h1_summary_by_dataset.csv` — Dataset-grouped comparison of `V0`, `H1a`, and `H1b`.

### `02_per_dataset_runs/`
Stores the stage-by-stage raw runs separated by image benchmark suite.
- `standard5/` (`5` standard BMPs): `lambda_seed0.csv`, `lambda_experiments.csv`, `lambda_star_selection.{json,md}`, and `V0/H1a/H1b_seed{0..4}.csv`.
- `confirm3/` (`5.2.08`–`5.2.10`): `confirm_lambda_seed0.csv`, `confirm_lambda_eval.csv`, `confirm_lambda_all.csv`, `lambda_star_confirm.{json,md}`, and `h1/{V0,H1a,H1b}_seed{0..4}.csv`.
- `kodak24/` (`kodim01`–`kodim24`): `lambda/kodak_lambda_{seed0,eval,all}.csv`, `lambda/lambda_star_kodak.{json,md}`, and `h1/{V0,H1a,H1b}_seed{0..4}.csv`.

### `03_ablations/`
Explains why baseline choices behave as they do through targeted single-factor changes on `Standard-5`.
- `structural_and_attributes/`:
  - `ablation_summary.csv` — Aggregated table (`10k`, `20k`, `all`) across all variants.
  - `ablation_V0.csv` — Reversible baseline (`A+V0`).
  - `ablation_A0.csv`–`ablation_A3.csv` — Predictor & fusion-formula variants (`A0` 8-neighbor average, `A1` AWP-only, `A2` TMP-only, `A3` paper Eq. 10 `alpha` formula).
  - `ablation_B1.csv`–`ablation_B5.csv` — Attribute weight ablations (`B1` no MAF, `B2` `Fd` only `(1,0,0)`, `B3` `DAA` only `(0,1,0)`, `B4` `CPAA` only `(0,0,1)`, `B5` equal weights).
  - `ablation_D1.csv` — Classic 2D mapping (`ID 129`, no adaptive mapping search).
  - `ablation_E1-{16-4,24-6,32-6,32-8,40-8}.csv` — Fixed `(n, t)` pairs with parameter search disabled.
  - `ablation_F1.csv` — Expanding upper bound `t_max = 12`.
- `parameter_grids/`:
  - `ablation_C1-n{8,16,24,32,40}.csv` — Sensitivity to fixed context size `n`.
  - `ablation_C2-t{2,4,6,8,10,12}.csv` — Sensitivity to extreme-pixel count `t` at `n=32`.
  - `ablation_C3-L{30,50,60,70}.csv` — Sensitivity to maximum window bound `L`.
- `multiseed_and_layer/`:
  - `ablation_multiseed.csv` — Multi-seed repeatability check for attribute ablations `B1`–`B5`.
  - `h1_per_layer_ablation.csv` — Layer-by-layer re-search toggles (`L1` vs. `L1_L2`, `L1_L2_L3`, etc.) isolating where gains arise across embedding layers 1–4.

### `04_audits_and_mechanisms/`
Direct empirical measurements of side-information costs and internal algorithmic behavior.
- `in_band_metadata_audit/`:
  - `inband_penalty_real.csv` — Direct border-pixel distortion (`psnr_interior_only`, `psnr_inband_full`, `border_flips`) when embedding `+4`, `+18`, and `+22` extra side-information bits at `10k` and `20k`.
  - `inband_penalty_prefix_matched.csv` — Prefix-matched control comparison for exact payload accounting.
  - `side_info_sensitivity.csv` & `side_info_sensitivity_32bit.csv` — Standalone `10k + 20b` (`10,020`) and `10k + 32b` (`10,032`) border-pixel sensitivity sweeps.
- `mechanism_and_generalization/`:
  - `acc_psnr_correlation.csv` — Spearman rank correlation (`rho`) and `oracle_gap_db` between 1D proxy `ACC` picks and true MSE-optimal `(n, t)` across feasible candidates.
  - `cross_payload_10k_to_20k.csv` — Evaluation of transferring `10k`-selected `lambda*` weights directly to `20k` embedding.
  - `mechanism_lambda_usc8.csv` — Internal metrics (`T_L1`, `EPER_L1`, `EP01_L1`, `D_tot`, `n_mod`, `n_star_L1`, `t_star_L1`) explaining how weight shifts alter context selection on the 8 USC-SIPI images.
  - `payload_curve_5pts.csv` — Five-point rate-distortion sweep across lower-to-higher payloads.

### `figures/` & `logs/`
- `figures/` — Rendered `250`-DPI PNG copies of all 8 manuscript figures (vector PDFs and `.tex`/`.py` source scripts live in `../paper/latex/figures/`).
- `logs/` — Unedited console outputs from ablations, timing benchmarks (`benchmark_timing*.txt/log`), `H1a`/`H1b` runs, `unified_combined.log`, and `pytest` verification checks.

---

## Visual Figure Gallery

| Architecture & Worked Example | Parameter & Weight Sensitivity |
| :---: | :---: |
| ![Architecture](figures/fig_architecture_block.png) | ![Lambda Sensitivity](figures/fig_lambda_sensitivity.png) |
| ![Worked Example](figures/fig_worked_example.png) | ![Layer Trajectories](figures/fig_layer_param_trajectories.png) |

| Inter-Layer Grid & Runtime | Pareto Tradeoff & Payload Curve |
| :---: | :---: |
| ![H1 Grid](figures/fig_h1_grid.png) | ![Pareto Tradeoff](figures/fig_pareto_tradeoff.png) |
| ![H1 Runtime](figures/fig_h1_runtime.png) | ![Payload Curve](figures/fig_payload_curve.png) |
