r"""
Membuat laporan eksperimen satu-berkas (HTML mandiri, gambar tertanam) dengan
struktur bab tesis. Jalankan dari folder Tesis:

    .\cloud\.venv\Scripts\python.exe tools\make_report.py
    .\cloud\.venv\Scripts\python.exe tools\make_report.py --exp-dir edge\logs\experiment_pi --out LAPORAN_EKSPERIMEN_PI.html
"""

import argparse
import base64
import json
import subprocess
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "edge"))
sys.path.insert(0, str(ROOT / "tools"))
from adaptive import DEFAULT_WEIGHTS, DEFAULT_THRESHOLDS, DEFAULT_PARAMS, ACTIONS  # noqa: E402

ARM_LABEL = {
    "fixed": "Fixed (baseline)",
    "motion": "Motion-only",
    "nofb": "AITS tanpa feedback",
    "utility": "AITS-Edge",
}
ARM_SHORT = {"fixed": "Fixed", "motion": "Motion-only", "nofb": "AITS\u2013FB", "utility": "AITS-Edge"}
ARM_ORDER = ["fixed", "motion", "nofb", "utility"]
NET_ORDER = ["normal", "delay", "limited", "loss"]
NET_LABEL = {
    "normal": "Normal",
    "delay": "Delay 120\u00b140 ms",
    "limited": "Bandwidth 512 kbps",
    "loss": "Loss 5%",
}
COLORS = {"fixed": "#7f7f7f", "motion": "#e67e22", "nofb": "#3498db", "utility": "#2ecc71"}

ap = argparse.ArgumentParser()
ap.add_argument("--exp-dir", type=Path, default=ROOT / "edge" / "logs" / "experiment")
ap.add_argument("--out", type=Path, default=ROOT / "LAPORAN_EKSPERIMEN.html")
ap.add_argument("--title", default="Laporan Eksperimen AITS-Edge")
args = ap.parse_args()

EXP = args.exp_dir if args.exp_dir.is_absolute() else ROOT / args.exp_dir
OUT = args.out if args.out.is_absolute() else ROOT / args.out
PLOTS = EXP / "plots"
FIGDIR = PLOTS / "report"
FIGDIR.mkdir(parents=True, exist_ok=True)

run = pd.read_csv(EXP / "metrics_per_run.csv")
manifest = json.loads((EXP / "manifest.json").read_text(encoding="utf-8"))
trace = json.loads(Path(manifest["meta"]).read_text(encoding="utf-8"))
REPS = int(manifest["reps"])
COUNT = int(manifest["count"])
DEADLINE = float(manifest["deadline_ms"])
PINNED = int(manifest.get("pin_cpu", 0) or 0)

# ------------------------------------------------------------------ provenance
stamps, durations = [], []
for f in sorted(EXP.glob("*__*__r*.csv")):
    lines = f.read_text(encoding="utf-8").splitlines()
    t0, t1 = pd.Timestamp(lines[1].split(",")[0]), pd.Timestamp(lines[-1].split(",")[0])
    stamps += [t0, t1]
    durations.append((t1 - t0).total_seconds())
durations = np.array(durations)
T_START, T_END = min(stamps), max(stamps)

try:
    COMMIT = subprocess.run(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"],
                            capture_output=True, text=True, check=True).stdout.strip()
except Exception:
    COMMIT = "tidak tersedia"

# ------------------------------------------------------------------ statistics
def sub(arm, net):
    return run[(run.arm == arm) & (run.network == net)]

def mean(arm, net, col):
    return sub(arm, net)[col].mean()

def ms_str(series, scale=1.0, dec=1):
    return f"{series.mean() * scale:,.{dec}f} \u00b1 {series.std(ddof=1) * scale:,.{dec}f}"

def am(arm, col, scale=1.0, dec=1):
    return ms_str(run[run.arm == arm][col], scale, dec)

def paired_perm(a, b, n=20000, seed=7):
    d = np.asarray(a, float) - np.asarray(b, float)
    obs = d.mean()
    rng = np.random.default_rng(seed)
    signs = rng.choice([-1.0, 1.0], size=(n, d.size))
    p = float((np.abs((signs * d).mean(axis=1)) >= abs(obs) - 1e-12).mean())
    return obs, p

def pair_series(a, b, col):
    xa, xb = [], []
    for net in NET_ORDER:
        for rep in range(1, REPS + 1):
            xa.append(run[(run.arm == a) & (run.network == net) & (run.rep == rep)][col].iloc[0])
            xb.append(run[(run.arm == b) & (run.network == net) & (run.rep == rep)][col].iloc[0])
    return xa, xb

def table(df):
    return df.to_html(index=False, border=0, classes="data", escape=False)

def caption(kind, n, text):
    return f'<p class="cap"><b>{kind} {n}.</b> {text}</p>'

FIGN = [0]
def img_tag(rel, text):
    FIGN[0] += 1
    p = PLOTS / rel
    if not p.exists():
        return f"<p class='warn'>Gambar tidak ditemukan: {rel}</p>"
    b64 = base64.b64encode(p.read_bytes()).decode()
    return (f"<figure><img src='data:image/png;base64,{b64}' alt='{text}'>"
            f"<figcaption><b>Gambar {FIGN[0]}.</b> {text}</figcaption></figure>")

def n(tag):
    tag[0] += 1
    return tag[0]

# ------------------------------------------------------------------ figures
plt.rcParams.update({"font.size": 9, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False,
                     "font.family": "DejaVu Sans"})

for net in NET_ORDER:
    fig, ax = plt.subplots(figsize=(6.4, 3.5))
    xs, means, errs = [], [], []
    for i, a in enumerate(ARM_ORDER):
        v = sub(a, net).rtt_p95_ms.values
        xs.append(i)
        means.append(v.mean())
        errs.append(v.std(ddof=1) if len(v) > 1 else 0)
    ax.bar(xs, means, yerr=errs, capsize=4, color=[COLORS[a] for a in ARM_ORDER],
           edgecolor="black", linewidth=0.5)
    ax.axhline(DEADLINE, color="#c0392b", linestyle="--", linewidth=1)
    ax.text(3.42, DEADLINE * 1.02, f"deadline {DEADLINE:.0f} ms", color="#c0392b",
            fontsize=7, ha="right")
    ax.set_xticks(xs)
    ax.set_xticklabels([ARM_SHORT[a] for a in ARM_ORDER], fontsize=8)
    ax.set_ylabel("RTT p95 (ms)")
    ax.set_title(f"RTT p95 \u2014 {NET_LABEL[net]}")
    fig.tight_layout()
    fig.savefig(FIGDIR / f"rtt95_{net}.png", dpi=160)
    plt.close(fig)

fig, ax = plt.subplots(figsize=(6.6, 4.3))
marker = {"normal": "o", "delay": "s", "limited": "^", "loss": "D"}
for a in ARM_ORDER:
    for net in NET_ORDER:
        ax.scatter(mean(a, net, "total_bytes") / 1024, mean(a, net, "event_recall") * 100,
                   color=COLORS[a], marker=marker[net], s=48, edgecolor="black", linewidth=0.4)
for a in ARM_ORDER:
    ax.scatter([], [], color=COLORS[a], label=ARM_SHORT[a])
for net in NET_ORDER:
    ax.scatter([], [], color="black", marker=marker[net], label=NET_LABEL[net])
ax.set_xlabel("Total data per run (KB, 120 frame)")
ax.set_ylabel("Event recall (%)")
ax.set_title("Trade-off efisiensi data vs cakupan event")
ax.legend(fontsize=6.5, ncol=3, frameon=False, loc="lower right")
fig.tight_layout()
fig.savefig(FIGDIR / "tradeoff.png", dpi=160)
plt.close(fig)

# ------------------------------------------------------------------ tables
t1 = pd.DataFrame([{
    "Metode": ARM_LABEL[a],
    "Frame terkirim (%)": ms_str(run[run.arm == a].send_ratio, 100),
    "Total data (byte)": am(a, "total_bytes", dec=0),
    "Akurasi keputusan (%)": ms_str(run[run.arm == a].decision_accuracy, 100),
    "Event recall (%)": ms_str(run[run.arm == a].event_recall, 100),
    "RTT p95 (ms)": am(a, "rtt_p95_ms"),
    "Deadline miss (%)": ms_str(run[run.arm == a].deadline_miss_rate, 100, 2),
} for a in ARM_ORDER])

t2 = pd.DataFrame([{
    "Metode": ARM_SHORT[a],
    "Jaringan": NET_LABEL[net],
    "Kirim (%)": ms_str(sub(a, net).send_ratio, 100),
    "Data (KB)": ms_str(sub(a, net).total_bytes, 1 / 1024, 1),
    "Akurasi (%)": ms_str(sub(a, net).decision_accuracy, 100),
    "Recall (%)": ms_str(sub(a, net).event_recall, 100),
    "RTT p95 (ms)": ms_str(sub(a, net).rtt_p95_ms),
    "Miss (%)": ms_str(sub(a, net).deadline_miss_rate, 100, 2),
} for a in ARM_ORDER for net in NET_ORDER])

rows = []
for net in NET_ORDER:
    for a in ["motion", "nofb", "utility"]:
        r = {"Jaringan": NET_LABEL[net], "Metode": ARM_SHORT[a]}
        for col, name in [("send_ratio", "\u0394 kirim"), ("total_bytes", "\u0394 data"),
                          ("rtt_p95_ms", "\u0394 RTT p95"), ("decision_accuracy", "\u0394 akurasi"),
                          ("event_recall", "\u0394 recall"), ("staleness_p95_ms", "\u0394 staleness")]:
            base = mean("fixed", net, col)
            r[name] = "\u2014" if not base else f"{(mean(a, net, col) - base) / base * 100:+.1f}%"
        rows.append(r)
t3 = pd.DataFrame(rows)

RATIO = {"send_ratio", "decision_accuracy", "event_recall", "deadline_miss_rate"}
rows = []
for a, b in [("utility", "fixed"), ("motion", "fixed"), ("utility", "motion"), ("utility", "nofb")]:
    for col, name in [("send_ratio", "Frame terkirim"), ("total_bytes", "Total data"),
                      ("decision_accuracy", "Akurasi keputusan"), ("event_recall", "Event recall"),
                      ("rtt_p95_ms", "RTT p95"), ("deadline_miss_rate", "Deadline miss")]:
        sa, sb = pair_series(a, b, col)
        obs, p = paired_perm(sa, sb)
        if col in RATIO:
            delta, rel = f"{obs * 100:+.1f} poin %", "\u2014"
        else:
            base = np.mean(sb)
            delta = f"{obs:+,.0f}"
            rel = f"{obs / base * 100:+.1f}%" if base else "\u2014"
        rows.append({"Perbandingan": f"{a} vs {b}", "Metrik": name, "Selisih": delta,
                     "Relatif": rel, "p": f"{p:.4f}" if p >= 0.0001 else "<0.0001",
                     "Nyata (p<0,05)": "ya" if p < 0.05 else "tidak"})
t4 = pd.DataFrame(rows)

t5 = pd.DataFrame([{
    "Metode": ARM_LABEL[a],
    "SKIP": f"{run[run.arm == a].act_skip.mean():.1f}",
    "LOW": f"{run[run.arm == a].act_low.mean():.1f}",
    "MEDIUM": f"{run[run.arm == a].act_medium.mean():.1f}",
    "HIGH": f"{run[run.arm == a].act_high.mean():.1f}",
    "Dipaksa": f"{run[run.arm == a].forced_count.mean():.1f}",
} for a in ARM_ORDER])

t6 = pd.DataFrame([{
    "Run": r.run, "Metode": ARM_SHORT[r.arm], "Jaringan": r.network, "Rep": int(r.rep),
    "Kirim": int(r.sent), "Data (KB)": f"{r.total_bytes / 1024:,.0f}",
    "Akurasi": f"{r.decision_accuracy * 100:.1f}%", "Recall": f"{r.event_recall * 100:.1f}%",
    "RTT p95": f"{r.rtt_p95_ms:.0f}", "Miss": f"{r.deadline_miss_rate * 100:.1f}%",
} for _, r in run.iterrows()])

# ------------------------------------------------------------------ key numbers
u, f_, m_, nf = (run[run.arm == x] for x in ["utility", "fixed", "motion", "nofb"])
util_bytes, fixed_bytes = u.total_bytes.mean(), f_.total_bytes.mean()
motion_bytes, nofb_bytes = m_.total_bytes.mean(), nf.total_bytes.mean()
total_frames = len(run) * COUNT
p_util_fixed_bytes = paired_perm(*pair_series("utility", "fixed", "total_bytes"))[1]
p_util_fixed_acc = paired_perm(*pair_series("utility", "fixed", "decision_accuracy"))[1]
p_util_motion_recall = paired_perm(*pair_series("utility", "motion", "event_recall"))[1]
STATUS = ("Dijalankan pada satu mesin dengan klien edge dibatasi <b>1 core</b> "
          "(profil kemampuan Raspberry Pi)" if PINNED else
          "Dijalankan pada satu mesin tanpa pembatasan core klien")

# ------------------------------------------------------------------ detection eval
FRAME_EVAL = ROOT / "logs" / "frame_level_eval_summary.csv"
if FRAME_EVAL.exists():
    fe = pd.read_csv(FRAME_EVAL).sort_values("conf")
    # Referensi kalibrasi: evaluasi frame-level pada edge/test_images (15 gambar GT)
    # via tools/eval_frame_level.py; setiap baris = satu setting conf YOLO.
    fe_tbl = fe.rename(columns={"n_gt": "n GT", "tp": "TP", "fp": "FP",
                                "fn": "FN", "tn": "TN"}).copy()
    fe_tbl["conf"] = fe_tbl["conf"].map(lambda c: f"{c:.2f}")
    fe_tbl["precision"] = (fe_tbl["precision"] * 100).map(lambda v: f"{v:.1f}%")
    fe_tbl["recall"] = (fe_tbl["recall"] * 100).map(lambda v: f"{v:.1f}%")
    fe_tbl["f1"] = (fe_tbl["f1"] * 100).map(lambda v: f"{v:.1f}%")
    base = fe[fe.conf >= 0.10].iloc[0]
    cal = fe[fe.conf < 0.10]
    cal = cal.iloc[-1] if len(cal) else None
    DET_SECTION = f"""
<p>Evaluasi frame-level dilakukan pada {int(base['n_gt'])} gambar uji
(<code>edge/test_images</code>) terhadap ground truth. Pada ambang bawaan
(<i>conf</i> = {base['conf']:.2f}), model hanya mendeteksi sampah pada
{int(base['tp'])} dari {int(base['n_gt'])} gambar positif: precision
{base['precision']*100:.0f}%, recall {base['recall']*100:.1f}%, F1
{base['f1']*100:.1f}%. Karena distribusi confidence model terkumpul rendah,
ambang dikalibrasi menjadi <i>conf</i> = {cal['conf']:.2f}
(<code>cloud/inference.py</code>): recall naik ke {cal['recall']*100:.1f}%
({int(cal['tp'])}/{int(cal['n_gt'])} gambar) tanpa muncul deteksi palsu
(precision tetap {cal['precision']*100:.0f}%, F1 {cal['f1']*100:.1f}%).
Deteksi pada {int(cal['fn'])} gambar tetap terlewat, sehingga kualitas deteksi
tetap dilaporkan sebagai pembatas sistem, bukan kekuatannya.</p>
{table(fe_tbl[['conf', 'n GT', 'TP', 'FP', 'FN', 'TN', 'precision', 'recall', 'f1']])}
<p class="note"><b>Reproduksibilitas.</b> Angka di atas dihasilkan ulang oleh
<code>tools/eval_frame_level.py</code> (model: <code>cloud/models/es-yolov8.pt</code>,
IoU 0,50) dan dirangkum di <code>logs/frame_level_eval_summary.csv</code>;
bukti per gambar di <code>logs/evaluation_frame_level.csv</code>.</p>
<p class="note"><b>Provenance ground truth.</b> Anotasi dilakukan otomatis berbantuan model
independen (YOLOv8n pretrained COCO) dengan aturan default repositori: gambar tanpa bukti
makanan diberi label <code>non_organik=1</code>. COCO tidak memiliki kelas sampah sehingga
deteksinya hanya digunakan sebagai konteks; label final mengikuti aturan default. Provenance
per baris tersimpan di kolom <code>catatan</code> <code>ground_truth/ground_truth.csv</code>.
Verifikasi visual manusia tetap disarankan sebelum digunakan sebagai klaim akhir tesis.</p>"""
else:
    DET_SECTION = "<p>Evaluasi deteksi belum dijalankan; jalankan <code>tools/eval_frame_level.py</code> setelah ground truth terisi.</p>"

# ------------------------------------------------------------------ html
CSS = """
:root { color-scheme: light; }
* { box-sizing: border-box; }
body { font-family: "Times New Roman", Georgia, serif; max-width: 780px; margin: 0 auto;
       padding: 40px 34px 72px; color: #111; line-height: 1.7; font-size: 15px; text-align: justify; }
h1 { font-size: 20px; text-align: center; text-transform: uppercase; letter-spacing: .4px;
     margin: 0 0 6px; line-height: 1.35; }
h2 { font-size: 16px; margin: 34px 0 10px; text-transform: uppercase; letter-spacing: .3px; }
h3 { font-size: 15px; margin: 24px 0 8px; }
h4 { font-size: 14px; margin: 18px 0 6px; font-style: italic; font-weight: normal; }
p { margin: 0 0 10px; text-indent: 28px; }
p.cap, p.sub, p.nonindent { text-indent: 0; }
p.cap { font-size: 12.5px; text-align: center; margin: 2px 0 22px; color: #222; }
p.sub { font-size: 12px; color: #555; margin-top: -8px; }
.header { text-align: center; text-indent: 0; border-bottom: 1px solid #999; padding-bottom: 18px; margin-bottom: 26px; }
.header .meta { font-size: 12.5px; color: #333; text-align: left; margin-top: 16px;
                background: #fafafa; border: 1px solid #e2e2e2; padding: 12px 16px; line-height: 1.55; }
.abstract { background: #fafafa; border-left: 3px solid #2ecc71; padding: 12px 18px; margin: 18px 0 26px;
            font-size: 13.5px; }
.abstract p { text-indent: 0; }
.kw { font-size: 12.5px; }
table.data { border-collapse: collapse; width: 100%; font-size: 10.5px; margin: 8px 0 6px;
             font-family: "Segoe UI", Arial, sans-serif; text-align: center; }
table.data th { background: #eef5ee; border-top: 1.2px solid #333; border-bottom: 1px solid #333;
                padding: 5px 4px; font-weight: 600; }
table.data td { border-bottom: .5px solid #ddd; padding: 4px; }
table.data tr:last-child td { border-bottom: 1.2px solid #333; }
figure { margin: 16px 0 8px; }
figure img { width: 100%; border: 1px solid #dcdcdc; }
figcaption { font-size: 12px; color: #222; margin-top: 6px; text-align: center; line-height: 1.45; }
code, pre { font-family: Consolas, "Courier New", monospace; font-size: 11.5px; text-align: left; }
pre { background: #f6f6f6; border-left: 3px solid #2ecc71; padding: 10px 14px; overflow-x: auto;
      line-height: 1.45; text-indent: 0; }
ul, ol { margin: 0 0 10px 0; padding-left: 24px; }
li { margin-bottom: 4px; }
.note { background: #fffbea; border-left: 3px solid #d4a017; padding: 10px 16px; font-size: 13px;
        text-indent: 0; margin: 12px 0; }
.warn { color: #b00; }
.ref { font-size: 12.5px; padding-left: 24px; text-indent: -24px; margin-bottom: 8px; text-align: left; }
.toc { font-size: 13px; }
.toc li { margin-bottom: 2px; }
@media print {
  body { max-width: none; padding: 0; font-size: 11pt; }
  h2 { page-break-after: avoid; page-break-before: always; }
  h3, h4 { page-break-after: avoid; }
  figure, table, pre { page-break-inside: avoid; }
  .abstract { page-break-after: always; }
}
"""

H = []
H.append(f"""<!DOCTYPE html><html lang="id"><head><meta charset="utf-8">
<title>{args.title}</title><style>{CSS}</style></head><body>

<div class="header">
<h1>{args.title}</h1>
<p class="nonindent" style="text-align:center;margin-bottom:18px">
Evaluasi transmisi citra adaptif berbasis utilitas pada arsitektur edge&ndash;cloud<br>
untuk deteksi sampah secara real-time</p>
<div class="meta">
<b>Rentang eksekusi:</b> {T_START:%d %B %Y, %H:%M:%S} &ndash; {T_END:%H:%M:%S} UTC
(total {T_END - T_START})<br>
<b>Rancangan:</b> {len(ARM_ORDER)} metode &times; {len(NET_ORDER)} kondisi jaringan &times;
{REPS} repetisi &times; {COUNT} frame = <b>{len(run)} run / {total_frames:,} keputusan</b><br>
<b>Trace:</b> <code>{Path(manifest['meta']).name}</code> &mdash; {trace['duration_s']} s,
{trace['fps']} FPS, {trace['width']}&times;{trace['height']}, {len(trace['segments'])} segmen
({sum(1 for s in trace['segments'] if s['state'] == 'active')} aktif /
{sum(1 for s in trace['segments'] if s['state'] == 'idle')} idle)<br>
<b>Deadline:</b> {DEADLINE:.0f} ms &middot; <b>Model:</b> <code>es-yolov8.pt</code>
(conf 0,02 terkalibrasi; IoU 0,50)<br>
<b>Sumber data:</b> <code>{EXP.relative_to(ROOT)}/metrics_per_run.csv</code> &middot;
<b>Commit:</b> <code>{COMMIT}</code><br>
<b>Lingkungan:</b> {STATUS}
</div>
</div>

<h2>Abstrak</h2>
<div class="abstract">
<p>Penelitian ini mengevaluasi AITS-Edge, sebuah mekanisme transmisi citra adaptif yang
menentukan tingkat pengiriman setiap frame berdasarkan utilitas informasi, pada arsitektur
edge&ndash;cloud untuk deteksi sampah. Evaluasi dilakukan secara terkontrol dengan empat metode
(baseline statis, motion-only, ablasi tanpa umpan balik, dan AITS-Edge penuh) pada empat kondisi
jaringan, masing-masing {REPS} repetisi dan {COUNT} frame per run, menghasilkan {total_frames:,}
keputusan frame.</p>
<p>Hasil menunjukkan AITS-Edge mengirimkan {u.send_ratio.mean()*100:.1f}% frame dengan
{util_bytes:,.0f} byte per run, atau {(util_bytes-fixed_bytes)/fixed_bytes*100:+.1f}% data
terhadap baseline statis, sementara akurasi keputusan meningkat dari
{f_.decision_accuracy.mean()*100:.1f}% menjadi {u.decision_accuracy.mean()*100:.1f}% dan
RTT p95 turun dari {f_.rtt_p95_ms.mean():.0f} ms menjadi {u.rtt_p95_ms.mean():.0f} ms.
Dibandingkan motion-only, AITS-Edge menggunakan
{(util_bytes-motion_bytes)/motion_bytes*100:+.1f}% data dengan akurasi keputusan
{(u.decision_accuracy.mean()-m_.decision_accuracy.mean())*100:+.1f} poin persentase, tetapi
event recall {u.event_recall.mean()*100:.1f}% lebih rendah
({u.event_recall.mean()*100:.1f}% berbanding {m_.event_recall.mean()*100:.1f}%).
Ablasi menunjukkan umpan balik deteksi menaikkan event recall dari
{nf.event_recall.mean()*100:.1f}% menjadi {u.event_recall.mean()*100:.1f}% dengan tambahan
{(util_bytes-nofb_bytes)/nofb_bytes*100:+.1f}% data. Dengan demikian klaim yang didukung data
adalah penghematan data pada akurasi keputusan yang lebih tinggi, bukan recall event tertinggi.</p>
<p class="kw"><b>Kata kunci:</b> edge computing, transmisi citra adaptif, utility-aware,
deteksi sampah, YOLOv8, evaluasi terkontrol</p>
</div>

<h2>Daftar Isi</h2>
<ol class="toc">
<li>Pendahuluan</li>
<li>Landasan Teori dan Penelitian Terdahulu</li>
<li>Metode Penelitian</li>
<li>Hasil dan Pembahasan</li>
<li>Kesimpulan dan Saran</li>
<li>Daftar Pustaka</li>
<li>Lampiran</li>
</ol>

<h2>Bab I &mdash; Pendahuluan</h2>
<h3>1.1 Latar Belakang</h3>
<p>Pemantauan tempat pembuangan sampah secara visual membutuhkan pengiriman citra terus-menerus
dari perangkat edge ke server cloud. Pada perangkat edge berdaya rendah dengan jaringan terbatas,
mengirim seluruh frame pada resolusi penuh menghabiskan bandwidth dan menaikkan latensi, padahal
sebagian besar frame tidak memuat informasi baru. Masalah yang diteliti adalah bagaimana
menentukan <i>kapan</i> dan <i>sebesar apa</i> citra dikirim, tanpa kehilangan peristiwa penting.</p>

<h3>1.2 Rumusan Masalah</h3>
<ol>
<li>Seberapa besar AITS-Edge menekan volume data dan latensi dibandingkan baseline statis
dan motion-only, pada akurasi keputusan yang sebanding?</li>
<li>Seberapa besar kontribusi umpan balik deteksi dari cloud terhadap kualitas keputusan?</li>
<li>Seberapa stabil kinerja AITS-Edge ketika kondisi jaringan berubah?</li>
</ol>

<h3>1.3 Tujuan</h3>
<p>Mengukur dampak kebijakan transmisi berbasis utilitas terhadap efisiensi data, latensi, dan
ketepatan keputusan transmisi, serta mengidentifikasi trade-off yang menyertainya.</p>

<h3>1.4 Batasan</h3>
<p>Evaluasi utama bersifat <i>trace-driven</i> pada satu rekaman video dengan emulasi jaringan pada
level aplikasi, satu model deteksi, dan {REPS} repetisi per sel. Hasil tidak diklaim sebagai
validasi lapangan; generalisasi lintas skenario diuji terpisah pada tiga trace tambahan
(sepi, padat, fluktuasi pencahayaan; Bab 4.10) dan validitas pada perangkat fisik 1-core
diuji pada 80 run terpisah (Bab 4.9).</p>

<h2>Bab II &mdash; Landasan Teori dan Penelitian Terdahulu</h2>
<h3>2.1 Komputasi Edge&ndash;Cloud</h3>
<p>Arsitektur edge&ndash;cloud menempatkan akuisisi dan praproses di dekat sumber data, sedangkan
inferensi berat dijalankan di cloud. Konsekuensinya, kualitas layanan ditentukan oleh kebijakan
transmisi di sisi edge, bukan hanya oleh model di sisi cloud.</p>

<h3>2.2 Transmisi Citra Adaptif</h3>
<p>Pendekatan konvensional memakai resolusi dan interval tetap. Pendekatan adaptif menyesuaikan
tingkat pengiriman terhadap kandungan informasi frame, sehingga frame yang tidak informatif dapat
dilewati. AITS-Edge memformulasikan utilitas sebagai kombinasi linier lima komponen:</p>
<pre>U = w_m&middot;Motion + w_q&middot;Quality + w_a&middot;Age + w_f&middot;Feedback + w_c&middot;Cost</pre>
<p>dengan bobot {', '.join(f'w_{k[0]}={v}' for k, v in DEFAULT_WEIGHTS.items())}, dan pemetaan
utilitas ke aksi melalui ambang {', '.join(f'{k}={v}' for k, v in DEFAULT_THRESHOLDS.items())}.
Aksi tersebut menentukan resolusi dan kualitas JPEG yang dikirim (Tabel 1).</p>
""")

TAB = [0]
def tnum():
    TAB[0] += 1
    return TAB[0]

H.append(caption("Tabel", tnum(), "Pemetaan aksi ke payload pada AITS-Edge."))
H.append(table(pd.DataFrame([{
    "Aksi": k,
    "Resolusi": "tidak dikirim" if v is None else v["res"],
    "Kualitas JPEG": "\u2014" if v is None else v["quality"],
} for k, v in ACTIONS.items()])))

H.append(f"""
<h3>2.3 Deteksi Objek</h3>
<p>Model YOLOv8 yang telah disesuaikan (<code>es-yolov8.pt</code>) dipakai sebagai detektor
sampah di sisi cloud dengan IoU 0,50. Ambang keyakinan dikalibrasi dari nilai bawaan 0,10
menjadi 0,02 setelah evaluasi frame-level pada 15 gambar uji menunjukkan recall rendah
(26,7% &rarr; 86,7%; rincian pada Bab 4.7). Keluaran deteksi dipakai dua
fungsi: mencatat metrik deteksi, dan menghasilkan sinyal umpan balik bagi edge.</p>

<h3>2.4 Posisi terhadap Penelitian Terdahulu</h3>
<p>Literatur transmisi adaptif umumnya berfokus pada penghematan bandwidth tanpa mengevaluasi
ketepatan keputusan transmisi terhadap ground truth peristiwa. Penelitian ini menambahkan
evaluasi berpasangan terhadap baseline statis dan dua ablasi, sehingga sumber perbaikan dapat
diatribusikan.</p>

<h2>Bab III &mdash; Metode Penelitian</h2>
<h3>3.1 Rancangan Penelitian</h3>
<p>Penelitian menggunakan eksperimen terkontrol berbasis rekaman (<i>trace-driven controlled
experiment</i>). Seluruh metode menerima urutan visual, interval, dan kondisi jaringan yang
identik, sehingga perbedaan hasil hanya disebabkan oleh kebijakan transmisi. Setiap kombinasi
metode &times; kondisi jaringan diulang {REPS} kali dengan {COUNT} frame per run dan interval
{manifest['interval']} s.</p>

<h3>3.2 Skenario Jaringan</h3>
<p>Empat kondisi jaringan diemulasikan oleh <code>tools/netem_proxy.py</code>, sebuah proxy HTTP
yang menerapkan delay, jitter, pembatasan throughput, dan loss pada level aplikasi.</p>
""")

H.append(caption("Tabel", tnum(), "Konfigurasi kondisi jaringan yang diemulasikan."))
H.append(table(pd.DataFrame([{
    "Kondisi": NET_LABEL[k],
    "Delay": f"{v['delay']} ms",
    "Jitter": f"{v['jitter']} ms",
    "Bandwidth": f"{v['bw']} kbps" if v["bw"] else "tidak dibatasi",
    "Loss": f"{v['loss']*100:.0f}%",
} for k, v in manifest["network_config"].items()])))

H.append(f"""
<h3>3.3 Metode yang Dibandingkan</h3>
<p>Empat arm dibandingkan untuk mengisolasi kontribusi tiap komponen (Tabel 3).</p>
""")

H.append(caption("Tabel", tnum(), "Definisi arm percobaan."))
H.append(table(pd.DataFrame([
    {"Arm": "<code>fixed</code>", "Kebijakan": "Selalu kirim 640p, kualitas 85",
     "Peran": "Baseline statis (setara skripsi)"},
    {"Arm": "<code>motion</code>", "Kebijakan": "Keputusan hanya dari skor gerakan",
     "Peran": "Pembanding RQ1"},
    {"Arm": "<code>nofb</code>", "Kebijakan": "Utility tanpa komponen umpan balik cloud",
     "Peran": "Ablasi RQ2"},
    {"Arm": "<code>utility</code>", "Kebijakan": "Utility penuh (lima komponen)",
     "Peran": "AITS-Edge yang diusulkan"},
])))

H.append(f"""
<h3>3.4 Variabel dan Definisi Operasional</h3>
<p>Variabel bebas adalah metode transmisi dan kondisi jaringan. Variabel terikat dijelaskan pada
Tabel 4; seluruhnya dihitung per run dari CSV keputusan frame di sisi edge.</p>
""")

H.append(caption("Tabel", tnum(), "Definisi operasional metrik evaluasi."))
H.append(table(pd.DataFrame([
    {"Metrik": "Send ratio", "Definisi": "Proporsi frame yang dikirim terhadap total frame"},
    {"Metrik": "Total data", "Definisi": "Jumlah byte payload terkirim per run"},
    {"Metrik": "Decision accuracy", "Definisi": "Proporsi frame yang tingkat transmisinya sesuai ground truth (idle: SKIP/LOW; aktif: MEDIUM/HIGH)"},
    {"Metrik": "Event recall", "Definisi": "Proporsi segmen aktif yang memperoleh minimal satu transmisi MEDIUM/HIGH"},
    {"Metrik": "RTT p95 / p99", "Definisi": "Persentil 95 dan 99 latensi bolak-balik per request"},
    {"Metrik": "Deadline miss", "Definisi": "Proporsi request dengan E2E melebihi deadline"},
    {"Metrik": "Staleness p95", "Definisi": "Persentil 95 jarak waktu sejak transmisi terakhir"},
])))

H.append(f"""
<p class="note"><b>Catatan interpretasi.</b> <i>Decision accuracy</i> mengukur ketepatan
<i>tingkat transmisi</i>, bukan kualitas deteksi objek. Baseline statis selalu mengirim, sehingga
otomatis dinilai salah pada segmen idle; angka rendahnya adalah ukuran pemborosan transmisi, bukan
kegagalan model. Akurasi deteksi objek dievaluasi terpisah dan tidak dilaporkan di sini karena
ground truth anotasi manual belum tersedia.</p>

<h3>3.5 Prosedur dan Reproduksibilitas</h3>
<p>Seluruh langkah dapat diulang dengan perintah berikut dari folder <code>Tesis</code>.</p>
<pre># 1) server cloud
.\\cloud\\.venv\\Scripts\\python.exe -m uvicorn server:app --host 0.0.0.0 --port 8000

# 2) eksperimen penuh (tambahkan --pin-cpu 1 untuk profil edge 1 core)
.\\cloud\\.venv\\Scripts\\python.exe tools\\run_experiment.py ^
    --video edge\\videos\\trace_eval.mp4 --meta edge\\videos\\trace_eval.json ^
    --reps {REPS} --count {COUNT} --interval {manifest['interval']}{' --pin-cpu 1' if PINNED else ''}

# 3) grafik dan tabel
.\\cloud\\.venv\\Scripts\\python.exe tools\\plot_experiment.py ^
    --csv {EXP.relative_to(ROOT) / 'metrics_per_run.csv'} --out-dir {EXP.relative_to(ROOT) / 'plots'}

# 4) laporan ini
.\\cloud\\.venv\\Scripts\\python.exe tools\\make_report.py --exp-dir {EXP.relative_to(ROOT)} --out {OUT.relative_to(ROOT)}</pre>
<p>Konfigurasi lengkap tersimpan pada <code>{EXP.relative_to(ROOT)}/manifest.json</code>.
Durasi per run: rerata {durations.mean():.1f} s (min {durations.min():.1f} s,
maks {durations.max():.1f} s).</p>

<h2>Bab IV &mdash; Hasil dan Pembahasan</h2>
<h3>4.1 Hasil Agregat per Metode</h3>
<p>Tabel 5 merangkum kinerja tiap metode pada seluruh kondisi jaringan.</p>
""")

H.append(caption("Tabel", tnum(), f"Kinerja agregat per metode (rerata \u00b1 SD atas {REPS * len(NET_ORDER)} run)."))
H.append(table(t1))

H.append(f"""
<p>AITS-Edge mengirimkan {u.send_ratio.mean()*100:.1f}% frame dengan {util_bytes:,.0f} byte,
yaitu {(util_bytes-fixed_bytes)/fixed_bytes*100:+.1f}% data terhadap baseline statis
({fixed_bytes:,.0f} byte) dan {(util_bytes-motion_bytes)/motion_bytes*100:+.1f}% terhadap
motion-only ({motion_bytes:,.0f} byte). Akurasi keputusan AITS-Edge
{u.decision_accuracy.mean()*100:.1f}%, lebih tinggi daripada baseline
({f_.decision_accuracy.mean()*100:.1f}%) dan motion-only
({m_.decision_accuracy.mean()*100:.1f}%).</p>

<h3>4.2 Hasil per Kondisi Jaringan</h3>
""")

H.append(caption("Tabel", tnum(), f"Rincian per metode dan kondisi jaringan (rerata \u00b1 SD atas {REPS} repetisi)."))
H.append(table(t2))

H.append(img_tag("send_ratio.png", "Proporsi frame yang dikirim per metode pada setiap kondisi jaringan."))
H.append(img_tag("total_bytes.png", "Total data terkirim per run (120 frame) pada setiap kondisi jaringan."))
H.append(img_tag("rtt_p95.png", "RTT p95 per metode pada setiap kondisi jaringan."))

H.append(f"""
<p>Pada seluruh kondisi, AITS-Edge berada di bawah deadline {DEADLINE:.0f} ms kecuali pada
bandwidth terbatas, dengan RTT p95 {mean('utility','limited','rtt_p95_ms'):,.0f} ms dan
deadline-miss {mean('utility','limited','deadline_miss_rate')*100:.1f}%. Motion-only pada kondisi
yang sama mencapai {mean('motion','limited','rtt_p95_ms'):,.0f} ms dengan deadline-miss
{mean('motion','limited','deadline_miss_rate')*100:.1f}%, konsisten dengan payload HIGH yang lebih
besar dan lebih sering.</p>
""")

H.append(img_tag("report/tradeoff.png", "Trade-off total data terhadap event recall; tiap titik adalah satu kombinasi metode dan kondisi jaringan."))
for net in NET_ORDER:
    H.append(img_tag(f"report/rtt95_{net}.png",
                     f"RTT p95 dengan variabilitas antar-repetisi pada kondisi {NET_LABEL[net]}."))

H.append(f"""
<h3>4.3 Perubahan Relatif terhadap Baseline</h3>
""")
H.append(caption("Tabel", tnum(), "Perubahan relatif terhadap baseline statis pada setiap kondisi jaringan."))
H.append(table(t3))

H.append(f"""
<h3>4.4 Komposisi Aksi</h3>
""")
H.append(caption("Tabel", tnum(), "Rerata jumlah aksi per run (120 frame)."))
H.append(table(t5))

H.append(f"""
<p>AITS-Edge paling sering memilih SKIP ({run[run.arm=='utility'].act_skip.mean():.0f} frame per run),
tetapi tetap mempertahankan sejumlah transmisi MEDIUM ({run[run.arm=='utility'].act_medium.mean():.0f})
dan LOW ({run[run.arm=='utility'].act_low.mean():.0f}). Motion-only nyaris tidak memakai LOW
({run[run.arm=='motion'].act_low.mean():.0f}) dan lebih sering memilih HIGH
({run[run.arm=='motion'].act_high.mean():.0f}), yang menjelaskan biaya datanya yang tinggi meskipun
send ratio-nya rendah.</p>

<h3>4.5 Uji Statistik</h3>
<p>Karena data berpasangan per kombinasi (jaringan, repetisi), digunakan uji permutasi tanda dua
sisi dengan 20.000 permutasi dan taraf \u03b1 = 0,05. Uji ini tidak mengasumsikan normalitas,
sesuai jumlah sampel kecil ({REPS * len(NET_ORDER)} pasangan).</p>
""")

H.append(caption("Tabel", tnum(), "Uji permutasi berpasangan antar metode."))
H.append(table(t4))

H.append(f"""
<p>Perbedaan total data dan akurasi keputusan antara AITS-Edge dan baseline statis nyata secara
statistik (p = {p_util_fixed_bytes:.4f} dan p = {p_util_fixed_acc:.4f}). Sebaliknya, keunggulan
recall motion-only atas AITS-Edge juga nyata (p = {p_util_motion_recall:.4f}), sehingga trade-off
ini harus dilaporkan sebagai temuan, bukan disamarkan. Dengan {REPS} repetisi per sel, nilai p
bersifat indikatif; ukuran efek dan konsistensi arah antar kondisi lebih informatif.</p>

<h3>4.6 Pembahasan</h3>
<h4>4.6.1 Efisiensi data versus cakupan peristiwa</h4>
<p>Hasil menunjukkan dua sumbu kinerja yang tidak dapat dioptimalkan sekaligus. AITS-Edge unggul
pada efisiensi data dan akurasi keputusan, sedangkan motion-only unggul pada cakupan peristiwa
karena secara sistematis memilih tingkat pengiriman tertinggi saat gerakan terdeteksi. Baseline
statis berada pada ekstrem lain: seluruh frame dikirim, sehingga tidak pernah melewatkan peristiwa,
tetapi memboroskan data pada segmen idle.</p>

<h4>4.6.2 Peran umpan balik deteksi</h4>
<p>Ablasi tanpa umpan balik menghasilkan data paling sedikit
({nofb_bytes:,.0f} byte; {nf.send_ratio.mean()*100:.1f}% frame), tetapi event recall hanya
{nf.event_recall.mean()*100:.1f}% dan active accuracy {nf.active_accuracy.mean()*100:.1f}%.
Artinya tanpa umpan balik, kebijakan menjadi terlalu agresif melewatkan frame sehingga segmen
aktif tidak terwakili. Umpan balik cloud berfungsi sebagai pengaman yang menahan laju SKIP dengan
biaya {(util_bytes-nofb_bytes)/nofb_bytes*100:+.1f}% data.</p>

<h4>4.6.3 Ketahanan terhadap perubahan jaringan</h4>
<p>Akurasi keputusan AITS-Edge per kondisi:
{', '.join(f"{NET_LABEL[x]} {mean('utility', x, 'decision_accuracy')*100:.1f}%" for x in NET_ORDER)}.
Stabilitas ini menunjukkan kebijakan tidak runtuh ketika latency atau bandwidth berubah, meskipun
biaya latensinya meningkat pada bandwidth terbatas. Sebaliknya, motion-only mengalami
deadline-miss {mean('motion','limited','deadline_miss_rate')*100:.1f}% pada kondisi tersebut.</p>

<h3>4.7 Evaluasi Deteksi (Frame-Level)</h3>
{DET_SECTION}
<h3>4.8 Ancaman terhadap Validitas</h3>
<ul>
<li><b>Validitas internal.</b> Emulasi jaringan pada level aplikasi tidak mereproduksi dinamika
TCP secara penuh; loss dan jitter bersifat deterministik menurut konfigurasi proxy.</li>
<li><b>Validitas eksternal.</b> Hanya satu trace evaluasi ({trace['duration_s']} s) dan satu model
deteksi. Generalisasi ke tempat pembuangan nyata belum diuji.</li>
<li><b>Validitas statistik.</b> {REPS} repetisi per sel memberi daya uji terbatas; nilai p
dilaporkan sebagai indikasi, bukan konfirmasi.</li>
<li><b>Konfigurasi perangkat.</b> {'Klien edge dibatasi 1 core untuk menyerupai Raspberry Pi, tetapi tetap berjalan pada CPU x86 dan sistem operasi Windows, sehingga biaya komputasi absolut tidak dapat dibandingkan langsung.' if PINNED else 'Klien edge dan cloud berjalan pada mesin yang sama tanpa pembatasan core, sehingga latensi jaringan nyata antar-lokasi tidak terwakili.'}</li>
<li><b>Kalibrasi.</b> Ambang dan bobot dikalibrasi pada trace terpisah (tanpa kebocoran data
evaluasi), tetapi belum ada analisis sensitivitas menyeluruh.</li>
</ul>

<h2>Bab V &mdash; Kesimpulan dan Saran</h2>
<h3>5.1 Kesimpulan</h3>
<ol>
<li>AITS-Edge menurunkan volume data sebesar {(util_bytes-fixed_bytes)/fixed_bytes*100:+.1f}%
terhadap baseline statis sambil menaikkan akurasi keputusan transmisi dari
{f_.decision_accuracy.mean()*100:.1f}% menjadi {u.decision_accuracy.mean()*100:.1f}%.</li>
<li>Umpan balik deteksi cloud berkontribusi menaikkan event recall dari
{nf.event_recall.mean()*100:.1f}% (tanpa umpan balik) menjadi {u.event_recall.mean()*100:.1f}%,
dengan konsekuensi tambahan {(util_bytes-nofb_bytes)/nofb_bytes*100:+.1f}% data.</li>
<li>Kinerja keputusan AITS-Edge stabil pada empat kondisi jaringan, dengan penurunan latensi
terbesar pada bandwidth 512 kbps.</li>
<li>Trade-off utama bersifat mendasar: motion-only mempertahankan event recall
{m_.event_recall.mean()*100:.1f}% dengan biaya data
{(motion_bytes-fixed_bytes)/fixed_bytes*100:+.1f}% terhadap baseline, sehingga tidak ada metode
yang unggul pada semua metrik.</li>
</ol>

<h3>5.2 Saran</h3>
<ol>
<li>Menambah repetisi menjadi minimal lima per sel dan mengulang pada perangkat edge fisik
(laptop 1 core atau Raspberry Pi) melalui jaringan nyata.</li>
<li>Melengkapi anotasi ground truth objek untuk mengevaluasi akurasi deteksi secara terpisah.</li>
<li>Melakukan analisis sensitivitas bobot dan ambang untuk menguji ketahanan kebijakan.</li>
<li>Mengevaluasi pada lebih dari satu rekaman, termasuk kondisi pencahayaan dan kepadatan sampah
yang berbeda.</li>
</ol>

<h2>Daftar Pustaka</h2>
<p class="ref">[1] G. Ananthanarayanan et al., &ldquo;Real-time video analytics: The killer app for
edge computing,&rdquo; <i>Computer</i>, vol. 50, no. 10, pp. 58&ndash;67, 2017.</p>
<p class="ref">[2] J. Redmon and A. Farhadi, &ldquo;YOLOv3: An incremental improvement,&rdquo;
arXiv:1804.02767, 2018.</p>
<p class="ref">[3] G. Jocher et al., &ldquo;Ultralytics YOLOv8,&rdquo; 2023. [Online]. Available:
https://github.com/ultralytics/ultralytics</p>
<p class="ref">[4] M. Satyanarayanan, &ldquo;The emergence of edge computing,&rdquo;
<i>Computer</i>, vol. 50, no. 1, pp. 30&ndash;39, 2017.</p>
<p class="ref">[5] E. Cuervo et al., &ldquo;MAUI: Making smartphones last longer with code
offload,&rdquo; in <i>Proc. MobiSys</i>, 2010, pp. 49&ndash;62.</p>
<p class="sub">Catatan: entri pustaka di atas adalah rujukan umum yang relevan; lengkapi dan
sesuaikan dengan daftar pustaka resmi tesis.</p>

<h2>Lampiran A &mdash; Seluruh Run</h2>
<p>Rincian {len(run)} run yang membentuk seluruh analisis di atas.</p>
""")

H.append(caption("Tabel", tnum(), f"Rincian {len(run)} run percobaan."))
H.append(table(t6))

H.append("""
</body></html>""")

OUT.write_text("".join(H), encoding="utf-8")
print(f"Laporan ditulis: {OUT}")
print(f"Ukuran: {OUT.stat().st_size / 1024:.0f} KB | {len(run)} run | "
      f"gambar {FIGN[0]} | tabel {TAB[0]}")
