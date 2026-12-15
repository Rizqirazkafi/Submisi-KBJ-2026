import pathlib
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

plt.rcParams.update({
    'font.family': 'serif',
    'font.serif': ['Times New Roman', 'DejaVu Serif'],
    'font.size': 8.5,
    'axes.labelsize': 8.5,
    'axes.titlesize': 9.0,
    'xtick.labelsize': 8.0,
    'ytick.labelsize': 8.0,
    'legend.fontsize': 7.5,
    'axes.linewidth': 0.7,
    'pdf.fonttype': 42,
})

fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(7.1, 2.85), sharey=True)
fig.subplots_adjust(left=0.09, right=0.98, bottom=0.19, top=0.86, wspace=0.10)

c_base = '#4D4D4D'
c_h1   = '#0072B2'
c_b    = '#D55E00'
c_c    = '#009E73'
c_ch1  = '#CC79A7'

# --- Panel (a): Net Delta PSNR vs Side-Info Delta B ---
ax1.axhline(0.0, color='#999999', linestyle=':', linewidth=0.8, zorder=1)
ax1.grid(True, linestyle='--', linewidth=0.4, alpha=0.45, zorder=0)

ax1.plot([0, 4], [0.0, 0.0603], color=c_c, linestyle='-', linewidth=1.2, alpha=0.65, zorder=2)

ax1.scatter([0], [0.0], marker='o', s=42, color=c_base, zorder=4)
ax1.annotate('A+V0\n(Baseline)', (0, 0.0), xytext=(1.2, -0.008), fontsize=7.2, color=c_base)

ax1.scatter([0], [0.0337], marker='D', s=44, facecolors='white', edgecolors=c_b, linewidths=1.3, zorder=4)
ax1.annotate('B+V0*\n(fails Bab. 20k)', (0, 0.0337), xytext=(1.1, 0.028), fontsize=7.0, color=c_b)

ax1.scatter([4], [0.0603], marker='s', s=52, color=c_c, zorder=5)
ax1.annotate('C+V0 (+4b)\n+0.0603 dB', (4, 0.0603), xytext=(5.5, 0.0585), fontsize=7.3, fontweight='bold', color=c_c)

ax1.scatter([18], [-0.0002], marker='^', s=46, color=c_h1, zorder=4)
ax1.annotate('A+H1a (+18b)', (18, -0.0002), xytext=(12.0, 0.0075), fontsize=7.1, color=c_h1,
             arrowprops=dict(arrowstyle='-', color=c_h1, lw=0.6, alpha=0.7))

ax1.scatter([18], [-0.0042], marker='v', s=46, color=c_h1, zorder=4)
ax1.annotate('A+H1b (+18b)', (18, -0.0042), xytext=(11.8, -0.0140), fontsize=7.1, color=c_h1,
             arrowprops=dict(arrowstyle='-', color=c_h1, lw=0.6, alpha=0.7))

ax1.scatter([12], [-0.0003], marker='v', s=44, facecolors='white', edgecolors=c_h1, linewidths=1.2, zorder=4)
ax1.annotate('', xy=(12.4, -0.0005), xytext=(17.6, -0.0039),
             arrowprops=dict(arrowstyle='->', color=c_h1, linestyle='--', lw=0.9))
ax1.annotate('H1b relative (+12b)', (12, -0.0003), xytext=(3.8, -0.0135), fontsize=6.8, style='italic', color=c_h1,
             arrowprops=dict(arrowstyle='-', color=c_h1, lw=0.5, alpha=0.6))

ax1.scatter([22], [0.0582], marker='^', s=46, color=c_ch1, zorder=4)
ax1.annotate('C+H1a (+22b)', (22, 0.0582), xytext=(13.8, 0.0675), fontsize=7.1, color='#8C3B69',
             arrowprops=dict(arrowstyle='-', color=c_ch1, lw=0.6))

ax1.scatter([22], [0.0554], marker='v', s=46, color=c_ch1, zorder=4)
ax1.annotate('C+H1b (+22b)', (22, 0.0554), xytext=(13.8, 0.0430), fontsize=7.1, color='#8C3B69',
             arrowprops=dict(arrowstyle='-', color=c_ch1, lw=0.6))

ax1.set_title('(a) Net Performance vs. Side-Info Bit Cost')
ax1.set_xlabel(r'Additional Side-Information Bits $\Delta B$ (bits)')
ax1.set_ylabel(r'Real In-Band Net $\Delta$PSNR (dB)')
ax1.set_xlim(-1.5, 24.5)
ax1.set_ylim(-0.018, 0.078)
ax1.set_xticks([0, 4, 8, 12, 16, 18, 22])

# --- Panel (b): Net Delta PSNR vs Total Encoder Time Ratio ---
ax2.axhline(0.0, color='#999999', linestyle=':', linewidth=0.8, zorder=1)
ax2.grid(True, which='both', linestyle='--', linewidth=0.4, alpha=0.45, zorder=0)

ax2.plot([1.0, 11.0], [0.0, 0.0603], color=c_c, linestyle='-', linewidth=1.2, alpha=0.65, zorder=2)

ax2.scatter([1.0], [0.0], marker='o', s=42, color=c_base, zorder=4)
ax2.annotate('A+V0 (1.00$\\times$)', (1.0, 0.0), xytext=(0.90, -0.0145), fontsize=7.0, color=c_base)

ax2.scatter([1.0], [0.0337], marker='D', s=44, facecolors='white', edgecolors=c_b, linewidths=1.3, zorder=4)
ax2.annotate('B+V0* (1.00$\\times$)\nfails Bab. 20k', (1.0, 0.0337), xytext=(1.15, 0.0305), fontsize=7.0, color=c_b)

ax2.scatter([1.32], [-0.0042], marker='v', s=46, color=c_h1, zorder=4)
ax2.annotate('A+H1b (1.32$\\times$)', (1.32, -0.0042), xytext=(2.15, -0.0135), fontsize=7.1, color=c_h1,
             arrowprops=dict(arrowstyle='-', color=c_h1, lw=0.6))

ax2.scatter([1.48], [-0.0002], marker='^', s=46, color=c_h1, zorder=4)
ax2.annotate('A+H1a (1.48$\\times$)', (1.48, -0.0002), xytext=(2.30, 0.0040), fontsize=7.1, color=c_h1,
             arrowprops=dict(arrowstyle='-', color=c_h1, lw=0.6))

ax2.scatter([11.0], [0.0603], marker='s', s=52, color=c_c, zorder=5)
ax2.annotate('C+V0 (11.0$\\times$ enc.;\n1.0$\\times$ decoder)', (11.0, 0.0603), xytext=(2.20, 0.0615), fontsize=7.2, fontweight='bold', color=c_c,
             arrowprops=dict(arrowstyle='->', color=c_c, lw=0.8))

ax2.scatter([11.48], [0.0582], marker='^', s=46, color=c_ch1, zorder=4)
ax2.annotate('C+H1a (11.5$\\times$)', (11.48, 0.0582), xytext=(3.8, 0.0475), fontsize=7.0, color='#8C3B69',
             arrowprops=dict(arrowstyle='-', color=c_ch1, lw=0.6))

ax2.scatter([11.32], [0.0554], marker='v', s=46, color=c_ch1, zorder=4)
ax2.annotate('C+H1b (11.3$\\times$)', (11.32, 0.0554), xytext=(5.5, 0.0345), fontsize=7.0, color='#8C3B69',
             arrowprops=dict(arrowstyle='-', color=c_ch1, lw=0.6))

ax2.annotate('10$\\times$ Seed 0 calibration\njump at encoder\n(44.8 s 10k; 106.2 s 20k)',
             xy=(7.5, 0.017), xytext=(3.2, 0.0135), fontsize=6.8, color='#444444', zorder=6,
             bbox=dict(boxstyle='round,pad=0.25', facecolor='#F9F9F9', edgecolor='#CCCCCC', lw=0.6))

ax2.set_xscale('log')
ax2.set_xlim(0.85, 16.0)
ax2.set_xticks([1, 1.5, 2, 5, 10, 15])
ax2.get_xaxis().set_major_formatter(plt.ScalarFormatter())
ax2.set_xticklabels(['1×', '1.5×', '2×', '5×', '10×', '15×'])
ax2.set_title('(b) Net Performance vs. Total Encoder Time Ratio')
ax2.set_xlabel('Total Encoder Time Ratio Relative to V0 (log scale)')

out_pdf = pathlib.Path(__file__).resolve().parent / 'fig_pareto_tradeoff.pdf'
fig.savefig(out_pdf, bbox_inches='tight')
plt.close(fig)
print("Saved:", out_pdf)
