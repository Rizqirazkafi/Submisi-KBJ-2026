# tools/evaluator.py
# Evaluasi deteksi vs ground truth untuk tesis AITS-Edge.
#
# Input:
#   1. cloud/logs/detections_log.csv  -- deteksi per frame dari server /infer
#      (dibuat otomatis oleh metrics.log_detections)
#   2. ground_truth/ground_truth.csv  -- label manual per frame/gambar
#      kolom: frame,organik,non_organik,catatan
#
# Metode pencocokan (frame-level, 2 kelas):
#   frame dianggap "positif organik" bila organik_total > 0,
#   "positif non-organik" bila non_organik_total > 0.
#   precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = harmonik.
#   IoU bbox tidak dipakai pada tahap ini (evaluasi berbasis label frame).
#   SKIP (tidak terkirim, sent=0) dihitung sebagai FN bila GT positif,
#   sebagai TN bila GT negatif -- jadi penghematan bandwidth ada "harganya".
#
import argparse
import csv
from pathlib import Path


def load_detections(path: Path) -> dict:
    """{frame: {'organik': n, 'non_organik': n, 'conf': max_conf}}"""
    out = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            frame = row["frame"]
            conf = float(row.get("conf", 0.0) or 0.0)
            # klasifikasi organik vs non-organik mengikuti aturan server.py
            raw = str(row.get("class_name", "")).lower()
            if "organik" in raw and "non" not in raw and "anor" not in raw:
                organik = 1
                non_organik = 0
            else:
                organik = 0
                non_organik = 1
            d = out.setdefault(frame, {"organik": 0, "non_organik": 0, "conf": 0.0})
            d["organik"] += organik
            d["non_organik"] += non_organik
            d["conf"] = max(d["conf"], conf)
    return out


def load_ground_truth(path: Path) -> dict:
    """{frame: {'organik': bool, 'non_organik': bool}}"""
    out = {}
    with path.open(newline="", encoding="utf-8") as f:
        for row in csv.DictReader(f):
            out[row["frame"]] = {
                "organik": int(row.get("organik", 0) or 0) > 0,
                "non_organik": int(row.get("non_organik", 0) or 0) > 0,
            }
    return out


def score_class(det: dict, gt: dict, cls: str, sent_frames: set) -> dict:
    """
    Hitung TP/FP/FN/TN untuk satu kelas pada seluruh frame GT.
    det: hasil server; gt: ground truth; sent_frames: frame yang TERKIRIM
         (frame SKIP = tidak terdeteksi walau GT positif -> FN).
    """
    tp = fp = fn = tn = 0
    for frame, g in gt.items():
        pred = frame in sent_frames and det.get(frame, {}).get(cls, 0) > 0
        actual = g[cls]
        if pred and actual:
            tp += 1
        elif pred and not actual:
            fp += 1
        elif not pred and actual:
            fn += 1
        else:
            tn += 1

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = 2 * precision * recall / (precision + recall) if (precision + recall) else 0.0
    return {
        "kelas": cls, "n_gt": sum(1 for g in gt.values() if g[cls]),
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "precision": round(precision, 4), "recall": round(recall, 4),
        "f1": round(f1, 4),
    }


def evaluate(det_path: Path, gt_path: Path, rtt_path: Path = None) -> dict:
    det = load_detections(det_path)
    gt = load_ground_truth(gt_path)

    # sent_frames: frame yang benar-benar terkirim.
    # Jika log RTT edge tersedia, ambil dari kolom sent=1 (paling akurat: SKIP kena FN).
    sent_frames = None
    if rtt_path and Path(rtt_path).exists():
        sent_frames = set()
        with Path(rtt_path).open(newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                if str(row.get("sent", "1")) == "1":
                    # frame di edge CSV berformat basename; samakan kunci
                    sent_frames.add(row.get("frame_id", row.get("timestamp_utc")))
        # fallback: bila frame_id numerik dan det memakai nama file, gunakan det saja
        if sent_frames and list(det) and all(str(k).isdigit() for k in sent_frames):
            sent_frames = None

    if sent_frames is None:
        sent_frames = set(det.keys())

    det_only = {k: {"organik": v["organik"], "non_organik": v["non_organik"]}
                for k, v in det.items()}
    # normalisasi kunci: basename file (tanpa path)
    import os as _os
    det_norm = {_os.path.basename(str(k)): v for k, v in det_only.items()}
    gt_norm = {_os.path.basename(str(k)): v for k, v in gt.items()}

    result = {}
    for cls in ("organik", "non_organik"):
        result[cls] = score_class(det_norm, gt_norm, cls, sent_frames)
    return result


def main():
    ap = argparse.ArgumentParser(
        description="Evaluasi deteksi (cloud) vs ground truth (frame-level, 2 kelas)"
    )
    ap.add_argument("--detections", default="cloud/logs/detections_log.csv",
                    help="CSV deteksi dari server")
    ap.add_argument("--ground-truth", default="ground_truth/ground_truth.csv",
                    help="CSV ground truth manual")
    ap.add_argument("--rtt-log", default="",
                    help="Opsional: edge_rtt_log.csv untuk memperhitungkan SKIP sebagai FN")
    args = ap.parse_args()

    det_path = Path(args.detections)
    gt_path = Path(args.ground_truth)
    if not det_path.exists():
        raise SystemExit(f"File deteksi tidak ditemukan: {det_path}")
    if not gt_path.exists():
        raise SystemExit(f"File ground truth tidak ditemukan: {gt_path}")

    res = evaluate(det_path, gt_path, args.rtt_log or None)

    print("\n=== Evaluasi deteksi (frame-level) ===")
    hdr = f"{'kelas':<12}{'n_gt':>6}{'TP':>5}{'FP':>5}{'FN':>5}{'TN':>5}" \
          f"{'precision':>11}{'recall':>9}{'F1':>9}"
    print(hdr)
    print("-" * len(hdr))
    for cls, m in res.items():
        print(f"{m['kelas']:<12}{m['n_gt']:>6}{m['tp']:>5}{m['fp']:>5}"
              f"{m['fn']:>5}{m['tn']:>5}{m['precision']:>11.4f}"
              f"{m['recall']:>9.4f}{m['f1']:>9.4f}")

    macro_p = sum(m["precision"] for m in res.values()) / len(res)
    macro_r = sum(m["recall"] for m in res.values()) / len(res)
    macro_f1 = sum(m["f1"] for m in res.values()) / len(res)
    print(f"\nmacro-avg    precision={macro_p:.4f}  recall={macro_r:.4f}  F1={macro_f1:.4f}")

    # simpan ringkasan
    out = Path("logs/plots")
    out.mkdir(parents=True, exist_ok=True)
    out_csv = out / "evaluation_summary.csv"
    with out_csv.open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(next(iter(res.values())).keys()))
        w.writeheader()
        for m in res.values():
            w.writerow(m)
    print(f"Ringkasan disimpan: {out_csv}")


if __name__ == "__main__":
    main()

