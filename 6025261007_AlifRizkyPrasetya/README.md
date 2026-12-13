# Keyed Permutation Encryption for Imperceptible Quadristego Image Steganography

- **Full name:** Alif Rizky Prasetya
- **NRP:** 6025261007
- **Course:** Network Centric Computation (KBJ), Department of Informatics, ITS, 2026

## Abstract

Reversible data hiding (RDH) hides secret data in a cover image so that both the data and the original
image can be recovered exactly. A good RDH method must also be imperceptible: the stego images should
look the same as the cover. IRJT-Secure is a recent RDH method that hides data in four stego images. It
then encrypts the four images by adding random key bits (+1). But this encryption changes about half of
all pixels, also pixels that carry no data. So the peak signal-to-noise ratio (PSNR) cannot go above
about 51 dB, even for a small payload. This paper replaces the +1 encryption with a keyed permutation.
At every pixel, the four stego values are put in a new order chosen by a secret key. No new value is
added. The study focuses only on imperceptibility; robustness and security against steganalysis are
outside its scope. The permutation keeps the mean squared error of the stego images unchanged for any
key. The data and the cover image are still recovered exactly. The method was tested on four standard
images and four medical DICOM images, with payloads of 1–100 kb and embedding parameters k = 1–5. It gave
a higher PSNR than IRJT-Secure in every case, by 0.81 to 29.56 dB, and an SSIM of at least 0.98. A
full-factorial analysis with 224,000 runs covered 7 seeded random generators and 20 seeds. The payload
size and k explained more than 99% of the variance of PSNR, and the generator and the seed had no
measurable effect. The DICOM images have a lower PSNR at large k, mainly because the skipped dark
background still gives the base value g in the original code.

**Keywords:** reversible data hiding, Quadristego, keyed permutation, imperceptibility,
pseudo-random number generator

## Contents

| Path | Description |
|---|---|
| `paper/` | paper source (`article.tex`, `article.bib`, tables, figures) and `article.pdf` |
| `src/` | source code: the proposed method (notebook), the full-factorial experiment (`run_factorial.py`), the original IRJT-Secure notebook, cover images, and payloads |
| `results/` | result tables (CSV) and figures, with a short explanation in `results/README.md` |
| `datasets.md` | links to the datasets |
| `requirements.txt` | Python packages and versions |

## How to run

```bash
cd src
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r ../requirements.txt
```

Open `src/IRJT-1-Permutasi.ipynb` (Jupyter or VS Code, with `src/` as the working folder) and run
all cells. You can change the cover image (`img_path`), the secret data (`secret_bits_path`, a binary
or text `.txt` file), `k` (1 to 5), and the secret key (`random.seed(...)`).
`src/IRJT-Secure.ipynb` is the original method with the +1 encryption, for comparison.

To repeat the full-factorial experiment of Section 4.3 (224,000 runs: 7 generators × 20 seeds ×
8 images × 4 payload sizes × 10 messages × 5 values of k):

```bash
cd src
python run_factorial.py --quick      # small test, a few seconds
python run_factorial.py              # full experiment, about 25 minutes with 4 processes
python run_factorial.py --summary    # print the summary again (recovery, PSNR by k, eta squared, key ranking)
```

The results are saved in `src/factorial_results.csv`. If the run stops, start it again: finished
configurations are skipped. Use `--workers N` to change the number of processes. The script uses
`fork`, so it runs on Linux or macOS (on Windows, use WSL).

To build the paper: `cd paper && tectonic article.tex`.

## License

- **Source code** (`src/`): MIT License. The original IRJT-Secure code is also MIT licensed
  (Copyright (c) 2025 IrsyadFikriansyah).
- **Paper, results, and figures** (`paper/`, `results/`): Creative Commons Attribution 4.0
  International (CC BY 4.0).
- **Cover images:** the SIPI images follow the terms of the USC-SIPI database. The medical images
  come from TCIA collections under CC BY 3.0 and CC BY 4.0. See `datasets.md`.

The full text is in `LICENSE`.

## Software versions

No container is used, so the versions are listed here.

| Item | Version |
|---|---|
| Programming language | Python 3.12.3 |
| numpy | 2.5.4 |
| opencv-python-headless | 5.0.0.93 |
| scikit-image | 0.26.0 |
| matplotlib | 3.11.2 |
| pandas | 3.0.6 |
| ipykernel (Jupyter kernel) | 7.4.0 |
| LaTeX engine for the paper | Tectonic 0.17.0 |
| Operating system used for the tests | Ubuntu 24.04.5 LTS on WSL2 |
