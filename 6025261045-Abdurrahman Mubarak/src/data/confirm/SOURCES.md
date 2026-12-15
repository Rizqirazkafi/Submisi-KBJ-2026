# Sumber Berkas Citra Uji Konfirmasi (USC-SIPI)

Dokumen ini mencatat metadata, spesifikasi, dan integritas hash dari tiga citra uji independen baru yang diunduh dari basis data USC-SIPI (*Miscellaneous volume*) untuk evaluasi konfirmasi bobot fusi MAF ($\lambda$).

Tanggal Pencatatan: 2026-11-17
Format Asli: TIFF (8-bit grayscale, 1 kanal, $512 \times 512$)
Format Konversi: BMP (Lossless via Pillow `Image.open().save()`, perbedaan piksel = 0,0)

## Tabel Berkas dan Verifikasi Integritas

| Nama Citra | ID USC-SIPI | Dimensi | Kedalaman Bit | Kanal | SHA-256 Asli (TIFF) | SHA-256 Konversi (BMP) |
|:---|:---|:---:|:---:|:---:|:---|:---|
| Couple | 5.2.08 | $512 \times 512$ | 8-bit | 1 (Grayscale) | `000a3e36a04b954cefd86d8ab2ac61676034e6cc9e3c0bbab8aaa95bcff03b93` | `746f58043ec6a5cc628d76fb51dfe7c1a78470e5b96970146aeba215ec9dc11e` |
| Aerial | 5.2.09 | $512 \times 512$ | 8-bit | 1 (Grayscale) | `b12edcb11e8a816ce431b0bbbb02f91bc8614f5f67d3fa1ffd1067d8dd2ff5f8` | `d2943ab3a9d56e502bb3d2ddaf971dfb58b5e845e11c1b227d03a596264bdbfa` |
| Stream and bridge | 5.2.10 | $512 \times 512$ | 8-bit | 1 (Grayscale) | `044ed17593bc94a5c0fff638f2c4d068f563d415980e1f61b423c778bb61c181` | `104c34e63979b17751f2963a044b68e9ede576e39e8bb8b5dbbce5548f4fe91d` |

## Catatan Pengecualian Citra Lainnya
- **Elaine (elaine.512 / 5.1.12)**: Dikeluarkan dari pengujian karena berkas tersebut tidak lagi didistribusikan oleh USC-SIPI (telah ditarik dari basis data resmi).
- **Lake (4.2.03)**: Tidak dipakai dalam protokol evaluasi konfirmasi ini.
- **Citra Lama (Airplane, Baboon, Barbara, Boat, Peppers)**: Tidak disertakan dalam evaluasi out-of-sample konfirmasi ini agar pengujian murni mengevaluasi generalisasi pada data citra yang belum pernah dilihat sebelumnya.
