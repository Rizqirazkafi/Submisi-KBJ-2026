# Research Results — 3T-ACE (1–200 kb)

This folder contains all experimental outputs supporting the paper *Capacity Extension of Adaptive Image Steganography Based on Multi-Parameter Texture Analysis and PairStruct with a Three-Tier Allocation Scheme*:

| File | Description |
| :--- | :--- |
| `hasil.txt` | Complete console output from `src/uji.py`: per-tier embedding capacity (`Tier 1A`, `Tier 1B`, `Tier 2`, `Total`, `Skip`), PSNR of Baseline vs 3T-ACE across `1–200 kb`, Recovery Rate (`RR`), and lost-bit verification tables. |
| `hasil_ssim.csv` | Side-by-side PSNR (dB) and SSIM comparison from `src/ssim.py` at payloads `1, 50, 100, 140, 150, 170, 190, 200 kb` (`min SSIM = 0.99028`, `mean SSIM = 0.99719`). |
| `hasil_kapasitas.csv` | Embedding capacity breakdown and threshold ablation (`nH <= 2` vs `nH <= 1`) across all 8 images (`22.3%–100.2%` gain, average `45.8%`). |
| `hasil_proposed_3tier.csv` | Detailed per-payload PSNR, SSIM, RR, and tier bit counts (`bit_1A`, `bit_1B`, `bit_2`) across `1–200 kb` using fixed seed `2025 + payload (kb)`. |
| `hasil_uji_ablasi_steganalisis.csv` | Steganalysis evaluation (`RS estimate` on `LSB-0` & bit-plane 1, and `Chi-square` p-values) comparing Cover, Baseline, `3T-ACE` (`NoMAD_hi2`), `nH <= 1` ablation (`NoMAD_hi1`), sequential LSB, and random LSB up to `200 kb`. |
| `fig2_psnr_rr.png` | Paper Figure 2 showing Baboon PSNR truncation vs 3T-ACE (`100–200 kb`) and Recovery Rate comparison on the four capacity-limited images. |
| `grafik_proposed_3tier.png` | Multi-image PSNR comparison curves for Baseline vs Proposed 3-Tier allocation. |

## Key Findings Summary
- **Full 200 kb Capacity on All 8 Images:** Baseline runs out of space on `Baboon` (`139,663` bits), `Hand` (`169,820` bits), `Abdominal` (`181,252` bits), and `Head` (`184,414` bits), dropping Baboon RR to `69.83%` (`60,337` bits lost). 3T-ACE expands total capacity by `22.3%–100.2%` (`45.8%` average) so all 8 images hold `200 kb` with **100.00% Recovery Rate**.
- **Identical Quality Within Baseline Capacity:** Maximum PSNR difference is `0.000000 dB` whenever the payload fits in Tier 1A (`1–100 kb` for all images).
- **Fidelity at 200 kb:** Minimum PSNR is `52.041 dB` (`Baboon`) and minimum SSIM is `0.99028` (`Abdominal`), averaging `0.99719`.
