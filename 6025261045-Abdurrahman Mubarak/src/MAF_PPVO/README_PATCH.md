# MAF_PPVO - patch & dekoder (hanya mode cp)

Status: dijalankan di MATLAB R2025b (`matlab -batch main`) pada Airplane.bmp, payload 10.000 bit, rng(0):
PSNR 64,40 dB, EER = 0, citra identik. Hasil citra lain/payload lain: lihat bagian "Validasi".

## Cara pakai
Buka `main.m`, atur `imgs`, `payloads`, lalu jalankan. Tidak ada lagi pilihan `mode`
(mode `threshold` dan `seq` dihapus; `cp` adalah satu-satunya mode).

## Apa itu "cp" sekarang
1. Error tiap layer (F*/B*) dihitung menurut urutan global (Sec. 3.1), Key = CP_M
   (Eq. 12-17): (jumlah kompleksitas BN konteks terpilih + kompleksitas target)/(BN+1).
2. Hanya error dengan CP_M <= T yang dipakai. T = CP_M terkecil yang kapasitasnya >= payload
   per layer (pencarian biner di `Embed_data.m`), disimpan di side info.
3. Pemasangan odd/even (F*/B*) dan penggunaan error mengikuti URUTAN GLOBAL, bukan peringkat CP_M.
4. Dekoder (`Extract_data.m`) mundur dari akhir urutan global, menghitung ulang CP_M dengan
   `ctx_bounds` dari piksel konteks (p+1..p+40) yang sudah dipulihkan, lalu melewati piksel ber-CP_M > T.

## Perbedaan dengan paper dan kode asli
- Kode asli: ERR diurutkan menurut CP_M dan dipasangkan menurut peringkat CP_M (tidak bisa didekode).
  Di sini hanya HIMPUNAN error yang ditentukan CP_M (ambang); pemasangan tetap urutan global.
  Paper tidak menjelaskan pemilihan error ini (hanya "embedding termination position").
- Side info (BN, BTP, T, a, last, map, location map) diteruskan lewat struct `side`, tidak dibenamkan
  ke citra, sehingga auxiliary information paper tidak direalisasikan.
- Payload yang tercapai 9.996 bit (bukan 10.000): `num` mulai dari 1 dan loop berhenti saat
  `num >= ceil(payload/4)` per layer (perilaku kode asli, tidak diubah).
- (n*, t*) dicari oleh `Select_Calculate_predicted` (n* = 24 untuk Airplane); `main.m` di folder ini
  tidak punya `use_paper_params`.
- Pemilihan mapping (`Select_optimal_3mapping`) dan kriteria (n,t) tidak diubah.

## File
Baru: `Extract_data.m`, `sort_layer.m`, `ctx_order.m`, `ctx_bounds.m`. Dihapus: `layer_keys.m`.
| File | Perubahan |
|---|---|
| Calculate_predicted.m | F ikut diurutkan; Pmax memakai t elemen; keluaran SeqIdx & Key (=CP_M); tanpa argumen mode; ERR tetap urutan global |
| predit_DC.m | F ikut diurutkan; Pmax memakai t elemen; normalisasi seragam |
| Select_Calculate_predicted.m | split odd/even (bukan separuh atas/bawah) |
| Secret_data_embedding.m | `Back_Sig(YRID)`; keluaran `info`; msg & mapping opsional |
| Embed_data.m | tanpa mode; pencarian biner T pada CP_M; side info; SSIM dengan DynamicRange 255; kapasitas = num-1 |
| Extract_data.m | CP_M dihitung ulang dengan ctx_bounds; tanpa layer_keys/mode |
| main.m | tanpa mode |

## Validasi
`test_multi.m` (MATLAB R2025b, rng(0)): EER = 0 dan citra identik untuk semua kasus.

| Citra | PSNR 10.000 bit | PSNR 20.000 bit |
|---|---|---|
| Airplane | 64,40 | 60,84 |
| Baboon | 56,74 | 50,83 |
| Barbara | 61,96 | 58,16 |
| Boat | 60,05 | 55,90 |
| Peppers | 60,54 | 56,82 |
