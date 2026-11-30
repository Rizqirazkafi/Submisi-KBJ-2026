# Datasets and Experimental Traces

This file lists the URLs, provenance, and deterministic generation procedures for all datasets, evaluation traces, and pretrained weights used in **AITS-Edge**.

## 1. Source Repositories (Primary Archives)

| Artifact | URL | Contents |
|---|---|---|
| AITS-Edge Thesis Repository | https://github.com/AdamFirman8124/Tesis | Full 272-run per-frame CSV logs (`Tesis/edge/logs/`), 15 test images, ground-truth labels, trace generators, and analysis scripts |
| Prior Undergraduate Baseline Repository | https://github.com/AdamFirman8124/Skripsi | Origin of the 15 waste test images (`sample_1.jpg` to `sample_15.jpg`) and `es-yolov8.pt` weights |
| Prior Baseline Publication (JUTIF 2025) | https://doi.org/10.52436/1.jutif.6.6.3540 | Empirical baseline comparing static MJPEG vs. HTTP POST snapshot transmission over unconstrained Wi-Fi |
| Ultralytics YOLOv8 Architecture & COCO Pretrained Weights | https://github.com/ultralytics/ultralytics | Base `yolov8n` architecture and pretrained COCO model used for independent ground-truth cross-checking |

## 2. Frame-Level Waste Test Images (15 Images)

- **Location in submission:** `src/edge/test_images/sample_1.jpg` through `src/edge/test_images/sample_15.jpg` (total size: 642.7 KB).
- **Ground-truth labels:** `src/ground_truth/ground_truth.csv` (verified via convergent checks across class-design rules, independent COCO YOLOv8n checks for organic/food items, and multi-threshold `es-yolov8.pt` sweeps; see `src/ground_truth/README.md`).
- **Archive URL:** https://github.com/AdamFirman8124/Tesis/tree/main/Tesis/edge/test_images
- **Purpose:** Sharpness reference calibration (`quality_ref = 3400.0`), confidence normalization (`conf_ref = 0.63`), and detector recall verification (`conf = 0.10` -> `26.7%` vs. `conf = 0.02` -> `86.7%`, `F1 = 92.9%`).

## 3. Detector Weights (`es-yolov8.pt`)

- **Location in submission:** `src/cloud/models/es-yolov8.pt` (6.09 MB, single-class waste detector based on YOLOv8n).
- **Archive URL:** https://github.com/AdamFirman8124/Tesis/blob/main/Tesis/cloud/models/es-yolov8.pt
- **Training dataset provenance note:** The external raw training image collection originally used to fine-tune `es-yolov8.pt` during the undergraduate study is not mirrored in this repository; `[Original training dataset URL not archived in repo; reproducible fine-tuned weights are supplied directly in src/cloud/models/es-yolov8.pt]`. Re-training support for any Ultralytics-format waste dataset is provided in `src/tools/train_model.py`.

## 4. Controlled Synthetic Evaluation Video Traces (5 Traces)

To keep repository size compact, the five generated `.mp4` videos (~136 MB total) are omitted from git while their exact segment ground-truth metadata files (`.json`) are included under `src/edge/videos/`. Every `.mp4` file is deterministically reproducible from the scripts in `src/tools/`:

| Trace Name | Metadata File | Resolution / FPS | Duration (s) | Segments | Seed | Purpose |
|---|---|---|---|---|---|---|
| `trace_cal` | `src/edge/videos/trace_cal.json` | 1280x720 / 30 | 65.633 | 11 | `7` | Separate calibration split (prevents data leakage) |
| `trace_eval` | `src/edge/videos/trace_eval.json` | 1280x720 / 30 | 97.367 | 15 | `42` | Main 48-run unpinned and 80-run 1-core evaluation |
| `trace_dense` | `src/edge/videos/trace_dense.json` | 1280x720 / 30 | 112.800 | 26 | `101` | High-activity stress trace (50.8% active frames) |
| `trace_sparse` | `src/edge/videos/trace_sparse.json` | 1280x720 / 30 | 147.000 | 13 | `202` | Low-activity long-idle stress trace (10.8% active frames) |
| `trace_dynamic_light` | `src/edge/videos/trace_dynamic_light.json` | 1280x720 / 30 | 113.667 | 17 | `303` | Sinusoidal +/-12% brightness oscillation robustness test |

Regeneration commands (run from `src/`):

```bash
python tools/make_trace.py --out-dir edge/videos --name trace_cal --minutes 1.0 --seed 7
python tools/make_trace.py --out-dir edge/videos --name trace_eval --minutes 1.5 --seed 42
python tools/generate_additional_traces.py
```

## 5. Experimental Output Datasets (272 Runs, 32,640 Frame Decisions)

- **Aggregated tables & permutation tests included locally:** `results/tables/*.csv`
- **Full per-frame logs URL:** https://github.com/AdamFirman8124/Tesis/tree/main/Tesis/edge/logs
