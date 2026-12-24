# Source Code — 3T-ACE

## Files
- `uji.py`: Main benchmark evaluating Baseline (Putri & Ahmad, 2025) vs **3T-ACE** across payloads of 1–200 kb (capacity per tier, PSNR, Recovery Rate, and lost bits).
- `ssim.py`: Computes PSNR and SSIM using `skimage.metrics.structural_similarity` (`data_range=255`, 7×7 window) and exports `hasil_ssim.csv`.
- `pixel.py`: Step-by-step inspector printing the 3×3 neighborhood, mean, standard deviation (`sigma`), range (`R`), and Shannon entropy (`H`) of a target pixel.
- `requirements.txt`: Exact Python library dependencies.

## How to Run
1. Place the benchmark images (`4.2.03.tiff`, `4.2.07.tiff`, `boat.512.tiff` or `Baboon.png`, `Peppers.png`, `Boat.png`) and the five DICOM folders (`Hand`, `Leg`, `Head`, `Abdominal`, `Chest` as listed in `../datasets.md`) inside `src/`.
2. Install dependencies: `pip install -r requirements.txt`
3. Run capacity, PSNR, and RR evaluation: `python uji.py`
4. Run SSIM evaluation: `python ssim.py`
5. Inspect a single 3×3 patch manually: `python pixel.py`
