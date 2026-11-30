# Panduan Anotasi Ground Truth (2 menit per gambar)

File ini menjelaskan cara mengisi `ground_truth/ground_truth.csv` untuk evaluator.

## Format

```csv
frame,organik,non_organik,catatan
sample_1.jpg,1,0,sisa makanan
...
```

- `frame` — nama file gambar (sama persis dengan `edge/test_images/`)
- `organik` — jumlah objek sampah organik terlihat (0 = tidak ada)
- `non_organik` — jumlah objek sampah non-organik terlihat (0 = tidak ada)
- `catatan` — bebas (tidak dipakai evaluator)

## Aturan hitung

1. Satu objek = satu sampah yang terpisah secara visual (walau sekotak/styrofoam).
2. Kalau ragu organik vs non-organik, ikuti aturan server:
   - nama kelas mengandung "organik" (tapi bukan "non") -> organik
   - selain itu -> non-organik
3. WAJIB anotasi SEMUA gambar di `test_images/` agar recall valid.
   Hasil YOLO saat ini memakai 1 kelas "sampah" (lihat `server.py`), sehingga
   semua objek sebaiknya dihitung sebagai **non_organik = 1** kecuali jelas sisa makanan.

## Alur pemakaian

```powershell
# 1. isi ground_truth/ground_truth.csv untuk 15 gambar
# 2. pastikan deteksi ada (server otomatis membuat cloud/logs/detections_log.csv)
python tools/evaluator.py --detections cloud/logs/detections_log.csv --ground-truth ground_truth/ground_truth.csv
# 3. SKIP-aware (perhitungkan frame AITS yang dilewatkan sebagai FN):
python tools/evaluator.py --detections cloud/logs/detections_log.csv --ground-truth ground_truth/ground_truth.csv --rtt-log edge/edge_rtt_log.csv
```
