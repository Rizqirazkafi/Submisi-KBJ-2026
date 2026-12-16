#!/usr/bin/env python3
"""Generate data/kodak/SOURCES.md documenting all 24 Kodak PNG images."""

from __future__ import annotations

import hashlib
from pathlib import Path
import sys
import numpy as np
from PIL import Image


def main() -> None:
    root_dir = Path(__file__).resolve().parent.parent
    kodak_dir = root_dir / "data" / "kodak"
    files = sorted(kodak_dir.glob("kodim*.png"))
    if len(files) != 24:
        raise RuntimeError(f"Expected 24 Kodak PNG files in {kodak_dir}, found {len(files)}")

    rows = []
    n_landscape = 0
    n_portrait = 0
    for p in files:
        raw_bytes = p.read_bytes()
        sha256_hex = hashlib.sha256(raw_bytes).hexdigest()
        size_bytes = len(raw_bytes)
        with Image.open(p) as im:
            mode = im.mode
            arr = np.array(im)
        if arr.ndim != 3 or arr.shape[2] != 3 or arr.dtype != np.uint8:
            raise RuntimeError(
                f"Unexpected image array for {p.name}: shape={arr.shape}, dtype={arr.dtype}, mode={mode}"
            )
        h, w, c = arr.shape
        if (w, h) == (768, 512):
            n_landscape += 1
        elif (w, h) == (512, 768):
            n_portrait += 1
        else:
            raise RuntimeError(f"Unexpected dimensions for {p.name}: {(h, w)}")
        rows.append((p.name, size_bytes, mode, f"{w} x {h}", c, str(arr.dtype), sha256_hex))

    pixels = 768 * 512
    bpp_10k = 10000.0 / pixels
    bpp_20k = 20000.0 / pixels

    lines = [
        "# Sumber Berkas Dataset Uji Kodak (24 Citra)",
        "",
        "Dokumen ini mencatat metadata, spesifikasi dimensi/kanal, pra-pemrosesan konversi grayscale, serta integritas SHA-256 untuk 24 citra dataset standar **Kodak Lossless True Color Image Suite** (`kodim01.png`–`kodim24.png`).",
        "",
        "- **Tanggal Pencatatan:** 2026-11-24",
        f"- **Jumlah Berkas:** {len(rows)} citra ({n_landscape} *landscape* $768 \\times 512$, {n_portrait} *portrait* $512 \\times 768$)",
        "- **Format Berkas Asli:** PNG (*lossless*), 24-bit RGB (`mode=RGB`, 3 kanal, `dtype=uint8` 8-bit/kanal)",
        f"- **Total Piksel per Citra:** ${pixels:,}$ piksel ($1{{,}}5\\times$ jumlah piksel citra USC-SIPI $512 \\times 512 = 262.144$)",
        f"- **Laju Penyisipan Efektif (*target bpp*):** `{bpp_10k:.4f}` bpp pada muatan target $10.000$ bit ($9.996$ bit riil) dan `{bpp_20k:.4f}` bpp pada muatan target $20.000$ bit ($19.996$ bit riil), dibandingkan `0.0381` bpp dan `0.0763` bpp pada citra $512 \\times 512$.",
        "- **Pra-pemrosesan Saat Pemuatan:** `maf_ppvo.io_utils.imread_double()` otomatis mengonversi citra 3-kanal RGB menjadi matriks 2D grayscale 8-bit (`float64` dalam rentang `[0.0, 255.0]`) menggunakan `rgb2gray_matlab()`, yang menerapkan bobot presisi dan pembulatan *half-away-from-zero* identik dengan fungsi `rgb2gray(uint8(I))` di MATLAB.",
        "",
        "## Tabel Berkas dan Verifikasi Integritas",
        "",
        "| Berkas | Ukuran (Byte) | Mode | Dimensi ($W \\times H$) | Kanal | Dtype | SHA-256 |",
        "|:---|---:|:---:|:---:|:---:|:---:|:---|",
    ]
    for name, sz, mode, dim_wh, ch, dt, sha in rows:
        lines.append(f"| `{name}` | {sz:,} | `{mode}` | ${dim_wh}$ | {ch} | `{dt}` | `{sha}` |")

    out_path = kodak_dir / "SOURCES.md"
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Wrote {out_path} ({len(rows)} files verified).")


if __name__ == "__main__":
    sys.exit(main())
