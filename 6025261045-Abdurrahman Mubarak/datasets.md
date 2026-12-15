# Datasets and Image Provenance

This repository evaluates **32 8-bit grayscale test images** across three disjoint subsets, partitioned prior to running the main 3x3 factorial experiments:

1. **Standard-5 (`src/data/standard5/`)** — 5 standard `512 x 512` 8-bit grayscale BMP images (`262,144` pixels each).
2. **Confirm-3 (`src/data/confirm/`)** — 3 confirmatory `512 x 512` 8-bit grayscale images from the USC-SIPI Image Database, converted from TIFF to lossless 8-bit BMP.
3. **Kodak-24 (`src/data/kodak/`)** — 24 images from the Kodak Lossless True Color Image Suite (`768 x 512` landscape or `512 x 768` portrait, `393,216` pixels each), converted on-load to 8-bit grayscale.

Together, **Confirm-3 + Kodak-24** form the **External-27** held-out subset used to evaluate `Rule B` out-of-sample relative to Standard-5.

---

## 1. Standard-5 (`src/data/standard5/`)

- **Source:** Standard grayscale test images obtained from the public reference repository of N. Mao et al., *"PPVO based on multi-attribute fusion context selection for reversible data hiding,"* *Expert Systems with Applications*, vol. 334, p. 134584, 2027 ([GitHub: mnx-ss](https://github.com/mnx-ss/PPVO-Based-on-Multi-Attribute-Fusion-Context-Selection-for-Reversible-Data-Hiding); upstream USC-SIPI / standard grayscale conversions, e.g., `Airplane`, `Baboon`, `Peppers`, `Boat`, `Barbara`, are not separately documented in the reference repository).
- **Format:** `512 x 512` 8-bit grayscale (`mode=L`, `263,222` bytes per BMP).
- **Omitted images from baseline literature:** *Elaine* is no longer distributed by USC-SIPI (withdrawn from the online Miscellaneous volume), and *Lake* was not included in the workspace reference copy.

| File | Dimensions | Format | Size (Bytes) | SHA-256 |
| :--- | :---: | :---: | :---: | :--- |
| `Airplane.bmp` | `512 x 512` | 8-bit Grayscale BMP | `263,222` | `051144b79ae6d7503a45e88555cef11d60ec5d00c6e20459c8095e98a66b3aca` |
| `Baboon.bmp` | `512 x 512` | 8-bit Grayscale BMP | `263,222` | `dbd5bc5c5b05cbd7791445f4d76fc8a9701ca25dd4648c546fbd3b7f73468bd1` |
| `Barbara.bmp` | `512 x 512` | 8-bit Grayscale BMP | `263,222` | `87c86a47707dce073a5379e04d41d2fb8cf52556fde0b51bd332b1951ef7215a` |
| `Boat.bmp` | `512 x 512` | 8-bit Grayscale BMP | `263,222` | `4d600302c6a7b30a63b0b585da59698f05dcc2b6e0dc41ae0cfcc9b5d4cb3f67` |
| `Peppers.bmp` | `512 x 512` | 8-bit Grayscale BMP | `263,222` | `5bbf26243660100464e2bc8f6f487367eb238ce0c309cc2fa9e587c693276c9c` |

---

## 2. Confirm-3 (`src/data/confirm/`)

- **Repository URL:** USC-SIPI Image Database, Miscellaneous Volume — https://sipi.usc.edu/database/database.php?volume=misc
- **Direct TIFF URLs:**
  - `5.2.08` (*Couple*): `https://sipi.usc.edu/database/misc/5.2.08.tiff`
  - `5.2.09` (*Aerial*): `https://sipi.usc.edu/database/misc/5.2.09.tiff`
  - `5.2.10` (*Stream and bridge*): `https://sipi.usc.edu/database/misc/5.2.10.tiff`
- **Conversion Method:** Lossless 8-bit grayscale TIFF to 8-bit BMP via Pillow (`L` mode, `512 x 512`, `263,222` bytes; exact pixel equality verified against source TIFFs). Detailed provenance notes and conversion verification logs are archived in `src/data/confirm/SOURCES.md`.

| USC-SIPI ID | Title | BMP File | SHA-256 (Original TIFF) | SHA-256 (Lossless BMP) |
| :--- | :--- | :--- | :--- | :--- |
| `5.2.08` | Couple | `5.2.08.bmp` | `000a3e36a04b954cefd86d8ab2ac61676034e6cc9e3c0bbab8aaa95bcff03b93` | `746f58043ec6a5cc628d76fb51dfe7c1a78470e5b96970146aeba215ec9dc11e` |
| `5.2.09` | Aerial | `5.2.09.bmp` | `b12edcb11e8a816ce431b0bbbb02f91bc8614f5f67d3fa1ffd1067d8dd2ff5f8` | `d2943ab3a9d56e502bb3d2ddaf971dfb58b5e845e11c1b227d03a596264bdbfa` |
| `5.2.10` | Stream and bridge | `5.2.10.bmp` | `044ed17593bc94a5c0fff638f2c4d068f563d415980e1f61b423c778bb61c181` | `104c34e63979b17751f2963a044b68e9ede576e39e8bb8b5dbbce5548f4fe91d` |

---

## 3. Kodak-24 (`src/data/kodak/`)

- **Repository URL:** Kodak Lossless True Color Image Suite — https://r0k.us/graphics/kodak/
- **File URLs:** `https://r0k.us/graphics/kodak/kodak/kodim01.png` through `kodim24.png`
- **Format & Dimensions:** 24-bit RGB lossless PNG (`18` images at `768 x 512`, `6` images at `512 x 768`, `393,216` pixels each).
- **Grayscale Conversion (Experimental Choice):** Because Mao et al. [1] refer to `"24 standard test images"` without specifying color-to-grayscale conversion rules, this study converts each RGB image to 8-bit grayscale on-load in `maf_ppvo.io_utils.imread_double()` using `rgb2gray_matlab()`, implementing ITU-R BT.601 luminance weights with MATLAB-compatible half-away-from-zero rounding (`float64` in `[0.0, 255.0]`). Source metadata can be regenerated with `src/scripts/generate_kodak_sources.py` (see also `src/data/kodak/SOURCES.md`).

| File | Dimensions | Size (Bytes) | SHA-256 |
| :--- | :---: | :---: | :--- |
| `kodim01.png` | `768 x 512` | `736,501` | `a56e27cbf5f843c048b6af1d6e090760e9c92fadba88b7dee0205918a37523bd` |
| `kodim02.png` | `768 x 512` | `617,995` | `4f4b74a79237e311d72cad958237b5f7088d8bce1c82305ebefe1a70e3022dfd` |
| `kodim03.png` | `768 x 512` | `502,888` | `e25ca1ff2f0c0cb5fdfd5f9b0a0bb21ac4c3de3c84a67f35b09a85d3306249db` |
| `kodim04.png` | `512 x 768` | `637,432` | `e3b946107c5d3441c022f678d0c3caf1e224d81b1604ba840a4f88e562de61aa` |
| `kodim05.png` | `768 x 512` | `785,610` | `10349e963c5c813d327852f82c1795fa4148d69fedffc4c589bee458e3ac3d53` |
| `kodim06.png` | `768 x 512` | `618,959` | `363510303b715d4cbc384e1ce227e466b613a09e1b71ae985882bf8e7fbd9b18` |
| `kodim07.png` | `768 x 512` | `566,322` | `b77d3f006f42414bb242222e0482e750c0fb9e5ee8d4bed2f6f11c5605fe54a4` |
| `kodim08.png` | `768 x 512` | `788,470` | `ba23983c76b4832ee0e8af0592664756841a16779acd69f792e268fb6d13d6e7` |
| `kodim09.png` | `512 x 768` | `582,899` | `6a4361c2fc194feb4edaa9f9a4a0620fb9943e460ac7fdf037fb0f6dd6607a7d` |
| `kodim10.png` | `512 x 768` | `593,463` | `9dfb70f5867c29ff9ed6313683f19b3d867849e40fbc0c4c54a4a89df341cf23` |
| `kodim11.png` | `768 x 512` | `621,023` | `7936814b58b5387fce2e4e2488b4ec830dadd95fa9520f358ddb30990b50f2b6` |
| `kodim12.png` | `768 x 512` | `531,024` | `d78c37c2f04f23761ed2367dd77e2db584ddd4c3950833fecf89f199a8126980` |
| `kodim13.png` | `768 x 512` | `822,712` | `bc34a3ce58dea09dce1704c997171602de90cb34d0c8503a988b77f473d39b08` |
| `kodim14.png` | `768 x 512` | `692,201` | `55a94550ff18f3246c4074fd32b77b0c74447c26b6ad274d564d999c0450ba6e` |
| `kodim15.png` | `768 x 512` | `612,582` | `7538cbb80cb9103606c48b806eae57d56c885c7f90b9b3be70a41160f9cbb683` |
| `kodim16.png` | `768 x 512` | `534,247` | `a89c7268ccd4718ba424a99fc4643c572cf692ca6eae887185ceb4e9f11d2e54` |
| `kodim17.png` | `512 x 768` | `602,078` | `37afcc89fbdcb76d9518e04b2fc011027e2f4cd14b3b2f83cefd721641a47c5b` |
| `kodim18.png` | `512 x 768` | `780,947` | `1a9258c365988961d87a0598725b609139c303ad48a5aad6c503c3b1a87849aa` |
| `kodim19.png` | `512 x 768` | `671,476` | `b7450b264b1b0a411390d8931b112c27905a992520fc90569dc4b920aa32bbdc` |
| `kodim20.png` | `768 x 512` | `492,462` | `3b46c71e3b92a563820ba32936be8330c586c41f938efd94be938386aae4328a` |
| `kodim21.png` | `768 x 512` | `637,051` | `ac958597c82073f6bb65129c68f72b651db5b9efd82e11547d07350214bc268b` |
| `kodim22.png` | `768 x 512` | `701,970` | `1cee58eb1f2d9c7ebb254d208a03c783ce6cf2c4d8c2cf45e235dd23b4ce1b29` |
| `kodim23.png` | `768 x 512` | `557,596` | `e3111a2fd4da24af15d6459ef9eacfe54106b38e27b4a21821b75c3f5d2d5baf` |
| `kodim24.png` | `768 x 512` | `706,397` | `1071c68372cc5a01435c2c225a5cf7d4bb803846ec08bb6b3d6721b156d7cb96` |
