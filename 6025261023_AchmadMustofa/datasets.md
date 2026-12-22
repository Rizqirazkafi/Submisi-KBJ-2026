# Datasets Used in This Research

All experiments evaluate eight standard 8-bit grayscale cover images resized to `512 × 512` pixels (three natural images and five medical DICOM images), following the benchmark setup of Putri and Ahmad (2025).

## 1. Natural Images — USC-SIPI Image Database

| Field | Details |
| :--- | :--- |
| **Source Portal URL** | https://sipi.usc.edu/database/ |
| **Volume** | Miscellaneous Volume (USC-SIPI) |
| **Images Used** | `Baboon` (`4.2.03.tiff`), `Peppers` (`4.2.07.tiff`), `Boat` (`boat.512.tiff`) |
| **Preprocessing** | Loaded in grayscale via OpenCV (`cv2.IMREAD_GRAYSCALE`) and resized to `512 × 512` pixels (`uint8`, `0–255`). |

## 2. Medical Images — DICOM Library

| Field | Details |
| :--- | :--- |
| **Source Portal URL** | https://www.dicomlibrary.com/ |
| **Images Used** | `Hand`, `Leg`, `Head`, `Abdominal`, `Chest` (five anonymized DICOM series) |
| **Local DICOM Series IDs** | `Hand` (`9ab20df7b89dd84716029b777ed7a5b2`), `Leg` (`02ef8f31ea86a45cfce6eb297c274598`), `Head` (`3b1cda064d9d7f2afffac6dab4b6eaf9`), `Abdominal` (`a05270ea39afe373939d192e69ef435a`), `Chest` (`feb6447a72c9a0a31e1bb4459e547964`) |
| **Preprocessing** | Middle slice extracted via `pydicom`, converted to grayscale if RGB, min–max normalized to `0–255`, cast to `uint8`, and resized to `512 × 512` pixels. |
