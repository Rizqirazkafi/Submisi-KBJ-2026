# tools/eval_frame_level.py
# Evaluasi deteksi frame-level pada edge/test_images vs ground_truth/ground_truth.csv
# Menghasilkan: logs/evaluation_frame_level.csv (deteksi per gambar) + ringkasan konsol.
#
# Jalankan: python tools/eval_frame_level.py --conf 0.02
import argparse
import csv
from pathlib import Path

from PIL import Image
from ultralytics import YOLO

ROOT = Path(__file__).resolve().parents[1]
IMG_DIR = ROOT / "edge" / "test_images"
GT_PATH = ROOT / "ground_truth" / "ground_truth.csv"
OUT_PATH = ROOT / "logs" / "evaluation_frame_level.csv"
SUMMARY_PATH = ROOT / "logs" / "frame_level_eval_summary.csv"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--conf", type=float, default=0.02)
    ap.add_argument("--iou", type=float, default=0.5)
    ap.add_argument("--model", default=str(ROOT / "cloud" / "models" / "es-yolov8.pt"))
    args = ap.parse_args()

    gt = {}
    with GT_PATH.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            gt[row["frame"]] = {
                "organik": int(row.get("organik", 0) or 0) > 0,
                "non_organik": int(row.get("non_organik", 0) or 0) > 0,
            }

    model = YOLO(args.model)
    out_rows = []
    for frame in sorted(gt):
        img_path = IMG_DIR / frame
        if not img_path.exists():
            continue
        results = model(Image.open(img_path).convert("RGB"), verbose=False,
                        conf=args.conf, iou=args.iou)
        r = results[0]
        n_det = 0
        max_conf = 0.0
        for box in r.boxes:
            cls_name = r.names[int(box.cls[0])]
            conf = float(box.conf[0])
            out_rows.append({"frame": frame, "class_name": cls_name, "conf": round(conf, 4)})
            n_det += 1
            max_conf = max(max_conf, conf)
        g = gt[frame]
        # GT di repositori ini hanya kelas non_organik
        actual = g["non_organik"]
        pred = n_det > 0
        tp = int(pred and actual)
        fp = int(pred and not actual)
        fn = int(not pred and actual)
        print(f"{frame:>15}  gt={int(actual)}  n_det={n_det:>2}  max_conf={max_conf:.3f}  "
              f"TP={tp} FP={fp} FN={fn}")

    OUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUT_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["frame", "class_name", "conf"])
        w.writeheader()
        w.writerows(out_rows)

    # Ringkasan
    tp = fp = fn = 0
    for frame, g in gt.items():
        img_path = IMG_DIR / frame
        if not img_path.exists():
            continue
        actual = g["non_organik"]
        preds = [row for row in out_rows if row["frame"] == frame]
        pred = len(preds) > 0
        tp += int(pred and actual)
        fp += int(pred and not actual)
        fn += int(not pred and actual)
    tn = len(gt) - tp - fp - fn
    prec = tp / (tp + fp) if (tp + fp) else 0.0
    rec = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * prec * rec / (prec + rec) if (prec + rec) else 0.0
    print(f"\nconf={args.conf}  TP={tp} FP={fp} FN={fn} TN={tn}  "
          f"precision={prec:.4f} recall={rec:.4f} f1={f1:.4f}")
    print(f"Per-gambar disimpan: {OUT_PATH}")

    # Simpan ringkasan (append) agar make_report.py bisa memakainya.
    if SUMMARY_PATH.exists():
        with SUMMARY_PATH.open(newline="", encoding="utf-8") as f:
            rows = [r for r in csv.DictReader(f) if float(r["conf"]) != args.conf]
    else:
        rows = []
    rows.append({"conf": args.conf, "n_gt": len(gt), "tp": tp, "fp": fp,
                 "fn": fn, "tn": tn, "precision": round(prec, 4),
                 "recall": round(rec, 4), "f1": round(f1, 4)})
    rows.sort(key=lambda r: float(r["conf"]))
    with SUMMARY_PATH.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=["conf", "n_gt", "tp", "fp", "fn", "tn",
                                          "precision", "recall", "f1"])
        w.writeheader()
        w.writerows(rows)
    print(f"Ringkasan disimpan: {SUMMARY_PATH}")


if __name__ == "__main__":
    main()
