# cloud/inference.py
from pathlib import Path
from typing import List, Dict, Any

from PIL import Image
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent
MODEL_PATH = ROOT / "models" / "es-yolov8.pt"

print(f"[inference] Memuat model dari: {MODEL_PATH}")
model = YOLO(str(MODEL_PATH))  # load sekali di awal


def run_inference_pil(img: Image.Image) -> Dict[str, Any]:
    """
    img: PIL.Image RGB
    return: dict dengan daftar deteksi
    """
    # conf=0.02 (terkalibrasi) meningkatkan frame-level recall pada test images:
    # 26.7% (4/15, conf 0.10) -> 86.7% (13/15), precision 100%, F1 92.9%.
    # Bukti: tools/eval_frame_level.py -> logs/frame_level_eval_summary.csv
    results = model(img, verbose=False, conf=0.02, iou=0.5)
    r = results[0]

    detections: List[Dict[str, Any]] = []
    for box in r.boxes:
        cls_id = int(box.cls[0])
        conf = float(box.conf[0])
        x1, y1, x2, y2 = map(float, box.xyxy[0])

        detections.append(
            {
                "class_id": cls_id,
                "class_name": r.names[cls_id],
                "conf": conf,
                "bbox": [x1, y1, x2, y2],
            }
        )

    return {"detections": detections}
