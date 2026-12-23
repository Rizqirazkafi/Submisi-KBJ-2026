# Datasets and Evaluation Traces

This file documents the sources and reproduction steps for the datasets, test images, synthetic video traces, and detector weights used in AITS-Edge.

## 1. Source Repositories

| Resource | URL | Description |
|---|---|---|
| Main Thesis Repository | https://github.com/AdamFirman8124/Tesis | Full 272-run per-frame CSV logs (`Tesis/edge/logs/`), 15 test images, ground-truth labels, trace generators, and experiment scripts |
| Earlier Undergraduate Baseline Repository | https://github.com/AdamFirman8124/Skripsi | Origin of the 15 waste test images (`sample_1.jpg` to `sample_15.jpg`) and `es-yolov8.pt` weights |
| Prior Baseline Paper (JUTIF 2025) | https://doi.org/10.52436/1.jutif.6.6.3540 | Earlier static MJPEG vs. HTTP POST snapshot benchmark on Raspberry Pi 5 over Wi-Fi |
| Ultralytics YOLOv8 | https://github.com/ultralytics/ultralytics | Base `yolov8n` architecture and COCO pretrained weights used during ground-truth verification |

## 2. Frame-Level Waste Test Images (15 Images)

- **Path in submission:** `src/edge/test_images/sample_1.jpg` through `src/edge/test_images/sample_15.jpg` (642.7 KB total).
- **Labels:** `src/ground_truth/ground_truth.csv` (see `src/ground_truth/README.md` for labeling rules).
- **Repository URL:** https://github.com/AdamFirman8124/Tesis/tree/main/Tesis/edge/test_images
- **Usage:** Sharpness reference calibration (`quality_ref = 3400.0`), confidence normalization (`conf_ref = 0.63`), and detector threshold evaluation (`conf = 0.10` -> `26.7%` recall vs. `conf = 0.02` -> `86.7%` recall, `F1 = 92.9%`).

## 3. Detector Weights (`es-yolov8.pt`)

- **Path in submission:** `src/cloud/models/es-yolov8.pt` (6.09 MB, single-class waste detector built on YOLOv8n).
- **Repository URL:** https://github.com/AdamFirman8124/Tesis/blob/main/Tesis/cloud/models/es-yolov8.pt
- **Training provenance:** The raw image set used during the earlier undergraduate training of `es-yolov8.pt` is not archived in this repository. The resulting fine-tuned weights are supplied directly in `src/cloud/models/es-yolov8.pt`, and `src/tools/train_model.py` supports retraining on any Ultralytics-format waste dataset.

## 4. Synthetic Evaluation Video Traces (5 Traces)

To keep the submission compact, the five `.mp4` video files (~136 MB total) are excluded from git while their segment ground-truth metadata files (`.json`) are included in `src/edge/videos/`. Each video can be regenerated deterministically from `src/`:

| Trace | Metadata File | Resolution / FPS | Duration (s) | Segments | Seed | Role |
|---|---|---|---|---|---|---|
| `trace_cal` | `src/edge/videos/trace_cal.json` | 1280x720 / 30 | 65.633 | 11 | `7` | Calibration split (separate from evaluation) |
| `trace_eval` | `src/edge/videos/trace_eval.json` | 1280x720 / 30 | 97.367 | 15 | `42` | Main 48-run unpinned and 80-run 1-core evaluation |
| `trace_dense` | `src/edge/videos/trace_dense.json` | 1280x720 / 30 | 112.800 | 26 | `101` | High-activity trace (50.8% active frames) |
| `trace_sparse` | `src/edge/videos/trace_sparse.json` | 1280x720 / 30 | 147.000 | 13 | `202` | Long-idle trace (10.8% active frames) |
| `trace_dynamic_light` | `src/edge/videos/trace_dynamic_light.json` | 1280x720 / 30 | 113.667 | 17 | `303` | Sinusoidal +/-12% brightness variation test |

Commands (run from `src/`):

```bash
python tools/make_trace.py --out-dir edge/videos --name trace_cal --minutes 1.0 --seed 7
python tools/make_trace.py --out-dir edge/videos --name trace_eval --minutes 1.5 --seed 42
python tools/generate_additional_traces.py
```

## 5. Experimental Logs (272 Runs)

- **Summary CSV tables in this submission:** `results/tables/*.csv`
- **Full per-frame logs:** https://github.com/AdamFirman8124/Tesis/tree/main/Tesis/edge/logs
