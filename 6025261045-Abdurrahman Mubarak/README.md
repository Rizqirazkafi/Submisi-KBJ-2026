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

This repository is an independent reimplementation in Python/Numba inspired by the MAF-PPVO methodology of Mao et al. (Expert Systems with Applications, vol. 334, p. 134584, 2027; DOI: https://doi.org/10.1016/j.eswa.2026.134584). The original authors' MATLAB source code is not included or redistributed in this repository; readers who require the original MATLAB scripts should refer directly to the authors' GitHub repository:
- **Original MATLAB Reference Code (mnx-ss):** https://github.com/mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding

---

## Repository Structure

```text
6025261045-Abdurrahman Mubarak/
├── README.md                  # Research metadata, abstract, structure, and software versions
├── LICENSE                    # Dual license index (points to paper/LICENSE & src/LICENSE)
├── datasets.md                # 32 benchmark sources & SHA-256
├── paper/
│   ├── LICENSE                # CC BY 4.0 license for manuscript, figures, & documentation
│   ├── latex/
│   │   ├── main.tex           # IEEE-style LaTeX source
│   │   ├── references.bib     # Verified BibTeX bibliography
│   │   └── figures/           # TikZ/Python figures and PDF version
│   ├── pdf/
│   │   └── main.pdf           # Compiled final manuscript PDF
│   └── word/
│       └── main.docx          # Word (.docx) version of the manuscript
├── results/
│   ├── README.md                  # Results guide & schemas
│   ├── 01_main_factorial/         # 3x3 matrix & data summaries
│   ├── 02_per_dataset_runs/       # Per-dataset raw CSVs
│   ├── 03_ablations/              # Component & grid ablations
│   ├── 04_audits_and_mechanisms/  # Audits, correlations, & curves
│   ├── figures/                   # 250-DPI PNG figure previews
│   └── logs/                      # Benchmark and pytest logs
└── src/
    ├── LICENSE                # MIT License for source code & scripts
    ├── maf_ppvo/              # Python/Numba implementation of MAF-PPVO & extensions
    ├── scripts/               # Runner and audit scripts
    ├── tests/                 # Unit and regression tests
    ├── data/                  # Benchmark datasets & manifests
    ├── reproduce.md           # Setup & reproduction guide
    ├── run_experiments.py     # Main experiment runner entry point
    ├── pyproject.toml         # Package metadata
    ├── pytest.ini             # Pytest config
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
pytest tests/test_io_utils.py tests/test_layers.py tests/test_prediction.py tests/test_mapping.py tests/test_embed.py tests/test_extract.py tests/test_reversibility_and_reference.py -v
```

To regenerate all LaTeX/Matplotlib manuscript figures from archived CSVs:

```bash
python paper/latex/figures/reproduce_figures.py
```

---

## License Scope

Separate license files are maintained per artifact category:

- **Source Code ([`src/LICENSE`](src/LICENSE))**: **MIT License** — applies to `src/` and Python figure-generation scripts in `paper/latex/figures/*.py`.
- **Paper, Figures, Results & Documentation ([`paper/LICENSE`](paper/LICENSE))**: **Creative Commons Attribution 4.0 International (CC BY 4.0)** — applies to `paper/`, `results/`, `README.md`, and `datasets.md`.
- **Standard-5 Benchmark Images (`src/data/standard5/`) & Upstream Reference**: The five standard grayscale BMPs originate from Mao et al. (2027) and are included solely for reproducible academic benchmarking. For the authors' original MATLAB implementation, see [mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding](https://github.com/mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding).

See [`LICENSE`](LICENSE) for the root index, [`paper/LICENSE`](paper/LICENSE) for the paper license, and [`src/LICENSE`](src/LICENSE) for the code license.

---
