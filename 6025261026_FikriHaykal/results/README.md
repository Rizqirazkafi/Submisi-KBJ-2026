# Results

Raw outputs of every experiment run reported in the paper: 48 runs of the main experiment and 6 ablation runs, each applied to the same 50 cover stickers. Each folder is one run of `presaka batch`, that is, one combination of method, threshold, precision, message length, and slot-order key.

Only numbers and HTML reports are included. The cover, stego, and restored stickers are not, because the covers belong to Telegram and their artists (see [`../datasets.md`](../datasets.md)), and every stego or restored file is a modified copy of one of them. Rendered frames are left out for the same reason.

The findings themselves are discussed in the paper. This folder holds the per-sticker data behind them so every table and figure can be checked or recomputed.

## Getting the files

All 54 run folders are packed into a single archive, [`results.zip`](results.zip) (about 27 MB, 5,671 files once extracted). Extract it inside this folder:

```bash
cd results
unzip results.zip
```

This puts the 54 run folders next to this README, so every relative link below works as written. The archive also holds a copy of this README at its root.

```text
results/
├── README.md
├── results.zip
├── de_T1_p0_panjang_key/      ← after extraction, one folder per run
├── de_T1_p0_panjang_nokey/
├── …
└── pee_T16_p0_pendek_nokey/
```

## Folder names

```text
<method>_T<threshold>_p<precision>_<message>_<key>[_<ablation>]
```

| Part | Values | Meaning |
|---|---|---|
| `method` | `pee`, `de` | Prediction-error expansion or difference expansion |
| `T` | 1, 2, 4, 8, 16 | Embedding threshold |
| `p` | 0, 3, 4, 5, 6 | Fractional digits forced on body slots. 0 keeps each number's original digits |
| `message` | `panjang`, `pendek` | Long (128-byte) or short (16-byte) message, from [`../src/config/`](../src/config/) |
| `key` | `key`, `nokey` | With or without the slot-order key `kunci-eksperimen` |
| `ablation` | `nopad`, `hdronly`, `hdraux` | Distortion-only variants: no zero padding after the payload, header region only, header plus AUX block |

How the 48 runs map to the experiments (E1–E5, run ids R01–R48) is listed in the [experiment design section of the code README](../src/README.md#14-experiment-design).

## Files in each run

```text
<run>/
├── results/
│   ├── batch.csv        one row per cover: capacity, sizes, times, CRC, BER, levels 1–4, coordinate and pixel metrics
│   ├── run.json         the combination, message length and sha256, covers attempted, succeeded, level 2 passed, time
│   └── presaka.toml     the configuration file in effect for the run
└── metrics/
    ├── NN.metrics.json  distortion of one stego against its cover
    ├── NN.metrics.html  the same, as a self-contained page with a PSNR-per-frame chart and the full calculation
    ├── summary.csv      one row per stego, all metric fields plus the embed settings
    └── summary.html     overview of the run with links to each per-sticker page
```

Every run folder holds the same 105 files: 3 under `results/` and 102 under `metrics/` (two per cover plus the two summaries). `NN` is the cover number, 01–50, matching the cover list in [`../datasets.md`](../datasets.md). The HTML pages open offline in any browser; start from `metrics/summary.html`.

## Main columns

`results/batch.csv` is the file most tables in the paper are built from.

| Column | Meaning |
|---|---|
| `capacity_bits` | Bits the cover can hold under this method, T, and precision |
| `payload_bits`, `embedding_rate` | Bits actually embedded, and their share of capacity |
| `bytes_before`, `bytes_after`, `bytes_delta` | `.tgs` size of the cover and the stego |
| `embed_ms`, `extract_ms` | Wall-clock time of embedding and extraction |
| `crc_ok`, `ber` | Payload integrity and bit error rate of the recovered message |
| `level1`–`level4` | Reversibility: message, every JSON number as a decimal, JSON bytes, `.tgs` bytes |
| `coord_psnr`, `coord_mse`, `coord_changed`, `coord_max_abs_error` | Distortion measured on the keyframe numbers themselves, peak 512 |
| `coord_ssim_mean`, `coord_ssim_min` | 1D SSIM along each keyframe series |
| `pixel_psnr_mean`, `pixel_psnr_min`, `pixel_ssim_mean`, `pixel_ssim_min` | Distortion on frames rendered with rlottie, averaged over frames and for the worst frame |
| `error` | Empty when the cover went through; otherwise the reason it failed |

Every metric is defined in the [method section of the code README](../src/README.md#13-method). An infinite PSNR (identical inputs) is written as `inf`.

## Notes

- Pixel metrics come from the rlottie renderer, which is a research proxy and can differ slightly from what the Telegram app draws.
- The ablation runs only embed; they skip extraction and the reversibility checks, so `ber` and `level1`–`level4` are empty there.
- To reproduce a run, put the 50 covers in `src/data/batch/<run>/cover/` and repeat the command from the run list; the stored `presaka.toml` and `run.json` record the exact settings.
