# Reversible Data Hiding in Telegram Animated Stickers: Prediction-Error Expansion and Difference Expansion on Lottie Keyframes

| | |
|---|---|
| **Name** | Fikri Haykal |
| **NRP** | 6025261026 |
| **Keywords** | Reversible data hiding, prediction-error expansion, difference expansion, vector animation, Lottie, Telegram stickers |
| **License** | Source code (`src/`): MIT License. Paper, results, and documentation: CC BY 4.0. Full texts and exceptions in [`LICENSE`](LICENSE) |

## Abstract

Animated stickers on Telegram look like short videos, yet each one is a Telegram sticker (TGS) file: a gzip-compressed JavaScript Object Notation (JSON) document in the Lottie format whose motion is stored as keyframe numbers. Those numbers can carry a hidden message, but the sticker must come back exactly as it was without the receiver seeing the original. This study adapts two reversible data hiding (RDH) methods, prediction-error expansion (PEE) and difference expansion (DE), to the time axis of the keyframes, with structure-based slot discovery, an exact decimal-to-integer mapping, and a self-describing 128-bit header. Both methods are evaluated with four reversibility levels, and with peak signal-to-noise ratio (PSNR) and structural similarity index (SSIM) measured both on the keyframe numbers and on the rendered frames.

## What is in this folder

```text
6025261026_FikriHaykal/
├── README.md       this file
├── datasets.md     the Telegram sticker sets used as covers, and why they are not included
├── paper/          the paper: LaTeX source, bibliography, figures, and compiled PDF
├── src/            source code (Stegiano)
└── results/        results.zip: raw numbers and HTML reports of every experiment run
```

| Item | What it is for |
|---|---|
| [`src/`](src/) | The implementation, called Stegiano. It hides a message in the keyframe numbers of a Telegram animated sticker and later recovers both the message and the original sticker exactly. It has three parts: `stegiano_core`, the library that implements PEE, DE, and histogram shifting; Presaka, a command-line tool for embedding, testing, measuring distortion, and running experiments; and Grahaka, a FastAPI service with a Telegram bot that receives stickers and extracts the hidden message. The folder is a complete code repository on its own, with its own dependencies and Docker setup |
| [`paper/`](paper/) | The paper draft. `article.tex` is the source, `article.bib` the bibliography, and `article.pdf` the compiled paper. Figures sit next to them in their original format (PNG or PDF), numbered in the order they appear (`fig1-…` to `fig8c-…`). `IEEEtran.cls` and `IEEEtran.bst` are included so it compiles with `latexmk -pdf article.tex` inside the folder |
| [`results/`](results/) | The output of the 48 main runs and 6 ablation runs behind the paper: per-sticker CSV and JSON files plus offline HTML reports, packed into a single archive, `results.zip`, to be extracted in place. No sticker files are included. How to extract it, folder naming, and every column are explained in [`results/README.md`](results/README.md) |
| [`datasets.md`](datasets.md) | The seven public sticker sets that were downloaded, how the 50 covers were selected from them, how to rebuild that set, and why the stickers themselves are not redistributed |

**For everything about the code**, including installation, a walkthrough from cloning to running each tool, the project structure, every command and setting, the method, and the experiment design, see **[`src/README.md`](src/README.md)**.

## Quick start

```bash
cd src
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
export PYTHONPATH=.
python -m presaka doctor
```

Then put any Telegram animated sticker (`.tgs`) in `src/data/standalone/cover/` and continue with [section 4 of the code README](src/README.md#4-tutorial-presaka-one-sticker).

## Environment and versions

| Item | Version |
|---|---|
| Language | Python ≥ 3.11 (Docker image: Python 3.12-slim) |
| Dependency management | [`src/requirements.txt`](src/requirements.txt), [`src/pyproject.toml`](src/pyproject.toml), [`src/Dockerfile`](src/Dockerfile) + [`src/docker-compose.yml`](src/docker-compose.yml) |
| Libraries | typer ≥ 0.12, rich ≥ 13, cryptography ≥ 42, argon2-cffi ≥ 23, fastapi ≥ 0.115, python-multipart ≥ 0.0.9, uvicorn ≥ 0.32, aiogram ≥ 3.13, httpx ≥ 0.27, pydantic-settings ≥ 2.6, rlottie-python ≥ 1.3, pillow ≥ 10, numpy ≥ 2, scikit-image ≥ 0.24 (with SciPy), matplotlib ≥ 3.9 |
