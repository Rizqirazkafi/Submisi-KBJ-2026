# Capacity Extension of Adaptive Image Steganography Based on Multi-Parameter Texture Analysis and PairStruct with a Three-Tier Allocation Scheme

## Author Information

- **Full Name:** Achmad Mustofa
- **NRP:** 6025261023
- **Affiliation:** Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS), Surabaya, Indonesia
- **Email:** `6025261023@student.its.ac.id`

---

## Abstract

Adaptive image steganography based on multi-parameter texture analysis produces high-quality stego images, but its allocation rule skips many pixels and therefore limits capacity. When the payload exceeds this capacity, the remaining message bits are not embedded and the receiver obtains an incomplete message. This paper proposes the Three-Tier Adaptive Capacity Extension (3T-ACE), a three-tier allocation scheme for the multi-parameter texture analysis and PairStruct method. Tier 1A keeps the baseline rules, Tier 1B uses the pixels rejected by the baseline, except those whose three features are all High, and Tier 2 adds one bit in the second least significant bit of moderately textured pixels. The two reserve tiers are opened only after the preceding tier is full, and no new texture descriptor is introduced. Experiments on eight `512 × 512` grayscale images with payloads of `1–200 kb` show a capacity gain of `22.3%–100.2%` (`45.8%` on average), so all eight images can hold `200 kb`, compared with four images for the baseline. The recovery rate of 3T-ACE is `100%` in all cases, whereas the baseline falls to `69.83%`. PSNR and SSIM are identical to the baseline while the payload fits; at `200 kb`, PSNR stays at or above `52.04 dB` and SSIM at or above `0.990`. RS and chi-square tests show that 3T-ACE, like other LSB methods, remains detectable at large payloads.

## Keywords

`image steganography`, `adaptive LSB`, `texture analysis`, `embedding capacity`, `tiered bit allocation`

## License Scope

This submission uses a dual license (see [`LICENSE`](./LICENSE)):
- **Source Code (`src/`):** MIT License.
- **Paper Draft, Figures, and Experimental Results (`paper/`, `results/`):** Creative Commons Attribution 4.0 International (CC BY 4.0).

## Directory Structure

```text
6025261023_AchmadMustofa/
├── README.md
├── LICENSE
├── datasets.md
├── paper/
│   ├── article.pdf
│   ├── article.docx
│   ├── references.bib
│   ├── image_flow3tace.png
│   └── image_hasil3tace.png
├── src/
│   ├── uji.py
│   ├── ssim.py
│   ├── pixel.py
│   ├── requirements.txt
│   └── README.md
└── results/
    ├── README.md
    ├── hasil.txt
    ├── hasil_ssim.csv
    ├── hasil_kapasitas.csv
    ├── hasil_proposed_3tier.csv
    ├── hasil_uji_ablasi_steganalisis.csv
    ├── fig2_psnr_rr.png
    └── grafik_proposed_3tier.png
```

## Runtime Environment & Replication Details

- **Programming Language:** Python `3.13.0`
- **Core Libraries (`src/requirements.txt`):**
  - `numpy==2.5.0`
  - `opencv-python==5.0.0`
  - `pydicom==3.0.2`
  - `scikit-image==0.26.0`
  - `scipy==1.18.0`
  - `matplotlib==3.11.1`
- **Execution Steps:** See [`src/README.md`](./src/README.md) and [`datasets.md`](./datasets.md).

---

## Declaration of AI Use

In the preparation of this research and manuscript, the author used **Claude** (Anthropic, version Claude Haiku 5.5, model `claude-haiku-5-5`) as follows:

1. **Programming:** Claude was used to modify and refine the experiment and verification scripts. Every code change was re-tested and validated by the author, including manual calculation of sample pixels and comparison of outputs with the original result files.
2. **Translation:** Claude was used to translate the manuscript from Indonesian into English. The translation was reviewed and edited by the author.
3. **Manuscript flow check:** Claude was used to check the coherence between sections. Suggested revisions were applied only after the author reviewed and approved them.

The research ideas, data, experimental results, and conclusions remain the sole responsibility of the author.
