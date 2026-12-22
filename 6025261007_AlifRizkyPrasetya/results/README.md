# Results

All results compare **IRJT-Secure** (+1 encryption) with the **proposed method** (keyed permutation,
key = Python `random` with seed 554403). Covers: 4 SIPI images and 4 medical DICOM images.
In every run, the secret data and the cover image were recovered exactly.

## Tables (`tables/`)

| File | Content |
|---|---|
| `quality_per_run.csv` | PSNR, MSE, and SSIM (mean of the four stego images) for each method, image, k = 1–5, and payload 1–100 kb (880 runs) |
| `benchmark_by_k.csv` | mean of `quality_per_run.csv` for each k (Table 9 of the paper) |
| `factor_effect.csv` | effect of each factor on the PSNR in the full-factorial analysis (Table 6) |
| `key_ranking.csv` | all 140 generator–seed pairs, ranked by mean PSNR difference (Table 7 shows the top 5 and bottom 2) |
| `cover_type.csv` | black pixels, skipped pixels, and mean PSNR of each cover image (Table 8) |

**Main result.** The proposed method gives a higher PSNR than IRJT-Secure for every image, k, and payload:

| k | PSNR IRJT-Secure (dB) | PSNR proposed (dB) | Gain (dB) |
|---|---|---|---|
| 1 | 51.05 | 66.18 | +15.13 |
| 2 | 50.91 | 64.31 | +13.41 |
| 3 | 50.47 | 60.32 | +9.84 |
| 4 | 49.34 | 55.48 | +6.14 |
| 5 | 46.99 | 50.26 | +3.27 |

The +1 encryption changes about half of all pixels, so IRJT-Secure stays near 51 dB even for small
payloads. The permutation only changes the order of the four stego values, so the mean MSE stays the
same as before encryption.

**Factor analysis.** 7 seeded generators × 20 seeds × 8 images × 4 payload sizes × 10 messages ×
5 values of k = 224,000 runs. The payload size (η² = 60.6%) and k (38.8%) explain more than 99% of
the variance of PSNR. The cover image (0.38%) and the message (0.11%) have a small effect. The
generator and the seed have no measurable effect (η² ≈ 0%); the best and the worst pair differ by
less than 0.001 dB. Python `secrets` was not used, because it cannot be seeded.

**Cover type.** The DICOM images have a dark background, so 21–61% of their pixels are skipped at
k = 5, against at most 6.2% for the SIPI images. This lowers the capacity. Their PSNR is on average
0.85 dB lower than that of the SIPI images (0.05 dB at k = 1, 1.41 dB at k = 5), and the SSIM is still
at least 0.98.

## Figures (`figures/`)

| File | Content |
|---|---|
| `fig1-flowchart.png` | flowchart of the proposed method (steps added to IRJT-Secure in yellow) |
| `fig2-psnr-vs-payload.png` | PSNR vs payload size for each image |
| `fig3-ssim-vs-payload.png` | SSIM vs payload size for each image |
| `fig4-mse-vs-payload.png` | MSE vs payload size for each image |
| `fig5-histograms-baboon.png` | cover, four encrypted stego images, and histograms (Baboon) |
| `fig6-histograms-ct-chest.png` | cover, four encrypted stego images, and histograms (CT-Chest) |
| `fig7-mse-unchanged.png` | MSE after permutation vs MSE before encryption (the points lie on one line) |
| `fig8-cover-sipi-vs-dicom.png` | the eight covers with histograms; the gray areas are the skipped pixel values at k = 5 |
| `fig9-benchmark.png` | mean PSNR of IRJT-Secure and the proposed method |

The figures are the same as in `paper/article.pdf`.
