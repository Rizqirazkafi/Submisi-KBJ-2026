# Defending a Self-Updating IoT Intrusion Detector Against Traffic-Only Replay Memory Poisoning

- **Full Name:** David Ochieng' Agit
- **NRP:** 6025261040
- **Supervisor / co-author:** Tohari Ahmad
- **Institution:** Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS), Surabaya, Indonesia
- **Course:** Komputasi Berbasis Jaringan (KBJ) — Master's Program (S2)

## Abstract
Self-updating intrusion detectors refill a replay memory from live traffic, so anyone who can send traffic can reach the memory update without labels, model access, or write access. We study this threat on CITADEL, a label-free continual IoT detector, using a re-implementation (the original code is not public) that traces every memory row, on WUSTL-IIoT and UNSW-NB15 with 15 paired seeds. The published memory learns little from new traffic: a new task holds only 2.6–2.9% of it after its own update. Poison still enters through the summarise-to-budget step rather than the drift test, and quiet poison is admitted more than loud poison on both datasets. At a 10% budget, a first-task attacker who also shapes the preprocessing fills on average 66% of the UNSW-NB15 memory. We evaluate a detector-ranked admission gate and a per-cluster share rule in two forms. Each cuts contamination on its target route at negligible time cost; the stricter quota form reduces the largest flood from 66% to 11%. However, the quota admits poison that the summariser would have dropped, the cap leaves most of the flood in place, and each costs clean detection on one dataset. Contamination did not measurably hide the chosen target, because no available target has mid-range clean detectability; overall detection fell significantly in only one condition (uncorrected), in which no poison was stored. Building the first memory from vetted traffic would likely close the route behind the largest floods, and defences should also be tested on routes the baseline already blocks.

## Keywords
`Intrusion detection`, `Continual learning`, `Data poisoning`, `Anomaly detection`, `Internet of Things`, `Replay memory`

## License Scope
See [`LICENSE`](./LICENSE) for full details:
- **Source Code (`src/`):** MIT License.
- **Paper, Figures & Results (`paper/`, `results/`, `README.md`, `datasets.md`):** Creative Commons Attribution 4.0 International (`CC BY 4.0`).
- The datasets are not redistributed and keep their own terms (see [`datasets.md`](./datasets.md)).

## Directory Structure
```text
6025261040_David-Ochieng-Agit/
├── README.md
├── LICENSE
├── datasets.md
├── paper/
│   ├── main.pdf                    # compiled paper
│   ├── main.tex                    # Elsevier elsarticle source (front matter, statements)
│   ├── references.bib
│   ├── highlights.txt
│   ├── sections/                   # 01_introduction … 06_conclusion
│   └── figures/                    # Fig. 1 (pipeline_ours.pdf + .drawio source), chart PNGs and their scripts
├── src/                            # the experiment code (Python package + notebooks + tests)
│   ├── pyproject.toml
│   ├── src/robust_citadel/         # data, tasks, features, model, memory, gates, poison, runner, metrics, stats
│   ├── notebooks/                  # 00 data inventory · 01 baseline · 02 attack · 03 defence · 04 results
│   ├── results/runs/               # 2,212 run files behind the paper (one JSON per run)
│   ├── results/logs/               # original Kaggle logs
│   ├── tests/                      # equivalence with the original experiment code, gates, statistics
│   └── docs/                       # assumptions, reproducibility, threat model, UNSW-NB15 tuning
└── results/
    ├── README.md                   # explanation of every table and figure
    ├── tables/                     # CSV tables (fidelity, attack and defence tests, Wilcoxon check)
    └── figures/                    # result and methodology figures
```

`src/` is a snapshot of the public code repository https://github.com/Agitdavid/citadel-memory-poisoning
(commit b817901) and keeps its layout, so the notebooks and tests run inside it unchanged. See `src/README.md` for which notebook
section produces each paper item.

## Environment & Reproducibility

### Software & Library Versions
- **Programming Language:** Python ≥ 3.11
- **Experiment runs (Kaggle, one NVIDIA T4 GPU per session):** Python 3.13.16, PyTorch 2.11 + CUDA 13.0,
  NumPy 2.1, pandas 2.3, scikit-learn. The WUSTL-IIoT baseline runs used an earlier image (Python 3.13.15,
  PyTorch 2.11 + CUDA 12.8); see `src/docs/reproducibility.md`.
- **Key libraries (minimum versions, from `src/pyproject.toml`):**
  - `numpy >= 2.1`
  - `pandas >= 2.2`
  - `scipy >= 1.13`
  - `scikit-learn >= 1.5`
  - `torch >= 2.4`
  - `pyarrow >= 16`
  - `matplotlib >= 3.9`
  - development and notebooks: `pytest >= 8`, `ruff >= 0.6`, `nbformat >= 5.10`, `nbconvert >= 7.16`,
    `ipykernel >= 6.29`
- **Paper:** LaTeX with Elsevier's `elsarticle` class (compiles as-is on Overleaf).

### Setup Instructions
```bash
cd 6025261040_David-Ochieng-Agit/src
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Linux / macOS:
source .venv/bin/activate

pip install -e ".[dev]"
```

### Rebuilding the Paper's Tables and Figures (~1 minute)
Rebuilds every table, statistic and figure from `src/results/runs/` and checks 88 numbers printed in the paper:
```bash
jupyter nbconvert --to notebook --execute notebooks/04_results_and_figures.ipynb
```

### Checking the Code
```bash
pytest tests/test_gates.py tests/test_stats.py   # fast unit tests
pytest                                           # full suite incl. equivalence, about 20 minutes on a CPU
```
`tests/test_equivalence.py` re-runs every phase on a small synthetic dataset and requires each result field to
equal the run files the original experiment notebooks produced (`tests/reference/`).

### Re-running the Experiments
Notebooks `01_baseline`, `02_attack` and `03_defence` produce the run files. Without a dataset attached they run a
small synthetic version on the CPU in minutes. The paper's runs need the datasets (`datasets.md`) and a CUDA GPU;
runtimes per phase are in `src/docs/reproducibility.md` (between 0.9 h and 8.6 h per session on one T4).

## Use of AI Assistance
Claude (Anthropic) was used to help write the experiment, analysis and plotting code and to draft and edit the
text; the authors reviewed all of it and take full responsibility, as declared in the paper.
