# Adaptive Anchor Selection for Reversible Image Steganography Based on Difference Expansion

- **Full name:** Lucas Simanihuruk
- **NRP:** 6025261055
- **Course:** Network Centric Computation, Master's program, Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS)

## Abstract

IrsyadStego is a reversible image steganography method built on Difference Expansion (DE). It splits the pixels into groups of three and fixes the third pixel of each group as the anchor. In this paper we ask whether that choice matters, and we propose picking the anchor position that has the smallest mean absolute difference to the other two pixels. On eight test images the middle pixel won in every case, with a mean difference of 9.94 against 12.58 for the two end positions, about 21% lower. Average capacity consequently increases from 45,178 to 47,312 bits (+4.73%). When candidates are used from left to right at the same message size, PSNR drops slightly (by 0.07 to 0.15 dB) and SSIM barely changes. If the candidates with the smallest differences are used first, PSNR improves by roughly 6 to 8 dB over the baseline, and the middle anchor starts to pay off for large messages (52.80 dB against 52.40 dB at 30,000 bits). All variants restore the original image and the message bits exactly.

## Keywords

steganography, difference expansion, reversible data hiding, anchor pixel, capacity

## Declaration of Generative AI Use

During the preparation of this work the author used Claude Sonnet 5.5 (Anthropic) for brainstorming ideas, for help in implementing those ideas. After using this tool, the author reviewed and edited the content as needed and validation.

## License scope

Licenses apply to this author's work only (see `LICENSE`):

- Source code (`src/`): MIT License
- Paper and results (`paper/`, `results/`): Creative Commons Attribution 4.0 International (CC BY 4.0)
- Test images are from the USC-SIPI database and are not covered by these licenses (see `datasets.md`).

## Directory structure

```
6025261055_LucasSimanihuruk/
├── README.md
├── LICENSE
├── datasets.md          URLs of the datasets used
├── REPRODUCIBILITY.md   step-by-step guide to reproduce all results
├── paper/               article.tex, article.bib, article.docx, article.pdf, image1-6.png
├── src/                 IrsyadStego_implement.ipynb, requirements.txt
└── results/             results.md (tables + explanation) and figures
```

## How to reproduce

Full step-by-step guide: see [`REPRODUCIBILITY.md`](REPRODUCIBILITY.md). Short version:

1. Download the eight USC-SIPI images listed in `datasets.md` (keep the file names).
2. Open `src/IrsyadStego_implement.ipynb` in Google Colab (or Jupyter).
3. Run all cells (*Runtime > Run all*). When asked, upload the eight `.tiff` files.
   Outside Colab, put the files in a folder and set `DATA_DIR` in the notebook; the `google.colab` upload cell is then skipped because the folder already contains the images.
4. Tables and plots match `results/results.md`. Messages are random bits with a fixed seed, so results are deterministic.

To build the paper: `cd paper && latexmk -pdf article.tex`.

## Environment

Versions were printed by the version cell at the top of `src/IrsyadStego_implement.ipynb` (Google Colab runtime) when the reported results were produced:

| Component | Version |
|---|---|
| Python | 3.13.18 |
| numpy | 2.4.6 |
| pandas | 2.2.3 |
| matplotlib | 3.10.0 |
| scikit-image (`skimage`) | 0.25.2 |
| opencv-python (`cv2`) | 4.14.0 |

The same versions are pinned in `src/requirements.txt`. Install with `pip install -r src/requirements.txt`.
