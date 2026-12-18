# Results

Experiment: 8 grayscale USC-SIPI images (256 x 256) x 5 message sizes (1,000 / 5,000 / 10,000 /
20,000 / 30,000 random bits, seed 0) x 5 variants = 200 runs. All numbers are averages over the
eight images unless stated otherwise. Produced by `src/IrsyadStego_implement.ipynb`.

Variants:

| Name | Anchor | Candidate order | Range check |
|---|---|---|---|
| Original (paper) | 3rd pixel | left to right | no |
| v4 | 3rd pixel | left to right | yes |
| v4 + middle anchor | 2nd pixel | left to right | yes |
| v4 + smallest abs(d) first | 3rd pixel | smallest abs(d) first | yes |
| v4 + middle + smallest abs(d) | 2nd pixel | smallest abs(d) first | yes |

## Capacity (mean, bits)

| Variant | Capacity |
|---|---|
| Original (paper) | 45,192 |
| v4 | 45,178 |
| v4 + middle anchor | 47,312 |
| v4 + smallest abs(d) first | 45,178 |
| v4 + middle + smallest abs(d) | 47,312 |

The middle anchor raises capacity by 4.7%. Usage order does not change capacity.

## PSNR (dB) by message size

| Bits | Original | v4 | v4 + middle | v4 + smallest abs(d) | v4 + middle + smallest abs(d) |
|---|---|---|---|---|---|
| 1,000 | 61.47 | 61.47 | 61.38 | 69.24 | 69.24 |
| 5,000 | 54.35 | 54.35 | 54.20 | 62.34 | 62.34 |
| 10,000 | 51.32 | 51.33 | 51.20 | 59.28 | 59.28 |
| 20,000 | 48.18 | 48.19 | 48.12 | 56.32 | 56.32 |
| 30,000 | 46.44 | 46.46 | 46.34 | 52.40 | 52.80 |

## SSIM by message size

| Bits | Original | v4 | v4 + middle | v4 + smallest abs(d) | v4 + middle + smallest abs(d) |
|---|---|---|---|---|---|
| 1,000 | 0.9999 | 0.9999 | 0.9999 | 1.0000 | 1.0000 |
| 5,000 | 0.9987 | 0.9987 | 0.9987 | 0.9998 | 0.9998 |
| 10,000 | 0.9971 | 0.9971 | 0.9971 | 0.9996 | 0.9996 |
| 20,000 | 0.9944 | 0.9942 | 0.9944 | 0.9993 | 0.9993 |
| 30,000 | 0.9922 | 0.9920 | 0.9921 | 0.9984 | 0.9986 |

## MSE by message size

| Bits | Original | v4 | v4 + middle | v4 + smallest abs(d) | v4 + middle + smallest abs(d) |
|---|---|---|---|---|---|
| 1,000 | 0.055 | 0.055 | 0.056 | 0.008 | 0.008 |
| 5,000 | 0.278 | 0.278 | 0.289 | 0.038 | 0.038 |
| 10,000 | 0.557 | 0.557 | 0.575 | 0.077 | 0.077 |
| 20,000 | 1.119 | 1.118 | 1.144 | 0.152 | 0.152 |
| 30,000 | 1.663 | 1.660 | 1.717 | 0.404 | 0.361 |

## PSNR (dB) per image at 30,000 bits

| Image | Original | v4 | v4 + middle | v4 + smallest abs(d) | v4 + middle + smallest abs(d) |
|---|---|---|---|---|---|
| Aerial | 45.44 | 45.44 | 45.13 | 50.66 | 51.62 |
| Baboon | 45.68 | 45.68 | 45.33 | 49.43 | 50.13 |
| Boat | 45.63 | 45.63 | 45.53 | 53.38 | 53.44 |
| Chemical plant | 44.98 | 44.99 | 44.73 | 51.82 | 52.67 |
| Clock | 46.78 | 46.78 | 47.03 | 54.32 | 54.55 |
| Moon Surface | 44.67 | 44.67 | 44.62 | 51.68 | 51.97 |
| Pepper | 45.25 | 45.27 | 45.14 | 53.39 | 53.49 |
| Resolution Chart | 53.10 | 53.23 | 53.20 | 54.56 | 54.56 |

(The per-image table at 10,000 bits is printed in the notebook output.)

## Recovery and range check

All five variants recovered the original image and all message bits exactly in all runs.
The original version produced 29,995 stego pixel values outside 0..255 over its 40 runs; the
four range-checked variants produced none (they were recovered through a real 8-bit PNG round trip).

## Figures

- `psnr_ssim_vs_message_size.png`: PSNR (left) and SSIM (right) against message size for the five variants.
- `anchor_position_mean_difference.png`: mean absolute difference between the anchor and the other two pixels, by anchor position (middle: 9.94, ends: 12.58).
- `mse_vs_zero_difference_bound.png`: measured MSE against the zero-difference bound 0.5n/N.

## Brief explanation

Choosing the middle pixel as anchor gives more candidates (+4.7% capacity) at a small PSNR cost
(0.07 to 0.15 dB) when candidates are used left to right. Using the candidates with the smallest
abs(d) first improves PSNR by about 8 dB up to 20,000 bits, and the middle anchor adds 0.40 dB on
top of that at 30,000 bits (52.80 vs 52.40 dB). See `paper/article.pdf` for the full analysis.
