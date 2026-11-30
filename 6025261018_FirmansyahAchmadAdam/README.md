# AITS-Edge: Utility-Aware Adaptive Image Transmission with Closed-Loop Detection Feedback for Edge-Cloud Object Detection

## Author Information

- **Full Name:** Firmansyah Achmad Adam
- **NRP:** 6025261018
- **Program:** Master of Informatics (Network Centric Computation / Komputasi Berbasis Jaringan), Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS), Surabaya, Indonesia
- **Email:** adamfirman078@gmail.com

## Title

AITS-Edge: Utility-Aware Adaptive Image Transmission with Closed-Loop Detection Feedback for Edge-Cloud Object Detection

## Abstract

Edge-cloud visual monitoring pipelines frequently experience bandwidth exhaustion and severe tail latency when streaming full-resolution frames across constrained wireless links. Building on our prior empirical evaluation of static MJPEG streaming versus periodic HTTP snapshots under unconstrained Wi-Fi, this paper presents and evaluates AITS-Edge, a utility-aware adaptive image transmission controller governed by a five-component linear utility score (motion, sharpness, frame age, server detection feedback, and round-trip network cost) mapped into four discrete tiers (SKIP, LOW, MEDIUM, HIGH) with an anti-starvation guard and single-clock edge latency profiling. Across 272 controlled experimental runs (32,640 frame decisions) spanning four network emulation profiles (Normal, 120 ms Delay, 512 kbps Limited, and 5% Loss), 1-core CPU pinning, and three additional environmental stress traces, AITS-Edge achieves 93.3% decision accuracy (versus 24.2% fixed and 86.1% motion-only) while reducing communication volume by 80.4% versus fixed transmission and 74.0% versus motion-only on the 48-run main profile (p = 0.0004). Under 512 kbps throttling, AITS-Edge cuts 95th-percentile RTT from 1,840.7 ms (30.0% deadline misses) to 575.6 ms (2.4% misses). Ablation validates that removing server feedback collapses event recall to 60.4% (vs. 83.3% full AITS-Edge). We also report three residual trade-offs: (1) lower aggregate recall than motion-only (83.3% vs. 100.0%, p = 0.0070) under baseline thresholds, (2) high-resolution byte inflation when lowering the HIGH threshold to 0.18 under 1-core runs, and (3) negative accuracy under sinusoidal lighting fluctuations.

## Keywords

Adaptive image transmission, closed-loop feedback, edge-cloud computing, tail latency, utility-aware networking, waste object detection.

## License Scope

The dual license in [`LICENSE`](./LICENSE) applies **individually** to the work inside `6025261018_FirmansyahAchmadAdam/` and does not apply globally to the parent `Submisi-KBJ-2026` repository:

- **Source code & container files** (`src/`, `Dockerfile`, `docker-compose.yml`, `requirements.txt`): [MIT License](https://opensource.org/license/mit) (OSI-approved Open Source Software).
- **Paper, figures, result tables, and documentation** (`paper/`, `results/`, `README.md`, `datasets.md`): [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

## Directory Structure

```text
6025261018_FirmansyahAchmadAdam/
├── README.md              # Metadata, abstract, keywords, license scope, replication guide & dependencies
├── LICENSE                # MIT (code) + CC BY 4.0 (paper/results), scoped to this folder
├── Dockerfile             # Reproducible Python 3.13 container for cloud, proxy, edge, and tools
├── docker-compose.yml     # Multi-service runtime (cloud YOLOv8 server + HTTP netem proxy)
├── requirements.txt       # Python dependency specification
├── datasets.md            # Dataset URLs, synthetic trace seeds, and provenance
├── paper/
│   ├── article.tex        # IEEEtran conference LaTeX source (uses BibTeX article.bib)
│   ├── article.bib        # 26-entry IEEEtran BibTeX bibliography
│   ├── article.docx       # Two-column US Letter IEEE Word manuscript
│   ├── article.pdf        # Compiled PDF manuscript
│   ├── fig1_architecture.png
│   ├── fig2_main_tradeoff.png
│   ├── fig3_ablation_singlecore.png
│   └── fig4_multitrace.png
├── src/
│   ├── cloud/             # FastAPI YOLOv8 server (server.py, inference.py, metrics.py, models/es-yolov8.pt)
│   ├── edge/              # Utility engine (adaptive.py), client (camera_client.py), 15 test images, trace JSONs
│   ├── ground_truth/      # 15-image detector ground truth (ground_truth.csv)
│   └── tools/             # Netem proxy, experiment runners, trace generators, calibration, stats & paper builder
└── results/
    ├── README.md          # Summary explanation of all 272 runs + detector calibration
    ├── tables/            # Verified CSV aggregate tables, per-run logs, permutation tests, frame eval
    └── figures/           # 300 DPI publication figures
```

## Replication and Reproducibility

### Option 1: Docker (Recommended)

```bash
# Build image and start cloud inference server (port 8000) + HTTP netem proxy (port 8010)
docker compose up --build -d

# Verify cloud health endpoint
curl http://127.0.0.1:8000/health

# Regenerate the 5 deterministic synthetic evaluation video traces inside the container
docker compose exec cloud python tools/make_trace.py --out-dir edge/videos --name trace_cal --minutes 1.0 --seed 7
docker compose exec cloud python tools/make_trace.py --out-dir edge/videos --name trace_eval --minutes 1.5 --seed 42
docker compose exec cloud python tools/generate_additional_traces.py

# Run frame-level YOLOv8 threshold calibration check (15 test images)
docker compose exec cloud python tools/eval_frame_level.py
```

### Option 2: Local Python Environment

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS:        source .venv/bin/activate
pip install -r requirements.txt

# 1. Generate video traces (metadata JSONs already exist in src/edge/videos/)
cd src
python tools/make_trace.py --out-dir edge/videos --name trace_cal --minutes 1.0 --seed 7
python tools/make_trace.py --out-dir edge/videos --name trace_eval --minutes 1.5 --seed 42
python tools/generate_additional_traces.py

# 2. Start cloud server (Terminal 1)
uvicorn cloud.server:app --host 127.0.0.1 --port 8000

# 3. Run benchmark matrix (Terminal 2, example 1 repetition)
python tools/run_experiment.py --video edge/videos/trace_eval.mp4 --meta edge/videos/trace_eval.json --reps 1 --out-dir edge/logs/repro_check
```

## Environment, Frameworks, and Library Versions

Exact software versions recorded during the primary experiments and IEEE paper generation on Windows 11 (x86_64):

| Component | Package / Runtime | Exact Tested Version | Role |
|---|---|---|---|
| Programming Language | Python | `3.13.14` | Core edge, cloud, proxy, and analysis runtime |
| Web / API Framework | `fastapi` | `0.143.3` | Cloud `/infer` and `/health` REST server |
| ASGI Server | `uvicorn` | `0.54.0` | HTTP server hosting FastAPI |
| Object Detection | `ultralytics` | `8.4.182` | YOLOv8 inference (`es-yolov8.pt`) |
| Deep Learning Backend | `torch` / `torchvision` | `2.14.1` / `0.29.1` | PyTorch CPU inference runtime |
| Computer Vision | `opencv-python` | `5.0.0.93` | Frame decoding, grayscale resize, Laplacian sharpness, JPEG encode |
| Image Handling | `pillow` | `13.0.0` | Cloud PIL decoding |
| Numerical & Tabular | `numpy` / `pandas` | `2.5.4` / `3.0.6` | Utility math, CSV aggregation, permutation testing |
| HTTP Clients | `requests` / `httpx` | `2.34.2` / `0.28.1` | Edge upload client and async HTTP netem proxy |
| Visualization | `matplotlib` | `3.11.2` | 300 DPI IEEE figure generation |
| Document Generation | `python-docx` / `lxml` | `1.2.0` / `6.1.3` | Automated two-column IEEE `.docx` builder |
| System & Config | `psutil` / `PyYAML` | `7.2.2` / `6.0.3` | CPU core pinning (`--pin-cpu 1`) and scenario config |
| PDF Export | Microsoft Word (COM) | `16.0` | Conversion of `article.docx` to `article.pdf` |
