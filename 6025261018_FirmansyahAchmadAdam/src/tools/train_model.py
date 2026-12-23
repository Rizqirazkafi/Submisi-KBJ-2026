# tools/train_model.py
# Latih ulang model deteksi sampah (es-yolov8) dari dataset YOLO.
#
# Kebutuhan: dataset format Ultralytics (folder images/ + labels/ atau file
# data.yaml). Contoh:
#   .\cloud\.venv\Scripts\python.exe tools\train_model.py --data datasets\sampah\data.yaml --epochs 100
#
# Model lama dicadangkan otomatis ke cloud/models/es-yolov8.pt.bak.
# Setelah pelatihan: jalankan ulang evaluasi deteksi dan kalibrasi
# (tools/calibrate.py) karena distribusi confidence akan berubah,
# sehingga parameter conf_ref di edge/adaptive.py perlu disesuaikan.
import argparse
import shutil
import time
from pathlib import Path

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
MODEL_OUT = ROOT / "cloud" / "models" / "es-yolov8.pt"


def main():
    ap = argparse.ArgumentParser(description="Latih ulang model deteksi sampah")
    ap.add_argument("--data", required=True,
                    help="path data.yaml atau folder dataset format Ultralytics")
    ap.add_argument("--base", default="yolov8n.pt",
                    help="model dasar (default yolov8n.pt pretrained COCO)")
    ap.add_argument("--epochs", type=int, default=100)
    ap.add_argument("--imgsz", type=int, default=640)
    ap.add_argument("--batch", type=int, default=16)
    ap.add_argument("--device", default="cpu", help="cpu / 0 / 0,1")
    ap.add_argument("--name", default="es-yolov8-retrain")
    args = ap.parse_args()

    if not MODEL_OUT.exists():
        raise SystemExit(f"Model lama tidak ditemukan: {MODEL_OUT}")

    t0 = time.time()
    model = YOLO(args.base)
    results = model.train(data=str(args.data), epochs=args.epochs,
                          imgsz=args.imgsz, batch=args.batch,
                          device=args.device, name=args.name,
                          patience=20, seed=7)

    best = Path(results.save_dir) / "weights" / "best.pt"
    if not best.exists():
        raise SystemExit(f"Hasil pelatihan tidak ditemukan: {best}")

    backup = MODEL_OUT.with_suffix(".pt.bak")
    shutil.copy2(MODEL_OUT, backup)
    shutil.copy2(best, MODEL_OUT)
    print(f"\nModel lama  : {backup}")
    print(f"Model baru  : {MODEL_OUT}")
    print(f"Durasi      : {(time.time() - t0) / 60:.1f} menit")

    m = YOLO(str(MODEL_OUT))
    v = m.val(data=str(args.data), imgsz=args.imgsz, device=args.device)
    print(f"\nValidasi akhir: mAP50={v.box.map50:.3f} mAP50-95={v.box.map:.3f}")
    print("Bandingkan recall 26,7% (model lama) dengan mAP50 di atas.")


if __name__ == "__main__":
    main()
