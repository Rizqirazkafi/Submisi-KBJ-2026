#!/usr/bin/env bash
# Jalankan edge client di laptop Ubuntu 1-core / 1-thread.
# Pastikan venv aktif: source .venv/bin/activate
python camera_client.py --source images --resolution 640p --interval 1.0

