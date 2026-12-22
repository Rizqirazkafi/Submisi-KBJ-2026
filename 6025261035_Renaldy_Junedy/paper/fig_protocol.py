"""Figure 1: overview of the evaluation protocol (pure SVG with hand-drawn icons; rendered to PDF/PNG by rsvg-convert)."""
import subprocess

W, H = 1600, 800
INK, MUTED, LINE = "#1d2b3a", "#5b6775", "#2f4a66"
FILL = "#f3f6f9"
TEAL, CORAL, AMBER, GRAY = "#1f8a7a", "#d0573a", "#d99a1e", "#9aa5b1"
FONT = "Inter, DejaVu Sans, sans-serif"
out = []


def t(x, y, s, size=17, w=400, c=INK, anchor="middle", italic=False):
    st = ' font-style="italic"' if italic else ""
    out.append(f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" font-weight="{w}" fill="{c}" '
               f'text-anchor="{anchor}"{st}>{s}</text>')


def lines(x, y, rows, size=15, gap=19, c=INK, anchor="middle", w=400):
    for i, r in enumerate(rows):
        t(x, y + i * gap, r, size, w, c, anchor)


def panel(x, y, w, h, num, title):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="10" fill="white" stroke="{LINE}" stroke-width="2"/>')
    out.append(f'<path d="M{x} {y+46} V{y+10} a10 10 0 0 1 10 -10 H{x+w-10} a10 10 0 0 1 10 10 V{y+46} Z" fill="{LINE}"/>')
    out.append(f'<circle cx="{x+26}" cy="{y+23}" r="14" fill="white"/>')
    t(x + 26, y + 29, str(num), 16, 700, LINE)
    t(x + w / 2 + 12, y + 30, title, 19, 700, "white")


def arrow(x1, y1, x2, y2, c=LINE, wdt=3.5):
    out.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{c}" stroke-width="{wdt}" marker-end="url(#ah)"/>')


def poly_arrow(pts, c=LINE):
    d = "M" + " L".join(f"{a} {b}" for a, b in pts)
    out.append(f'<path d="{d}" fill="none" stroke="{c}" stroke-width="3.5" marker-end="url(#ah)"/>')


# ---------------- icons
def db(x, y, s=1.0, c=LINE):
    w, h, e = 46 * s, 54 * s, 9 * s
    out.append(f'<g fill="{FILL}" stroke="{c}" stroke-width="2.2">'
               f'<path d="M{x} {y+e} V{y+h-e} a{w/2} {e} 0 0 0 {w} 0 V{y+e}"/>'
               f'<ellipse cx="{x+w/2}" cy="{y+e}" rx="{w/2}" ry="{e}"/>'
               f'<path d="M{x} {y+h/2} a{w/2} {e} 0 0 0 {w} 0" fill="none"/></g>')


def broom(x, y):  # cleaning: stacked rows with a check
    for i in range(3):
        out.append(f'<rect x="{x}" y="{y+i*14}" width="44" height="8" rx="3" fill="{GRAY if i==1 else LINE}"/>')
    out.append(f'<line x1="{x+6}" y1="{y+18}" x2="{x+40}" y2="{y+18}" stroke="{CORAL}" stroke-width="3"/>')
    out.append(f'<path d="M{x+50} {y+20} l7 8 l14 -18" fill="none" stroke="{TEAL}" stroke-width="4" stroke-linecap="round"/>')


def twins(x, y):  # de-duplication: two identical cards, one crossed
    for dx, c in [(0, LINE), (16, GRAY)]:
        out.append(f'<rect x="{x+dx}" y="{y+dx*0.6}" width="34" height="42" rx="4" fill="white" stroke="{c}" stroke-width="2.2"/>')
        for k in range(3):
            out.append(f'<line x1="{x+dx+7}" y1="{y+dx*0.6+11+k*9}" x2="{x+dx+27}" y2="{y+dx*0.6+11+k*9}" stroke="{c}" stroke-width="2"/>')
    out.append(f'<path d="M{x+14} {y+8} l34 34 M{x+48} {y+8} l-34 34" stroke="{CORAL}" stroke-width="3.5" stroke-linecap="round"/>')


def families(x, y):  # grid of class dots, one family hidden behind a dashed box
    cols = [TEAL, AMBER, "#5c7fb3", "#8e6bb3", CORAL]
    for r in range(3):
        for c, col in enumerate(cols):
            out.append(f'<circle cx="{x+c*22}" cy="{y+r*22}" r="7" fill="{col if c!=4 else "white"}" '
                       f'stroke="{col}" stroke-width="2"/>')
    out.append(f'<rect x="{x+76}" y="{y-14}" width="24" height="72" rx="6" fill="none" stroke="{CORAL}" '
               f'stroke-width="2.4" stroke-dasharray="5 4"/>')


def eye_slash(x, y, s=1.0):
    out.append(f'<g fill="none" stroke="{CORAL}" stroke-width="3" stroke-linecap="round">'
               f'<path d="M{x} {y} q{22*s} {-20*s} {44*s} 0 q{-22*s} {20*s} {-44*s} 0"/>'
               f'<circle cx="{x+22*s}" cy="{y}" r="{6*s}"/>'
               f'<line x1="{x+6*s}" y1="{y+16*s}" x2="{x+38*s}" y2="{y-16*s}"/></g>')


def split_bar(x, y):  # 70/30 then 80/20
    out.append(f'<rect x="{x}" y="{y}" width="126" height="16" rx="3" fill="{LINE}"/>')
    out.append(f'<rect x="{x+126}" y="{y}" width="54" height="16" rx="3" fill="{AMBER}"/>')
    out.append(f'<rect x="{x}" y="{y+24}" width="101" height="16" rx="3" fill="#5c7fb3"/>')
    out.append(f'<rect x="{x+101}" y="{y+24}" width="25" height="16" rx="3" fill="{GRAY}"/>')


def feature_rows(x, y, removed):  # one row of feature cells, some removed
    for i in range(8):
        gone = i in removed
        out.append(f'<rect x="{x+i*17}" y="{y}" width="13" height="20" rx="2" fill="{"white" if gone else LINE}" '
                   f'stroke="{CORAL if gone else LINE}" stroke-width="1.8"/>')
        if gone:
            out.append(f'<path d="M{x+i*17+1} {y+1} l11 18 M{x+i*17+12} {y+1} l-11 18" stroke="{CORAL}" stroke-width="2"/>')


def tree(x, y):  # boosted trees
    for dx in (0, 34):
        n = [(x+dx+16, y), (x+dx+6, y+22), (x+dx+26, y+22), (x+dx, y+44), (x+dx+12, y+44)]
        for a, b in [(0, 1), (0, 2), (1, 3), (1, 4)]:
            out.append(f'<line x1="{n[a][0]}" y1="{n[a][1]}" x2="{n[b][0]}" y2="{n[b][1]}" stroke="{LINE}" stroke-width="2"/>')
        for i, (cx, cy) in enumerate(n):
            out.append(f'<circle cx="{cx}" cy="{cy}" r="5.5" fill="{TEAL if i in (3, 4) else LINE}"/>')


def chip(x, y, s, w):
    out.append(f'<rect x="{x}" y="{y}" width="{w}" height="26" rx="13" fill="{FILL}" stroke="{LINE}" stroke-width="1.6"/>')
    t(x + w / 2, y + 18, s, 14, 500)


def gauge(x, y):
    out.append(f'<path d="M{x} {y} a30 30 0 0 1 60 0" fill="none" stroke="{GRAY}" stroke-width="8"/>')
    out.append(f'<path d="M{x+56} {y-11} a30 30 0 0 1 4 11" fill="none" stroke="{CORAL}" stroke-width="8"/>')
    out.append(f'<line x1="{x+30}" y1="{y}" x2="{x+52}" y2="{y-18}" stroke="{INK}" stroke-width="3" stroke-linecap="round"/>')
    out.append(f'<circle cx="{x+30}" cy="{y}" r="4" fill="{INK}"/>')


def stats_icon(x, y):
    hs = [14, 26, 40, 30, 18, 10]
    for i, h in enumerate(hs):
        out.append(f'<rect x="{x+i*11}" y="{y+44-h}" width="9" height="{h}" fill="{GRAY}"/>')
    out.append(f'<path d="M{x-2} {y+42} C{x+18} {y+42} {x+20} {y-2} {x+30} {y-2} S{x+46} {y+40} {x+68} {y+42}" '
               f'fill="none" stroke="{LINE}" stroke-width="2.6"/>')
    out.append(f'<line x1="{x+52}" y1="{y-6}" x2="{x+52}" y2="{y+46}" stroke="{CORAL}" stroke-width="2.4" stroke-dasharray="4 3"/>')


# ---------------- layout
out.append(f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}">')
out.append(f'<defs><marker id="ah" viewBox="0 0 10 10" refX="7" refY="5" markerWidth="5" markerHeight="5" orient="auto">'
           f'<path d="M0 0 L10 5 L0 10 Z" fill="{LINE}"/></marker></defs>')
out.append(f'<rect width="{W}" height="{H}" fill="white"/>')

PW, PH, GAP = 486, 345, 51
X = [20, 20 + PW + GAP, 20 + 2 * (PW + GAP)]
Y1, Y2 = 20, 435

# 1 data
panel(X[0], Y1, PW, PH, 1, "Datasets and preparation")
for i, name in enumerate(["CICIDS-2017", "CSE-CIC-IDS2018", "UNSW-NB15", "VeReMi"]):
    cx = X[0] + 66 + i * 118
    db(cx - 23, Y1 + 70, 1.0, LINE)
    t(cx, Y1 + 148, name, 13.5, 600)
t(X[0] + PW / 2, Y1 + 168, "Main analysis: 19 attack families · 3 network + 1 vehicular dataset", 12.5, 400, MUTED)
t(X[0] + PW / 2, Y1 + 189, "Pre-specified test: 19 new units (14 from VeReMi Extension)", 12.5, 700, TEAL)
broom(X[0] + 70, Y1 + 213)
lines(X[0] + 120, Y1 + 285, ["Cleaning and", "family labels"], 15)
twins(X[0] + 320, Y1 + 208)
lines(X[0] + 355, Y1 + 285, ["De-duplication", "(robustness check)"], 15)
out[-0:]  # noqa

# 2 leave-one-family-out
panel(X[1], Y1, PW, PH, 2, "Leave-one-family-out split")
families(X[1] + 50, Y1 + 90)
eye_slash(X[1] + 170, Y1 + 112)
lines(X[1] + 330, Y1 + 92, ["Hide family h", "from training", "(each of 19 in turn)"], 15, 20, INK, "middle")
split_bar(X[1] + 50, Y1 + 200)
t(X[1] + 113, Y1 + 192, "train 70%", 13, 600, LINE)
t(X[1] + 203, Y1 + 192, "test 30%", 13, 600, AMBER)
t(X[1] + 100, Y1 + 260, "fit 80%", 13, 600, "#5c7fb3")
t(X[1] + 168, Y1 + 260, "val 20%", 13, 600, MUTED)
lines(X[1] + 345, Y1 + 212, ["Known classes only,", "stratified by class", "(VeReMi: by simulation run)"], 14, 19, INK)
t(X[1] + PW / 2, Y1 + 318, "Hidden family appears only at test time  ·  10 seeds", 14, 600, CORAL)

# 3 shortcut control
panel(X[2], Y1, PW, PH, 3, "Shortcut control")
for k, (lab, rem, desc) in enumerate([("A", [], "all features"), ("B", [1], "known shortcuts removed"),
                                      ("C", [1, 4, 5], "more fields removed")]):
    yy = Y1 + 78 + k * 52
    t(X[2] + 40, yy + 16, lab, 20, 700, LINE)
    feature_rows(X[2] + 64, yy, rem)
    t(X[2] + 210, yy + 15, desc, 14, 400, INK, "start")
lines(X[2] + PW / 2, Y1 + 262, ["e.g. destination port, TTL, initial TCP window,", "absolute vehicle coordinates"], 13.5, 18, MUTED)
t(X[2] + PW / 2, Y1 + 318, "SHAP ranking keeps the same number of features", 14, 600, INK)

# 4 model and scores
panel(X[2], Y2, PW, PH, 4, "Classifier and unknown-scores")
tree(X[2] + 50, Y2 + 80)
lines(X[2] + 270, Y2 + 96, ["XGBoost trained on", "known classes only"], 15, 20)
chips = [("MSP", 70), ("Energy", 82), ("Maha (features)", 136), ("Maha (logits)", 124),
         ("kNN", 60), ("Isolation Forest", 136), ("Shortcut-dropout", 144)]
cx, cy = X[2] + 30, Y2 + 175
for s, w in chips:
    if cx + w > X[2] + PW - 20:
        cx, cy = X[2] + 30, cy + 36
    chip(cx, cy, s, w)
    cx += w + 10
t(X[2] + PW / 2, Y2 + 318, "7 scores: higher = more likely unknown", 14, 600, INK)

# 5 open-set decision
panel(X[1], Y2, PW, PH, 5, "Open-set decision and report")
gauge(X[1] + 40, Y2 + 120)
lines(X[1] + 70, Y2 + 145, ["threshold τ:", "1% false alarms", "on Normal"], 13, 17, MUTED)
bx = X[1] + 190
t(bx, Y2 + 82, "Where does hidden traffic go?", 14.5, 700, INK, "start")
for k, (lab, col, mark) in enumerate([("Unknown (recognised as new)", TEAL, "✓"),
                                      ("Known attack class (misfiled)", CORAL, "✗"),
                                      ("Normal (missed)", GRAY, "✗")]):
    yy = Y2 + 104 + k * 34
    out.append(f'<rect x="{bx}" y="{yy}" width="22" height="22" rx="4" fill="{col}"/>')
    t(bx + 11, yy + 17, mark, 15, 700, "white")
    t(bx + 32, yy + 17, lab, 14, 400, INK, "start")
out.append(f'<rect x="{X[1]+24}" y="{Y2+232}" width="{PW-48}" height="70" rx="8" fill="{FILL}"/>')
lines(X[1] + PW / 2, Y2 + 256, ["Detected (binary) vs flagged unknown  →  gap",
                                "AUROC vs known attacks  ·  ZD@5%"], 14.5, 22, INK, "middle", 500)

# 6 statistics
panel(X[0], Y2, PW, PH, 6, "Family-level statistics")
stats_icon(X[0] + 50, Y2 + 90)
lines(X[0] + 300, Y2 + 96, ["Unit = (dataset, family)", "19 units, seeds averaged"], 15, 20)
for k, s in enumerate(["Exact sign-flip test", "Bootstrap 95% CI over families", "Holm correction across scores",
                       "Permutation test: do datasets differ?", "Pre-specified test on 19 new units"]):
    yy = Y2 + 182 + k * 30
    out.append(f'<circle cx="{X[0]+48}" cy="{yy-5}" r="5" fill="{TEAL}"/>')
    t(X[0] + 64, yy, s, 15, 400, INK, "start")

# arrows: 1->2->3, 3 down to 4, 4->5->6
mid1 = Y1 + PH / 2 + 20
arrow(X[0] + PW + 4, mid1, X[1] - 6, mid1)
arrow(X[1] + PW + 4, mid1, X[2] - 6, mid1)
arrow(X[2] + PW / 2, Y1 + PH + 4, X[2] + PW / 2, Y2 - 6)
mid2 = Y2 + PH / 2 + 20
arrow(X[2] - 4, mid2, X[1] + PW + 6, mid2)
arrow(X[1] - 4, mid2, X[0] + PW + 6, mid2)
out.append("</svg>")

open("fig_protocol.svg", "w").write("\n".join(out))
subprocess.run(["rsvg-convert", "-f", "pdf", "-o", "fig_protocol.pdf", "fig_protocol.svg"], check=True)
subprocess.run(["rsvg-convert", "-z", "2", "-o", "fig_protocol.png", "fig_protocol.svg"], check=True)
print("ok")
