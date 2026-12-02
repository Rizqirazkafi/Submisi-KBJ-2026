# AITS-Edge: Utility-Aware Adaptive Image Transmission with Closed-Loop Detection Feedback for Edge-Cloud Object Detection

## Author Information

- **Full Name:** Firmansyah Achmad Adam
- **NRP:** 6025261018
- **Course / Program:** Network Centric Computation (Komputasi Berbasis Jaringan), Master of Informatics, Department of Informatics, Institut Teknologi Sepuluh Nopember (ITS), Surabaya, Indonesia
- **Email:** adamfirman078@gmail.com

## Title

AITS-Edge: Utility-Aware Adaptive Image Transmission with Closed-Loop Detection Feedback for Edge-Cloud Object Detection

## Abstract

Edge-cloud visual monitoring pipelines often suffer bandwidth saturation and high tail latency when streaming full-resolution frames over constrained wireless links. Building on our earlier evaluation of static MJPEG streaming versus periodic HTTP snapshots on unconstrained Wi-Fi, this paper presents and evaluates AITS-Edge, a utility-aware adaptive image transmission controller. AITS-Edge combines five normalized signals (motion, sharpness, frame age, cloud detection feedback, and round-trip network cost) into a linear utility score mapped onto four transmission tiers (SKIP, LOW, MEDIUM, HIGH), paired with an anti-starvation timer and single-clock edge latency logging. Across 272 experimental runs (32,640 frame decisions) spanning four network profiles (Normal, 120 ms Delay, 512 kbps Limited, and 5% Loss), 1-core CPU pinning, and three additional video stress traces, AITS-Edge reaches 93.3% decision accuracy (compared with 24.2% for Fixed and 86.1% for Motion-Only) while cutting payload volume by 80.4% against Fixed and 74.0% against Motion-Only on the 48-run main benchmark (p = 0.0004). Under 512 kbps throttling, AITS-Edge lowers 95th-percentile RTT from 1,840.7 ms (30.0% deadline misses) to 575.6 ms (2.4% misses). Removing server feedback drops event recall to 60.4% (vs. 83.3% with feedback enabled). Three limitations also appear in the measurements: (1) lower event recall than Motion-Only (83.3% vs. 100.0%, p = 0.0070) under baseline thresholds, (2) high-resolution byte inflation when lowering the HIGH threshold to 0.18 on 1-core runs, and (3) lower accuracy under sinusoidal lighting changes.

## Keywords

Adaptive image transmission, closed-loop feedback, edge-cloud computing, tail latency, utility-aware networking, waste object detection.

## License Scope

The license in [`LICENSE`](./LICENSE) applies only to the files inside `6025261018_FirmansyahAchmadAdam/` and not to the rest of the `Submisi-KBJ-2026` repository:

- **Source code and container configuration** (`src/`, `Dockerfile`, `docker-compose.yml`, `requirements.txt`): [MIT License](https://opensource.org/license/mit).
- **Paper, figures, result tables, and documentation** (`paper/`, `results/`, `README.md`, `datasets.md`): [Creative Commons Attribution 4.0 International (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/).

## Directory Structure

```text
6025261018_FirmansyahAchmadAdam/
├── README.md              # Author details, abstract, keywords, license scope, setup, and versions
├── LICENSE                # MIT (code) + CC BY 4.0 (paper/results), scoped to this folder
├── Dockerfile             # Python 3.13 container for cloud, netem proxy, edge client, and tools
├── docker-compose.yml     # Cloud YOLOv8 server + HTTP netem proxy services
├── requirements.txt       # Python runtime dependencies
├── datasets.md            # Dataset links, synthetic trace seeds, and reproduction steps
├── paper/
│   ├── article.tex        # IEEEtran conference LaTeX source
│   ├── article.bib        # BibTeX references (26 entries)
│   ├── article.docx       # IEEE two-column Word manuscript
│   ├── article.pdf        # PDF manuscript
│   ├── fig1_architecture.png
│   ├── fig2_main_tradeoff.png
│   ├── fig3_ablation_singlecore.png
│   └── fig4_multitrace.png
├── src/
│   ├── cloud/             # FastAPI YOLOv8 server (server.py, inference.py, metrics.py, models/es-yolov8.pt)
│   ├── edge/              # Utility engine (adaptive.py), client (camera_client.py), 15 test images, trace JSONs
│   ├── ground_truth/      # 15-image detector ground truth (ground_truth.csv)
│   └── tools/             # Netem proxy, experiment runners, trace generators, calibration, and analysis scripts
└── results/
    ├── README.md          # Summary of 272 experimental runs and detector evaluation
    ├── tables/            # CSV aggregate tables, per-run metrics, permutation tests, frame-level eval
    └── figures/           # 300 DPI result figures
```

## Running the Experiments

### Docker

```bash
# Build and start cloud inference server (port 8000) and HTTP netem proxy (port 8010)
docker compose up --build -d

# Check server health
curl http://127.0.0.1:8000/health

# Generate the 5 synthetic video traces inside the container
docker compose exec cloud python tools/make_trace.py --out-dir edge/videos --name trace_cal --minutes 1.0 --seed 7
docker compose exec cloud python tools/make_trace.py --out-dir edge/videos --name trace_eval --minutes 1.5 --seed 42
docker compose exec cloud python tools/generate_additional_traces.py

# Run frame-level YOLOv8 evaluation on the 15 test images
docker compose exec cloud python tools/eval_frame_level.py
```

### Local Python

```bash
python -m venv .venv
# Windows PowerShell: .venv\Scripts\Activate.ps1
# Linux/macOS:        source .venv/bin/activate
pip install -r requirements.txt

cd src
python tools/make_trace.py --out-dir edge/videos --name trace_cal --minutes 1.0 --seed 7
python tools/make_trace.py --out-dir edge/videos --name trace_eval --minutes 1.5 --seed 42
python tools/generate_additional_traces.py

# Terminal 1: start cloud server
uvicorn cloud.server:app --host 127.0.0.1 --port 8000

# Terminal 2: run 1 repetition across all arms and network profiles
python tools/run_experiment.py --video edge/videos/trace_eval.mp4 --meta edge/videos/trace_eval.json --reps 1 --out-dir edge/logs/repro_check
```

## Runtime, Framework, and Library Versions

Versions used during the local experiments on Windows 11 (x86_64):

| Component | Package / Runtime | Version | Role |
|---|---|---|---|
| Language | Python | `3.13.14` | Edge, cloud, proxy, and analysis scripts |
| Web API | `fastapi` | `0.143.3` | Cloud `/infer` and `/health` endpoints |
| ASGI Server | `uvicorn` | `0.54.0` | HTTP server for FastAPI and proxy |
| Object Detection | `ultralytics` | `8.4.182` | YOLOv8 inference (`es-yolov8.pt`) |
| ML Backend | `torch` / `torchvision` | `2.14.1` / `0.29.1` | CPU inference backend |
| Computer Vision | `opencv-python` | `5.0.0.93` | Frame decode, grayscale resize, Laplacian, JPEG encode |
| Imaging | `pillow` | `13.0.0` | Server image decoding |
| Data & Math | `numpy` / `pandas` | `2.5.4` / `3.0.6` | Utility calculation, CSV metrics, permutation tests |
| HTTP Clients | `requests` / `httpx` | `2.34.2` / `0.28.1` | Edge upload client and async netem proxy |
| Plotting | `matplotlib` | `3.11.2` | Result plots |
| System & Config | `psutil` / `PyYAML` | `7.2.2` / `6.0.3` | 1-core CPU pinning (`--pin-cpu 1`) and config files |
