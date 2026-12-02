#!/usr/bin/env bash
# Jalankan cloud server (FastAPI + YOLO) di PC Windows.
# Pastikan venv aktif: .\.venv\Scripts\activate
# Lalu:
python -m uvicorn server:app --host 0.0.0.0 --port 8000

