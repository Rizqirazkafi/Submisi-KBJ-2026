# Hasil Eksperimen Terpadu 3x3 (Alur Gambar 1 — 32 Citra, 5 Seed, 2 Muatan)

- Kecocokan pilihan $\lambda^*$ Seed 0 antara 10k dan 20k: **9 / 32 citra**.
- Evaluasi bebas-kebocoran kalibrasi (*out-of-message*) diukur pada **Seed 1–4** (`128` uji per metode per muatan, `256` uji gabungan).

## 1. Ringkasan ALL_32 — Out-of-Message (Seed 1–4) vs Baseline A+V0

| Muatan | Metode | Kasus Lolos | Side Info (vs V0) | Mean PSNR (dB) | Δ Gross vs A+V0 | Proyeksi Penalti | Net Gain | Menang/Kalah/Imbang (n=32 Citra) | p_Wilcoxon (Citra) | t_search (s) |
|:---:|:---|:---:|:---:|---:|---:|---:|---:|:---:|---:|---:|
| 10k | A+V0 | 128/128 | +0b | 63.0302 | +0.0000 | +0.0000 | +0.0000 | 0/0/32 | 1.00e+00 | 0.852 |
| 10k | A+H1a | 128/128 | +18b | 63.0483 | +0.0181 | -0.0184 | -0.0003 | 18/8/6 | 1.97e-03 | 3.328 |
| 10k | A+H1b | 128/128 | +18b | 63.0459 | +0.0157 | -0.0184 | -0.0027 | 19/7/6 | 4.12e-04 | 2.401 |
| 10k | B+V0 | 128/128 | +0b | 63.0701 | +0.0398 | +0.0000 | +0.0398 | 20/5/7 | 1.15e-03 | 1.305 |
| 10k | B+H1a | 128/128 | +18b | 63.0894 | +0.0592 | -0.0184 | +0.0408 | 23/6/3 | 5.52e-06 | 4.678 |
| 10k | B+H1b | 128/128 | +18b | 63.0899 | +0.0596 | -0.0184 | +0.0412 | 24/5/3 | 1.67e-06 | 3.834 |
| 10k | C+V0 | 128/128 | +4b | 63.1023 | +0.0721 | -0.0040 | +0.0681 | 26/1/5 | 1.04e-07 | 1.263 |
| 10k | C+H1a | 128/128 | +22b | 63.1124 | +0.0822 | -0.0192 | +0.0629 | 25/2/5 | 7.45e-08 | 4.811 |
| 10k | C+H1b | 128/128 | +22b | 63.1082 | +0.0780 | -0.0192 | +0.0587 | 26/1/5 | 2.98e-08 | 3.734 |
| 20k | A+V0 | 128/128 | +0b | 59.6488 | +0.0000 | +0.0000 | +0.0000 | 0/0/32 | 1.00e+00 | 0.832 |
| 20k | A+H1a | 128/128 | +18b | 59.6676 | +0.0188 | -0.0103 | +0.0085 | 20/6/6 | 1.97e-03 | 3.336 |
| 20k | A+H1b | 128/128 | +18b | 59.6622 | +0.0134 | -0.0103 | +0.0031 | 19/6/7 | 9.12e-04 | 2.374 |
| 20k | B+V0 | 124/128 | +0b | 59.9622 | +0.0274 | +0.0000 | +0.0274 | 17/11/3 | 3.17e-02 | 1.273 |
| 20k | B+H1a | 124/128 | +18b | 59.9799 | +0.0451 | -0.0103 | +0.0348 | 20/10/1 | 1.13e-03 | 4.677 |
| 20k | B+H1b | 124/128 | +18b | 59.9768 | +0.0420 | -0.0103 | +0.0317 | 20/10/1 | 1.46e-03 | 3.889 |
| 20k | C+V0 | 128/128 | +4b | 59.7166 | +0.0678 | -0.0001 | +0.0677 | 27/2/3 | 3.73e-08 | 1.290 |
| 20k | C+H1a | 128/128 | +22b | 59.7250 | +0.0763 | -0.0132 | +0.0630 | 30/1/1 | 9.31e-09 | 4.900 |
| 20k | C+H1b | 128/128 | +22b | 59.7235 | +0.0747 | -0.0132 | +0.0615 | 30/1/1 | 9.31e-09 | 3.724 |
| COMBINED | A+V0 | 256/256 | +0b | 61.3395 | +0.0000 | +0.0000 | +0.0000 | 0/0/32 | 1.00e+00 | 0.842 |
| COMBINED | A+H1a | 256/256 | +18b | 61.3580 | +0.0185 | -0.0144 | +0.0041 | 27/3/2 | 8.33e-07 | 3.332 |
| COMBINED | A+H1b | 256/256 | +18b | 61.3540 | +0.0145 | -0.0144 | +0.0002 | 27/2/3 | 5.10e-07 | 2.388 |
| COMBINED | B+V0 | 252/256 | +0b | 61.5408 | +0.0337 | +0.0000 | +0.0337 | 22/7/3 | 1.82e-03 | 1.289 |
| COMBINED | B+H1a | 252/256 | +18b | 61.5594 | +0.0523 | -0.0144 | +0.0379 | 25/6/1 | 2.57e-06 | 4.677 |
| COMBINED | B+H1b | 252/256 | +18b | 61.5581 | +0.0510 | -0.0144 | +0.0366 | 26/5/1 | 1.62e-06 | 3.861 |
| COMBINED | C+V0 | 256/256 | +4b | 61.4094 | +0.0699 | -0.0021 | +0.0679 | 30/0/2 | 1.86e-09 | 1.277 |
| COMBINED | C+H1a | 256/256 | +22b | 61.4187 | +0.0792 | -0.0162 | +0.0630 | 30/1/1 | 2.79e-09 | 4.855 |
| COMBINED | C+H1b | 256/256 | +22b | 61.4159 | +0.0764 | -0.0162 | +0.0601 | 30/1/1 | 2.79e-09 | 3.729 |

## 2. Uji Tambahan Nilai Gabungan (Synergy — ALL_32, Seed 1–4)

| Muatan | Pembanding | Mean Δ (dB) | Citra +/−/0 (n=32) | p_Wilcoxon (Citra) | Keterangan |
|:---:|:---|---:|:---:|---:|:---|
| 10k | B+H1b vs B+V0 | +0.0198 | 23/5/4 | 1.29e-05 | Added value of H1b on top of Rule B |
| 20k | B+H1b vs B+V0 | +0.0146 | 19/9/3 | 9.66e-04 | Added value of H1b on top of Rule B |
| COMBINED | B+H1b vs B+V0 | +0.0173 | 25/6/1 | 1.62e-06 | Added value of H1b on top of Rule B |
| 10k | B+H1a vs B+V0 | +0.0194 | 21/7/4 | 9.32e-05 | Added value of H1a on top of Rule B |
| 20k | B+H1a vs B+V0 | +0.0177 | 19/9/3 | 1.06e-03 | Added value of H1a on top of Rule B |
| COMBINED | B+H1a vs B+V0 | +0.0186 | 24/7/1 | 3.46e-06 | Added value of H1a on top of Rule B |
| 10k | C+H1b vs C+V0 | +0.0059 | 15/10/7 | 6.67e-02 | Added value of H1b on top of Rule C |
| 20k | C+H1b vs C+V0 | +0.0069 | 17/9/6 | 1.11e-01 | Added value of H1b on top of Rule C |
| COMBINED | C+H1b vs C+V0 | +0.0064 | 21/9/2 | 8.14e-03 | Added value of H1b on top of Rule C |
| 10k | C+H1a vs C+V0 | +0.0101 | 15/10/7 | 2.55e-02 | Added value of H1a on top of Rule C |
| 20k | C+H1a vs C+V0 | +0.0084 | 18/8/6 | 5.25e-02 | Added value of H1a on top of Rule C |
| COMBINED | C+H1a vs C+V0 | +0.0093 | 23/7/2 | 2.19e-03 | Added value of H1a on top of Rule C |
| 10k | C+H1b vs A+H1b | +0.0623 | 24/3/5 | 1.04e-06 | Added value of Rule C on top of H1b |
| 20k | C+H1b vs A+H1b | +0.0614 | 27/2/3 | 9.31e-08 | Added value of Rule C on top of H1b |
| COMBINED | C+H1b vs A+H1b | +0.0618 | 29/1/2 | 5.59e-09 | Added value of Rule C on top of H1b |
| 10k | C+H1a vs A+H1a | +0.0641 | 24/3/5 | 2.21e-05 | Added value of Rule C on top of H1a |
| 20k | C+H1a vs A+H1a | +0.0574 | 28/1/3 | 1.86e-08 | Added value of Rule C on top of H1a |
| COMBINED | C+H1a vs A+H1a | +0.0608 | 29/1/2 | 3.73e-09 | Added value of Rule C on top of H1a |
| 10k | B+H1b vs A+H1b | +0.0440 | 23/4/5 | 1.25e-04 | Added value of Rule B on top of H1b |
| 20k | B+H1b vs A+H1b | +0.0282 | 19/11/1 | 7.61e-03 | Added value of Rule B on top of H1b |
| COMBINED | B+H1b vs A+H1b | +0.0362 | 24/7/1 | 6.27e-05 | Added value of Rule B on top of H1b |
| 10k | C+H1b vs B+H1b | +0.0183 | 14/13/5 | 4.41e-01 | Rule C+H1b vs Rule B+H1b |
| 20k | C+H1b vs B+H1b | +0.0298 | 19/6/6 | 2.78e-03 | Rule C+H1b vs Rule B+H1b |
| COMBINED | C+H1b vs B+H1b | +0.0240 | 18/12/2 | 2.08e-02 | Rule C+H1b vs Rule B+H1b |
| 10k | C+V0 vs B+V0 | +0.0322 | 18/7/7 | 2.51e-03 | Rule C vs Rule B (at V0) |
| 20k | C+V0 vs B+V0 | +0.0373 | 19/4/8 | 1.53e-04 | Rule C vs Rule B (at V0) |
| COMBINED | C+V0 vs B+V0 | +0.0347 | 25/4/3 | 3.98e-06 | Rule C vs Rule B (at V0) |
