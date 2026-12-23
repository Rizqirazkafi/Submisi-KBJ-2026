# Reproducibility Guide

This guide explains how to reproduce every number, table and figure in `paper/article.pdf`
from the code in `src/`. Total run time is a few minutes on a free Google Colab runtime.

## 1. What is reproduced

| Paper item | Where it comes from |
|---|---|
| Table 2 (capacity) | notebook section 5, "Kapasitas rata-rata" |
| Tables 3, 4, 5 (PSNR, MSE, SSIM by message size) | notebook section 5 |
| Table 6 (PSNR per image at 30,000 bits) | notebook section 5, "PSNR per gambar pada 30000 bit" |
| Table 8 (recovery, out-of-range values) | notebook section 5, last two tables |
| Fig. 5 (PSNR and SSIM curves) | notebook section 5 plot (`results/psnr_ssim_vs_message_size.png`) |
| Section 4.1 / Fig. 4 (anchor position, 9.94 vs 12.58) | **not in the notebook**: Eq. (1) computed separately on the eight images (see note below) |
| Section 4.5 / Table 7 / Fig. 6 (zero-difference bound) | bound column is plain arithmetic, Eq. (4): `0.5 * n / 65536`; the measured columns come from the MSE table. Fig. 6 was plotted separately |
| Fig. 1 to 3 | flowcharts, not produced by the notebook |

Expected values are listed in `results/results.md`. Use them as the answer key.

> **Note.** The notebook produces the capacity, quality, recovery and range-check results
> (Tables 2 to 6 and 8, Fig. 5). The anchor-position statistic of Fig. 4 (mean absolute difference
> to the other two pixels of a group, per anchor position, Eq. (1)) and the plots of Figs. 4 and 6
> were computed outside the notebook and are not included in `src/`.

## 2. Requirements

- Python 3 (the results were produced on a Google Colab runtime)
- `numpy`, `pandas`, `matplotlib`, `scikit-image`, `opencv-python` (see `src/requirements.txt`)
- The eight USC-SIPI images (see `datasets.md`)
- Optional, to rebuild the paper: a TeX distribution with `latexmk`, `pdflatex` and `bibtex`
  (packages used: amsmath, graphicx, booktabs, array, caption, cite, microtype, hyperref)

Exact library versions are recorded in the *Environment* section of `README.md` and pinned in `src/requirements.txt`. The notebook also prints them in its first code cell, so you can compare your runtime with the one used for the paper (Python 3.13.18, numpy 2.4.6, pandas 2.2.3, matplotlib 3.10.0, scikit-image 0.25.2, opencv 4.14.0).

## 3. Get the data

1. Download these eight grayscale images from the USC-SIPI Image Database
   (https://sipi.usc.edu/database/): Aerial, Baboon, Boat, Chemical plant, Clock,
   Moon Surface, Pepper, Resolution Chart.
2. Save them as `.tiff` with exactly these names:
   `Aerial.tiff`, `Baboon.tiff`, `Boat.tiff`, `Chemical plant.tiff`, `Clock.tiff`,
   `Moon Surface.tiff`, `Pepper.tiff`, `Resolution Chart.tiff`.

Baboon, Boat and Pepper are 512 x 512 originals. The notebook downsizes every image that is
not 256 x 256 with `cv2.resize(..., interpolation=cv2.INTER_AREA)`, so no manual resizing is needed.
Using other images, other file versions or another interpolation will change the numbers.

## 4. Run the experiment

### Option A: Google Colab (recommended)

1. Upload `src/IrsyadStego_implement.ipynb` to Colab (File > Upload notebook).
2. *Runtime > Run all*.
3. When the upload dialog appears, select the eight `.tiff` files.
4. Wait for the last cell to draw the PSNR/SSIM plot.

### Option B: local Jupyter

```bash
python -m venv .venv && source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r src/requirements.txt jupyter
mkdir -p /content/gambar && cp /path/to/your/*.tiff /content/gambar/
jupyter notebook src/IrsyadStego_implement.ipynb
```

The notebook reads images from `DATA_DIR = "/content/gambar"`. Either create that folder as above
or change `DATA_DIR` in the first code cell of section 1 to your own folder. If the folder already
contains `.tif/.tiff` files, the `google.colab` upload cell is skipped, so it works without Colab.
Then run all cells.

## 5. What makes the run deterministic

- Message bits come from `np.random.default_rng(seed=0)`, one generator shared by the whole loop.
- Bits are drawn in a fixed order: images in alphabetical order, message sizes 1,000, 5,000, 10,000,
  20,000, 30,000, and the same bits are reused for all five variants of a run.
  Do not change the image set, its order or the list of sizes, or the random stream shifts and
  the numbers change slightly.
- There is no other randomness (no training, no sampling).
- Because of this, repeated runs give identical tables.

## 6. Check your result

Compare your output with the answer key below (all averaged over the eight images):

| Check | Expected |
|---|---|
| Mean capacity, original / v4 / v4 + middle | 45,192 / 45,178 / 47,312 bits |
| PSNR at 30,000 bits, v4 | 46.46 dB |
| PSNR at 30,000 bits, v4 + smallest abs(d) first | 52.40 dB |
| PSNR at 30,000 bits, v4 + middle + smallest abs(d) | 52.80 dB |
| MSE at 10,000 bits, v4 / v4 + middle | 0.557 / 0.575 |
| Out-of-range stego values, original | 29,995 |
| Out-of-range stego values, all other variants | 0 |
| Recovery (`pulih_ok`, `bit_ok`) | `True` for every variant |

If these match, all other tables in `results/results.md` will match too. Tiny differences in the
last printed digit can appear with other versions of `scikit-image` (SSIM) or `opencv`
(`INTER_AREA` rounding); large differences mean the data or the seed is different.

## 7. Verify the algorithm on a small example

Section 3 of the notebook runs a 3 x 3 image `[[120,122,119],[30,200,35],[60,58,61]]` with bits
`1011` through every variant and checks that the stego image can be restored exactly
(`pulih identik=True`, `bit sama=True`). Run it first if you want a quick sanity check before
the full experiment.

## 8. Rebuild the paper

```bash
cd paper
latexmk -pdf article.tex      # produces article.pdf
latexmk -c                    # optional: remove build files
```

`article.tex` and `article.bib` need the six `image*.png` files in the same folder.
`article.docx` is the Word version of the same draft.

## 9. Troubleshooting

| Problem | Fix |
|---|---|
| `FileNotFoundError` or empty image list | Check file names and extension (`.tiff`), and that `DATA_DIR` points to the folder |
| `ModuleNotFoundError: cv2` / `skimage` | `pip install opencv-python scikit-image` |
| Image shapes are not 256 x 256 | Use the original USC-SIPI files; the notebook resizes 512 x 512 ones itself |
| `google.colab` import error outside Colab | Put the `.tiff` files in `DATA_DIR` first so the upload cell is skipped |
| Message does not fit (capacity error) | Keep message sizes at or below 30,000 bits; the smallest capacity is 33,907 bits (Baboon) |
| LaTeX reports undefined citations | Run `latexmk` (not a single `pdflatex`) so BibTeX runs |

## 10. Known limits of reproducibility

- Results use a single random seed (no confidence intervals), as stated in Section 6 of the paper.
- Test images are not redistributed here (license of the USC-SIPI database); they must be downloaded.
- Library versions are those listed in `README.md`; other versions may change the last digit of SSIM.
