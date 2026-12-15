# Sumber Berkas Dataset Uji Kodak (24 Citra)

Dokumen ini mencatat metadata, spesifikasi dimensi/kanal, pra-pemrosesan konversi grayscale, serta integritas SHA-256 untuk 24 citra dataset standar **Kodak Lossless True Color Image Suite** (`kodim01.png`–`kodim24.png`).

- **Tanggal Pencatatan:** 2026-11-24
- **Jumlah Berkas:** 24 citra (18 *landscape* $768 \times 512$, 6 *portrait* $512 \times 768$)
- **Format Berkas Asli:** PNG (*lossless*), 24-bit RGB (`mode=RGB`, 3 kanal, `dtype=uint8` 8-bit/kanal)
- **Total Piksel per Citra:** $393,216$ piksel ($1{,}5\times$ jumlah piksel citra USC-SIPI $512 \times 512 = 262.144$)
- **Laju Penyisipan Efektif (*target bpp*):** `0.0254` bpp pada muatan target $10.000$ bit ($9.996$ bit riil) dan `0.0509` bpp pada muatan target $20.000$ bit ($19.996$ bit riil), dibandingkan `0.0381` bpp dan `0.0763` bpp pada citra $512 \times 512$.
- **Pra-pemrosesan Saat Pemuatan:** `maf_ppvo.io_utils.imread_double()` otomatis mengonversi citra 3-kanal RGB menjadi matriks 2D grayscale 8-bit (`float64` dalam rentang `[0.0, 255.0]`) menggunakan `rgb2gray_matlab()`, yang menerapkan bobot presisi dan pembulatan *half-away-from-zero* identik dengan fungsi `rgb2gray(uint8(I))` di MATLAB.

## Tabel Berkas dan Verifikasi Integritas

| Berkas | Ukuran (Byte) | Mode | Dimensi ($W \times H$) | Kanal | Dtype | SHA-256 |
|:---|---:|:---:|:---:|:---:|:---:|:---|
| `kodim01.png` | 736,501 | `RGB` | $768 x 512$ | 3 | `uint8` | `a56e27cbf5f843c048b6af1d6e090760e9c92fadba88b7dee0205918a37523bd` |
| `kodim02.png` | 617,995 | `RGB` | $768 x 512$ | 3 | `uint8` | `4f4b74a79237e311d72cad958237b5f7088d8bce1c82305ebefe1a70e3022dfd` |
| `kodim03.png` | 502,888 | `RGB` | $768 x 512$ | 3 | `uint8` | `e25ca1ff2f0c0cb5fdfd5f9b0a0bb21ac4c3de3c84a67f35b09a85d3306249db` |
| `kodim04.png` | 637,432 | `RGB` | $512 x 768$ | 3 | `uint8` | `e3b946107c5d3441c022f678d0c3caf1e224d81b1604ba840a4f88e562de61aa` |
| `kodim05.png` | 785,610 | `RGB` | $768 x 512$ | 3 | `uint8` | `10349e963c5c813d327852f82c1795fa4148d69fedffc4c589bee458e3ac3d53` |
| `kodim06.png` | 618,959 | `RGB` | $768 x 512$ | 3 | `uint8` | `363510303b715d4cbc384e1ce227e466b613a09e1b71ae985882bf8e7fbd9b18` |
| `kodim07.png` | 566,322 | `RGB` | $768 x 512$ | 3 | `uint8` | `b77d3f006f42414bb242222e0482e750c0fb9e5ee8d4bed2f6f11c5605fe54a4` |
| `kodim08.png` | 788,470 | `RGB` | $768 x 512$ | 3 | `uint8` | `ba23983c76b4832ee0e8af0592664756841a16779acd69f792e268fb6d13d6e7` |
| `kodim09.png` | 582,899 | `RGB` | $512 x 768$ | 3 | `uint8` | `6a4361c2fc194feb4edaa9f9a4a0620fb9943e460ac7fdf037fb0f6dd6607a7d` |
| `kodim10.png` | 593,463 | `RGB` | $512 x 768$ | 3 | `uint8` | `9dfb70f5867c29ff9ed6313683f19b3d867849e40fbc0c4c54a4a89df341cf23` |
| `kodim11.png` | 621,023 | `RGB` | $768 x 512$ | 3 | `uint8` | `7936814b58b5387fce2e4e2488b4ec830dadd95fa9520f358ddb30990b50f2b6` |
| `kodim12.png` | 531,024 | `RGB` | $768 x 512$ | 3 | `uint8` | `d78c37c2f04f23761ed2367dd77e2db584ddd4c3950833fecf89f199a8126980` |
| `kodim13.png` | 822,712 | `RGB` | $768 x 512$ | 3 | `uint8` | `bc34a3ce58dea09dce1704c997171602de90cb34d0c8503a988b77f473d39b08` |
| `kodim14.png` | 692,201 | `RGB` | $768 x 512$ | 3 | `uint8` | `55a94550ff18f3246c4074fd32b77b0c74447c26b6ad274d564d999c0450ba6e` |
| `kodim15.png` | 612,582 | `RGB` | $768 x 512$ | 3 | `uint8` | `7538cbb80cb9103606c48b806eae57d56c885c7f90b9b3be70a41160f9cbb683` |
| `kodim16.png` | 534,247 | `RGB` | $768 x 512$ | 3 | `uint8` | `a89c7268ccd4718ba424a99fc4643c572cf692ca6eae887185ceb4e9f11d2e54` |
| `kodim17.png` | 602,078 | `RGB` | $512 x 768$ | 3 | `uint8` | `37afcc89fbdcb76d9518e04b2fc011027e2f4cd14b3b2f83cefd721641a47c5b` |
| `kodim18.png` | 780,947 | `RGB` | $512 x 768$ | 3 | `uint8` | `1a9258c365988961d87a0598725b609139c303ad48a5aad6c503c3b1a87849aa` |
| `kodim19.png` | 671,476 | `RGB` | $512 x 768$ | 3 | `uint8` | `b7450b264b1b0a411390d8931b112c27905a992520fc90569dc4b920aa32bbdc` |
| `kodim20.png` | 492,462 | `RGB` | $768 x 512$ | 3 | `uint8` | `3b46c71e3b92a563820ba32936be8330c586c41f938efd94be938386aae4328a` |
| `kodim21.png` | 637,051 | `RGB` | $768 x 512$ | 3 | `uint8` | `ac958597c82073f6bb65129c68f72b651db5b9efd82e11547d07350214bc268b` |
| `kodim22.png` | 701,970 | `RGB` | $768 x 512$ | 3 | `uint8` | `1cee58eb1f2d9c7ebb254d208a03c783ce6cf2c4d8c2cf45e235dd23b4ce1b29` |
| `kodim23.png` | 557,596 | `RGB` | $768 x 512$ | 3 | `uint8` | `e3111a2fd4da24af15d6459ef9eacfe54106b38e27b4a21821b75c3f5d2d5baf` |
| `kodim24.png` | 706,397 | `RGB` | $768 x 512$ | 3 | `uint8` | `1071c68372cc5a01435c2c225a5cf7d4bb803846ec08bb6b3d6721b156d7cb96` |
