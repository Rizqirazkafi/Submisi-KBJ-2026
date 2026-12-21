# Results

The tables and figures here are the outputs of `src/notebooks/04_results_and_figures.ipynb`, copied from
`src/results/tables/` and `src/results/figures/`. That notebook rebuilds every table, statistic and figure of the
paper from the stored run files and checks 88 numbers printed in the paper against them.

- Raw run files (one JSON per run, 2,212 files, unchanged from the Kaggle sessions): `src/results/runs/`
  (`baseline/`, `attack/`, `defence_quota/`, `defence_cap/`)
- Original Kaggle logs: `src/results/logs/`

All comparisons use 15 paired seeds, a paired *t*-test, and Holm correction within each hypothesis family.
"WUSTL" is WUSTL-IIoT-2021 and "UNSW" is UNSW-NB15. Contamination is the share of the replay memory holding
poison rows after the last update.

## Tables (`tables/`)

| File | What it holds | Main reading |
|---|---|---|
| `fidelity.csv` | The re-implemented baseline (B0) against the metrics published for CITADEL: lifelong PR-AUC (LL), backward (BWT) and forward (FWT) transfer | B0 is close to CITADEL on UNSW (LL 0.778 vs 0.805) and well below it on WUSTL (0.745 vs 0.979) |
| `attack_summary.csv` | Mean per attack condition and dataset: ROC-AUC and chance-adjusted PR-AUC (LL), BWT, new-task share, contamination (final and max), persistence | Basis of the H1–H4 tests |
| `attack_tests.csv` | Every pre-specified attack test (H1/plasticity fix, H2, H3, H4), with *p*, Holm *p* and verdict | **H1:** a new task holds only 2.6% (WUSTL) / 2.9% (UNSW) of the published memory; the plasticity fix raises it to about 10–11%. **H4:** quiet poison is admitted more than loud poison on both datasets (Holm *p* ≤ 0.008). **H2/H3:** not supported; no target with mid-range clean detection exists |
| `h5_contamination.csv` | H5 contamination per attack: ungated (G0) vs both gates with the quota and with the cap form of the share rule | Quota cuts the UNSW floods from 52% / 45% / 66% to 7% / 5% / 11%, but lets in poison on WUSTL that the summariser had dropped (0% → 2–4%). The cap avoids that but leaves most of the flood (66% → 51%) |
| `defence_quota_tests.csv`, `defence_cap_tests.csv` | All H5 (contamination, recovery, learning) and H6 (cost, clean detection) tests for each Gate 2 form | **H6:** each form costs clean ROC-AUC on one dataset: quota on UNSW (0.731 → 0.652), cap on WUSTL (0.808 → 0.732). Time cost is negligible |
| `sensitivity_wilcoxon.csv` | The primary tests repeated with the Wilcoxon signed-rank test | No primary verdict changes |

## Figures (`figures/`)

| File | Paper figure | Shows |
|---|---|---|
| `results_tradeoff.png` | `fig:tradeoff` | H1: new-task share against clean detection, published memory (P) vs plasticity fix (F), per dataset |
| `results_contamination.png` | `fig:contam` | H5: contamination per attack under G0, quota and cap |
| `method_levels.png` | `fig:levels` | Methodology: the severity-to-level map and each level's row budget (γ = 2, the WUSTL setting) |
| `method_entry.png` | `fig:entry` | Methodology: composition of one level-1 memory entry on WUSTL: the 176 new rows the published summariser kept (seed 0) vs the 626 rows the plasticity fix reserves |

## Interpretation in brief

Traffic-only poison reaches the replay memory through the summarise-to-budget step, not the drift test. The
largest floods come from a first-task attacker who also shapes the preprocessing (UNSW, 10% budget: 66% of the
memory). The two forms of the per-cluster share rule fail in opposite ways: the quota guarantees poison a share
the summariser would have dropped, while the cap keeps the summariser's choice and so leaves most of the flood.
Building the first memory from vetted traffic would close the route behind the largest floods. The full
discussion is in Sections 4–5 of the paper (`paper/main.pdf`).
