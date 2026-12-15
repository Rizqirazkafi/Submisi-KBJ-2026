# How Much Adaptivity Does MAF-PPVO Need? Analysis of Multi-Attribute Fusion Weights and Inter-Layer Parameters with Side-Information Auditing

- **Author:** Abdurrahman Mubarak
- **NRP:** `6025261045`
- **Affiliation:** Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS), Surabaya, Indonesia (`6025261045@student.its.ac.id`)

---

## Abstract

Reversible data hiding (RDH) embeds a secret message into an image while allowing bit-identical recovery of the original cover image and message. MAF-PPVO, a recent pixel-value-ordering scheme, selects prediction contexts by ranking neighboring pixels with three fusion weights (coefficients that balance feature similarity, prediction closeness, and texture complexity) and searches its context parameters only once, in the first of four embedding layers. This paper examines how much headroom these two fixed choices leave on 32 grayscale images at 10,000 and 20,000 bits, comparing a single fixed weight vector (Rule B) and per-image selection from ten candidates (Rule C) alongside per-layer re-selection of the context parameters via full and local-window search, with border-pixel in-band penalty measurements from five standard benchmark images. Every capacity-feasible run recovers the image and message without error. Across Seeds 1–4, fixed Rule B yields +0.0337 dB gross across 252/256 valid runs (failing *Baboon* at 20,000 bits) at 0 extra bits and 1x encoder time, while per-image Rule C adds a matched +0.0347 dB (256/256 valid; +0.0699 dB gross vs. baseline, estimated +0.0603 dB net after +4-bit in-band metadata cost) at roughly 11x nominal encoder time (44.77 s at 10k; 106.22 s at 20k) and shares 1x decoding cost with single-pass variants. Per-layer parameter search adds +0.0145 to +0.0185 dB gross, which drops to -0.0042 to -0.0002 dB net after +18-bit in-band cost, while local-window pruning cuts search time by up to 24.7% relative to full search (~2.97x baseline search time). Roughly half of the combined-matrix weight-tuning gain (49.2% matched across all 32 images, though only 27.5% on Kodak-24 and accompanied by *Baboon* 20,000-bit capacity failure) is obtained by one fixed weight vector at no extra cost; per-image selection adds a further 0.03 to 0.04 dB on the evaluated image at about eleven times the nominal encoder time, and per-layer parameter search loses its small gain to metadata overhead under the current proxy.

## Keywords

Reversible data hiding, pixel value ordering, multi-attribute fusion, context weight adaptation, inter-layer parameter optimization, side-information auditing.

---

## Implementation Scope & Reference Repository

This repository is an **independent reimplementation in Python/Numba** inspired by the MAF-PPVO methodology of Mao et al. (*Expert Systems with Applications*, vol. 334, p. 134584, 2027). The original authors' MATLAB source code is not included or redistributed in this repository; readers who require the original MATLAB scripts should refer directly to the authors' GitHub repository:

- **Original MATLAB Reference Code (mnx-ss):** https://github.com/mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding

---

## Repository Structure

```text
6025261045-Abdurrahman Mubarak/
├── README.md                  # Research metadata, abstract, structure, and software versions
├── LICENSE                    # Dual license (MIT for source code; CC BY 4.0 for paper/results/docs)
├── datasets.md                # Full provenance & SHA-256 manifest for all 32 benchmark images
├── paper/
│   ├── latex/
│   │   ├── main.tex           # IEEE-style LaTeX source
│   │   ├── references.bib     # Verified BibTeX bibliography
│   │   └── figures/           # Reproducible TikZ/Python figure sources, PDFs, & reproduce_figures.py
│   ├── pdf/
│   │   └── main.pdf           # Compiled final manuscript PDF
│   └── word/
│       └── main.docx          # Word (.docx) version of the manuscript
├── results/
│   ├── README.md                  # Findings summary, subfolder guide, file schemas, & figure gallery
│   ├── 01_main_factorial/         # Core 3x3 factorial matrix (combined_matrix/) & dataset stats (dataset_summaries/)
│   ├── 02_per_dataset_runs/       # Stage-by-stage raw CSVs for standard5/, confirm3/, & kodak24/
│   ├── 03_ablations/              # Component/attribute (B1-B5), parameter-grid (C1-C3), & multiseed ablations
│   ├── 04_audits_and_mechanisms/  # In-band metadata penalty audits, ACC-PSNR correlation, & payload curves
│   ├── figures/                   # Rendered 250-DPI PNG previews of all 8 manuscript figures
│   └── logs/                      # Raw execution, benchmark timing, and pytest logs
└── src/
    ├── maf_ppvo/              # Independent Python/Numba reimplementation of MAF-PPVO & extensions
    ├── scripts/               # Experiment runners, statistical aggregators, and audit scripts
    ├── tests/                 # Unit, reversibility, and numerical regression tests
    ├── data/                  # Standard-5 BMPs, Confirm-3 (USC-SIPI), & Kodak-24 datasets + manifests
    ├── reproduce.md           # Step-by-step setup and reproduction commands
    ├── run_experiments.py     # Main experiment runner entry point
    ├── pyproject.toml         # Package metadata
    ├── pytest.ini             # Pytest discovery configuration
    └── requirements.txt       # Python package dependencies
```

---

## Quick Start

Full reproduction and unit-test instructions are documented in [`src/reproduce.md`](src/reproduce.md), and raw tables plus rendered plots are summarized in [`results/README.md`](results/README.md).

```bash
cd src
python -m venv .venv
.\.venv\Scripts\Activate.ps1   # Windows PowerShell (or source .venv/bin/activate on Linux/macOS)
pip install -r requirements.txt
pip install -e . --no-build-isolation
pytest tests/test_io_utils.py tests/test_layers.py tests/test_prediction.py tests/test_mapping.py tests/test_embed.py tests/test_extract.py tests/test_reversibility_and_reference.py -v
```

To regenerate all LaTeX/Matplotlib manuscript figures from archived CSVs:

```bash
python paper/latex/figures/reproduce_figures.py
```

---

## License Scope

- **Source Code** (`src/` and `paper/latex/figures/*.py`): **MIT License**.
- **Paper, Figures, Results & Documentation** (`paper/`, `results/`, `README.md`, `datasets.md`): **Creative Commons Attribution 4.0 International (CC BY 4.0)**.
- **Standard-5 Benchmark Images (`src/data/standard5/`) & Upstream Reference**: The five standard grayscale BMPs originate from Mao et al. (2027) and are included solely for reproducible academic benchmarking. For the authors' original MATLAB implementation, see [mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding](https://github.com/mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding).

See [`LICENSE`](LICENSE) for the complete license texts.

---

## Software, Language, and Library Versions

Because containerization (Docker/Nix) is not included, exact runtime tool and library versions used to produce and verify the code, experiments, figures, and manuscript are listed below:

| Component | Version | Role |
| :--- | :--- | :--- |
| **Python** | `3.10.6` | Primary programming language for experiments, statistical analysis, and figure scripts |
| **NumPy** | `1.26.2` | Array arithmetic, LSB extraction, and distortion metrics |
| **SciPy** | `1.15.3` | Two-sided Wilcoxon signed-rank tests and image I/O utilities |
| **Numba** | `0.68.1` | JIT-accelerated multi-attribute candidate search and prediction loops |
| **Pillow** | `10.1.0` | Lossless image decoding, BMP/PNG/TIFF handling |
| **Matplotlib** | `3.8.2` | Data visualization (`fig_worked_example`, `fig_pareto_tradeoff`) |
| **scikit-image** | `>= 0.18.0` | SSIM evaluation dependency (listed in `src/requirements.txt`) |
| **pytest** | `>= 7.0.0` | Automated unit and reversibility test runner (`src/requirements.txt`) |
| **LaTeX / BibTeX** | MiKTeX (`pdflatex` + `bibtex`, `IEEEtran`) | Compilation of `paper/latex/main.tex` and TikZ/PGFPlots vector figures |
