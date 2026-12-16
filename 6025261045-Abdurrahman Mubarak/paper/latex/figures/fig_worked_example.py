"""Render English worked-example figure (fig_worked_example.pdf) from verified Boat (316,500) values."""

from pathlib import Path
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as patches

OUT_PDF = Path(__file__).resolve().parent / "fig_worked_example.pdf"

patch = np.array([
    [0, 11, 0, 11, 0],
    [10, 9, 11, 11, 12],
    [0, 9, 9, 11, 0],
    [11, 12, 10, 12, 11],
    [0, 11, 0, 12, 0],
], dtype=int)

rows_b = [
    (27, 11, 54, 0.50, 0.00, 0.63, 0.328, 14, 0.454, 25, "out"),
    (40, 11, 61, 0.38, 0.00, 1.00, 0.353, 18, 0.553, 29, "out"),
    (16, 10, 49, 0.45, 0.50, 0.37, 0.453, 26, 0.426, 21, "in"),
    (14, 13, 48, 0.30, 1.00, 0.32, 0.583, 32, 0.446, 24, "in"),
]

plt.rcParams.update({
    "font.family": "sans-serif",
    "font.sans-serif": ["DejaVu Sans", "Arial"],
    "mathtext.fontset": "stix",
})

fig = plt.figure(figsize=(7.25, 3.32), dpi=300)
gs = fig.add_gridspec(1, 3, width_ratios=[1.04, 1.38, 1.08], wspace=0.09, left=0.012, right=0.988, top=0.93, bottom=0.04)

def card(ax, title, title_bg="#1f4e79", border="#8aa2b8"):
    ax.set_xlim(0, 1)
    ax.set_ylim(0, 1)
    ax.axis("off")
    bg = patches.FancyBboxPatch((0.0, 0.0), 1.0, 1.0, boxstyle="round,pad=0.0,rounding_size=0.02",
                                facecolor="#fbfcfe", edgecolor=border, linewidth=1.0)
    ax.add_patch(bg)
    hdr = patches.FancyBboxPatch((0.0, 0.89), 1.0, 0.11, boxstyle="round,pad=0.0,rounding_size=0.015",
                                 facecolor=title_bg, edgecolor=border, linewidth=0.8)
    ax.add_patch(hdr)
    ax.text(0.5, 0.945, title, color="white", fontsize=6.9, fontweight="bold", ha="center", va="center")

# ---------------- PANEL (a) ----------------
axA = fig.add_subplot(gs[0, 0])
card(axA, "(a) 5x5 Block & Prediction (Boat L1)", title_bg="#1f4e79")

tags = {
    (0, 1): "P9", (0, 3): "P16",
    (1, 0): "P10", (1, 1): "P5", (1, 2): "P1", (1, 3): "P8", (1, 4): "P15",
    (2, 1): "P2", (2, 2): "x", (2, 3): "P4",
    (3, 0): "P11", (3, 1): "P6", (3, 2): "P3", (3, 3): "P7", (3, 4): "P14",
    (4, 1): "P12", (4, 3): "P13",
}
same_layer_empty = {(0, 0), (0, 2), (0, 4), (2, 0), (2, 4), (4, 0), (4, 2), (4, 4)}

gx0, gy0 = 0.12, 0.43
cw, ch = 0.152, 0.084
for r in range(5):
    for c in range(5):
        x0 = gx0 + c * cw
        y0 = gy0 + (4 - r) * ch
        if (r, c) == (2, 2):
            fc, ec, lw = "#fde8e8", "#c0392b", 1.3
        elif 1 <= r <= 3 and 1 <= c <= 3:
            fc, ec, lw = "#e8f2fc", "#4a7ebb", 0.7
        elif (r, c) in same_layer_empty:
            fc, ec, lw = "#eef1f4", "#b0b8c1", 0.5
        else:
            fc, ec, lw = "#f4f7fa", "#7f8c8d", 0.6
        axA.add_patch(patches.Rectangle((x0, y0), cw, ch, facecolor=fc, edgecolor=ec, linewidth=lw))
        if (r, c) in same_layer_empty:
            axA.text(x0 + cw / 2, y0 + ch / 2, r"$\varnothing$", fontsize=7.0, color="#6c757d", ha="center", va="center")
        else:
            val = int(patch[r, c])
            tg = tags[(r, c)]
            col = "#b02020" if (r, c) == (2, 2) else "#111111"
            fw = "bold" if (r, c) == (2, 2) else "normal"
            axA.text(x0 + cw / 2, y0 + ch * 0.63, f"{val}", fontsize=6.8, fontweight=fw, color=col, ha="center", va="center")
            axA.text(x0 + cw / 2, y0 + ch * 0.24, tg, fontsize=5.1, color="#495057", ha="center", va="center")

axA.add_patch(patches.Rectangle((gx0 + cw, gy0 + ch), 3 * cw, 3 * ch, fill=False, edgecolor="#1b4f72", linestyle="--", linewidth=1.1))

txtA = (
    "Target (316, 500), $\\mathcal{L}_1$: $x = 9$\n"
    "$P_{h,v,d_1,d_2} = (10.0,\\, 10.5,\\, 10.5,\\, 11.5)$\n"
    "$G_{h,v,d_1,d_2} = (2, 1, 3, 1)\\Rightarrow G_{\\mathrm{avg}}=1.75,\\; G_{\\min}=1$\n"
    "$\\hat{x}_A=10.7105,\\; \\hat{x}_T=10.6667$\n"
    "$\\alpha = (1.75 - 1)/(1.75 + 1) = 0.2727$\n"
    "$\\hat{x}=\\lfloor 0.2727\\hat{x}_A+0.7273\\hat{x}_T+0.5\\rfloor=\\mathbf{11}$\n"
    "$\\vartheta = 41,\\; \\mathrm{MeV} = 11$"
)
axA.text(0.5, 0.215, txtA, fontsize=6.05, ha="center", va="center", linespacing=1.34,
         bbox=dict(boxstyle="round,pad=0.32", facecolor="#ffffff", edgecolor="#cbd5e1", linewidth=0.7))

# ---------------- PANEL (b) ----------------
axB = fig.add_subplot(gs[0, 1])
card(axB, r"(b) MAF Ranking ($\mathcal{W}_{51}$, $L=40$)", title_bg="#2b5b84")

axB.text(0.5, 0.835, "Baseline A $\\Lambda_{10}=(0.4,0.4,0.2)$ vs. Rule B $\\Lambda_9=(0.4,0.2,0.4)$",
         fontsize=5.85, fontweight="bold", color="#1b3a57", ha="center", va="center")

tx0, ty0, tw, th = 0.025, 0.455, 0.95, 0.34
axB.add_patch(patches.Rectangle((tx0, ty0), tw, th, facecolor="#ffffff", edgecolor="#94a3b8", linewidth=0.75))
axB.add_patch(patches.Rectangle((tx0, ty0 + th - 0.068), tw, 0.068, facecolor="#e9eff6", edgecolor="#94a3b8", linewidth=0.6))

cols_x = [0.062, 0.158, 0.355, 0.612, 0.848]
hdr_labels = [r"$j$", r"$(x,\vartheta)$", r"$(\tilde{\mathcal{S}},\tilde{\mathcal{D}},\tilde{\Delta})$", r"$\mathcal{J}_A$ (rk)", r"$\mathcal{J}_B$ (rk)"]
for cx, hl in zip(cols_x, hdr_labels):
    axB.text(cx, ty0 + th - 0.034, hl, fontsize=5.6, fontweight="bold", ha="center", va="center", color="#0f172a")

y_rows = [0.70, 0.635, 0.57, 0.50]
for yr, row_vals in zip(y_rows, rows_b):
    j1, x_c, th_c, sn, dn, deln, ja, rka, jb, rkb, status = row_vals
    fc = "#fdeeee" if status == "out" else "#eef9f0"
    axB.add_patch(patches.Rectangle((tx0 + 0.005, yr - 0.028), tw - 0.01, 0.056, facecolor=fc, edgecolor="none"))
    axB.text(cols_x[0], yr, f"{j1}", fontsize=5.45, ha="center", va="center", fontweight="bold")
    axB.text(cols_x[1], yr, f"({x_c},{th_c})", fontsize=5.35, ha="center", va="center")
    axB.text(cols_x[2], yr, f"({sn:.2f},{dn:.2f},{deln:.2f})", fontsize=5.2, ha="center", va="center")
    axB.text(cols_x[3], yr, f"{ja:.3f} (#{rka})", fontsize=5.35, ha="center", va="center",
             color="#1f4e79" if status == "out" else "#64748b", fontweight="bold" if status == "out" else "normal")
    axB.text(cols_x[4], yr, f"{jb:.3f} (#{rkb})", fontsize=5.35, ha="center", va="center",
             color="#a61e22" if status == "out" else "#1e7e34", fontweight="bold")

txtB = (
    r"$\mathbf{Top\text{-}24\ membership\ swap\ (\Lambda_{10} \to \Lambda_9):}$" + "\n"
    + r"- Out: $j=27,40$ ($x=11;\ \vartheta=54,61$) drop #14$\to$#25, #18$\to$#29" + "\n"
    + r"- In: $j=16$ ($x=10,\vartheta=49$; #21) & $j=14$ ($x=13,\vartheta=48$; #24)" + "\n"
    + r"- $\{u_{23},u_{24}\}$: $\{12,12\}\to\{12,13\} \Rightarrow x_u: 12 \to 13$ ($x_l=10$ fixed)" + "\n"
    + r"- $\sum\vartheta$ drops $18$ ($115\to 97$) $\Rightarrow CP_M: 48.68 \to 47.96$"
)
axB.text(0.04, 0.225, txtB, fontsize=5.45, ha="left", va="center", linespacing=1.34,
         bbox=dict(boxstyle="round,pad=0.30", facecolor="#ffffff", edgecolor="#cbd5e1", linewidth=0.7))

# ---------------- PANEL (c) ----------------
axC = fig.add_subplot(gs[0, 2])
card(axC, "(c) 2D PEH & Backward Decode", title_bg="#1e6b52")

box_enc = (
    r"Encoder ($\Lambda_{10}$, $n_1^*=24, t_1^*=2$, $M_1^*=213$):" + "\n"
    + r"1. $x_1 = 9 \leq x_l = 10 \Rightarrow e_1 = 1,\; \mathrm{Sig}_1 = -1$" + "\n"
    + r"   $CP_M = 48.68 \leq T_1^* = 228.56$ (passes filter)" + "\n"
    + r"2. Pair 30 with $(318,494)$ ($x_2=13, e_2=0$):" + "\n"
    + r"   $(e_1, e_2) = (1, 0) \in \mathrm{Bin\ 3}$ (dirs $\{0, 1\}$)" + "\n"
    + r"3. Bit $b = 0 \Rightarrow$ dir $1$ ($+1$ on $e_1$):" + "\n"
    + r"   $x_1' = 9 + (-1) = \mathbf{8}$ ($e_1'=2$), $x_2'=13$ ($e_2'=0$)"
)
axC.text(0.5, 0.65, box_enc, fontsize=5.65, ha="center", va="center", linespacing=1.34,
         bbox=dict(boxstyle="round,pad=0.32", facecolor="#f2fbf6", edgecolor="#52a382", linewidth=0.85))

axC.annotate("", xy=(0.5, 0.375), xytext=(0.5, 0.445),
             arrowprops=dict(arrowstyle="->", color="#1e6b52", lw=1.4))
axC.text(0.53, 0.41, r"$x_1'=8$", fontsize=6.0, fontweight="bold", color="#1e6b52", va="center")

box_dec = (
    r"Backward Decoder ($\mathcal{L}_4 \to \mathcal{L}_1$):" + "\n"
    + r"1. 16 neighbors & contexts ($n_1^*=24$) intact" + "\n"
    + r"   $\Rightarrow$ reconstruct $x_l = 10$ & $CP_M = 48.68$ exactly" + "\n"
    + r"2. Read $e_1' = 10 - 8 = 2,\; e_2' = 0$ (restored pair)" + "\n"
    + r"3. Unique inverse $M_1^*=213$: dir $1$ from Bin 3" + "\n"
    + r"   $\Rightarrow$ extract $\hat{b} = \mathbf{0}$, $\hat{x}_1 = 8 - (-1) = \mathbf{9}$ ($\mathrm{EER}=0$)"
)
axC.text(0.5, 0.195, box_dec, fontsize=5.65, ha="center", va="center", linespacing=1.34,
         bbox=dict(boxstyle="round,pad=0.32", facecolor="#ffffff", edgecolor="#52a382", linewidth=0.85))

OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
fig.savefig(OUT_PDF, format="pdf")
plt.close(fig)
print(f"Saved {OUT_PDF}")
