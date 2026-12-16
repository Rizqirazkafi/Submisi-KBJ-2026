import csv
import glob
import numpy as np
import scipy.stats as stats

# Load all records
def load_records(pattern):
    records = {}
    for p in sorted(glob.glob(pattern)):
        with open(p, 'r', newline='') as f:
            for r in csv.DictReader(f):
                key = (r['image'], int(r['payload_target']), int(r['seed']))
                records[key] = r
    return records

v0 = load_records('results/proposed/V0_seed*.csv')
h1a = load_records('results/proposed/H1a_seed*.csv')
h1b = load_records('results/proposed/H1b_seed*.csv')

print(f"Loaded: V0={len(v0)}, H1a={len(h1a)}, H1b={len(h1b)}")

# 1. msg_hash check across V0, H1a, H1b
hash_match_a = all(h1a[k]['msg_hash'] == v0[k]['msg_hash'] for k in v0)
hash_match_b = all(h1b[k]['msg_hash'] == v0[k]['msg_hash'] for k in v0)
print(f"msg_hash match H1a vs V0: {'100% IDENTICAL (50/50)' if hash_match_a else 'MISMATCH'}")
print(f"msg_hash match H1b vs V0: {'100% IDENTICAL (50/50)' if hash_match_b else 'MISMATCH'}")

# 2. Capacity & Reversibility
for name, d in [("V0", v0), ("H1a", h1a), ("H1b", h1b)]:
    valid_cap = sum(1 for r in d.values() if int(r['capacity']) >= int(r['payload_target']) - 4)
    ident = sum(1 for r in d.values() if r['identical'] == 'True')
    print(f"{name}: Valid Capacity = {valid_cap}/50 ({valid_cap/50*100:.1f}%), Reversible Identical = {ident}/50 ({ident/50*100:.1f}%)")

images = sorted(list(set(k[0] for k in v0.keys())))
payloads = [10000, 20000]

def analyze_deltas(target_dict, ref_dict, metric_name='PSNR'):
    # Returns image-payload summary and overall deltas
    results_by_img_pay = {}
    all_case_deltas = []
    
    for payload in payloads:
        for img in images:
            deltas = []
            for s in range(5):
                k = (img, payload, s)
                v_target = float(target_dict[k][metric_name])
                v_ref = float(ref_dict[k][metric_name])
                d = v_target - v_ref
                deltas.append(d)
                all_case_deltas.append(d)
            mean_d = np.mean(deltas)
            std_d = np.std(deltas, ddof=1) if len(deltas) > 1 else 0.0
            results_by_img_pay[(img, payload)] = {
                'mean': mean_d,
                'std': std_d,
                'deltas': deltas,
                'up': sum(1 for d in deltas if d > 1e-6),
                'down': sum(1 for d in deltas if d < -1e-6),
                'same': sum(1 for d in deltas if abs(d) <= 1e-6)
            }
    return results_by_img_pay, np.array(all_case_deltas)

# Run analyses
h1a_v0_psnr, d_h1a_v0_all_psnr = analyze_deltas(h1a, v0, 'PSNR')
h1b_v0_psnr, d_h1b_v0_all_psnr = analyze_deltas(h1b, v0, 'PSNR')
h1b_h1a_psnr, d_h1b_h1a_all_psnr = analyze_deltas(h1b, h1a, 'PSNR')

h1a_v0_ssim, d_h1a_v0_all_ssim = analyze_deltas(h1a, v0, 'SSIM')
h1b_v0_ssim, d_h1b_v0_all_ssim = analyze_deltas(h1b, v0, 'SSIM')
h1b_h1a_ssim, d_h1b_h1a_all_ssim = analyze_deltas(h1b, h1a, 'SSIM')

print("\n" + "="*80)
print("STATISTICAL TESTING (PSNR: H1a - V0)")
print("="*80)

def run_stats(all_deltas, img_pay_means, label):
    print(f"\n--- Statistical Tests for {label} ---")
    
    # Unit 1: Per-case (n=50)
    n_cases = len(all_deltas)
    mean_pooled = np.mean(all_deltas)
    std_pooled = np.std(all_deltas, ddof=1)
    
    # Non-zero for sign test
    non_zero = all_deltas[all_deltas != 0.0]
    n_non_zero = len(non_zero)
    n_pos = np.sum(non_zero > 0)
    n_neg = np.sum(non_zero < 0)
    # Binomial two-sided test for sign test
    res_binom = stats.binomtest(n_pos, n_non_zero, p=0.5, alternative='two-sided')
    # Paired t-test against 0
    t_stat, t_pval = stats.ttest_1samp(all_deltas, 0.0)
    # Wilcoxon signed-rank
    w_stat, w_pval = stats.wilcoxon(non_zero, alternative='two-sided')
    
    print(f"(a) Unit Analisis Per-Kasus (n={n_cases}):")
    print(f"    Rata-rata: {mean_pooled:+.4f} dB, Simpangan Baku Pooled: {std_pooled:.4f} dB")
    print(f"    Kasus non-zero (tie dibuang): n={n_non_zero} (positif={n_pos}, negatif={n_neg})")
    print(f"    Uji Tanda (Binomial): p-value = {res_binom.pvalue:.4e} (k={n_pos}, n={n_non_zero})")
    print(f"    Paired t-test: t = {t_stat:.4f}, df = {n_cases-1}, p-value = {t_pval:.4e}")
    print(f"    Wilcoxon signed-rank: W = {w_stat:.1f}, p-value = {w_pval:.4e}")
    print("    [Catatan]: Asumsi independensi terlanggar karena 5 seed berasal dari citra yang sama.")

    # Unit 2: Per citra-payload (n=10) menggunakan rata-rata delta lintas seed
    n_cell = len(img_pay_means)
    mean_cells = np.mean(img_pay_means)
    std_cells = np.std(img_pay_means, ddof=1)
    
    nz_cells = img_pay_means[img_pay_means != 0.0]
    n_nz_cells = len(nz_cells)
    pos_cells = np.sum(nz_cells > 0)
    neg_cells = np.sum(nz_cells < 0)
    binom_cells = stats.binomtest(pos_cells, n_nz_cells, p=0.5, alternative='two-sided')
    t_cells, p_t_cells = stats.ttest_1samp(img_pay_means, 0.0)
    w_cells, p_w_cells = stats.wilcoxon(nz_cells, alternative='two-sided')
    
    print(f"\n(b) Unit Analisis Per Citra-Payload (n={n_cell}, rata-rata lintas 5 seed):")
    print(f"    Rata-rata: {mean_cells:+.4f} dB, Simpangan Baku Antar-Citra-Payload: {std_cells:.4f} dB")
    print(f"    Kasus non-zero (tie dibuang): n={n_nz_cells} (positif={pos_cells}, negatif={neg_cells})")
    print(f"    Uji Tanda (Binomial): p-value = {binom_cells.pvalue:.4e} (k={pos_cells}, n={n_nz_cells})")
    print(f"    Paired t-test: t = {t_cells:.4f}, df = {n_cell-1}, p-value = {p_t_cells:.4e}")
    print(f"    Wilcoxon signed-rank: W = {w_cells:.1f}, p-value = {p_w_cells:.4e}")

img_pay_means_h1a = np.array([h1a_v0_psnr[k]['mean'] for k in sorted(h1a_v0_psnr.keys())])
run_stats(d_h1a_v0_all_psnr, img_pay_means_h1a, "Delta PSNR H1a - V0")

img_pay_means_h1b = np.array([h1b_v0_psnr[k]['mean'] for k in sorted(h1b_v0_psnr.keys())])
run_stats(d_h1b_v0_all_psnr, img_pay_means_h1b, "Delta PSNR H1b - V0")

img_pay_means_diff = np.array([h1b_h1a_psnr[k]['mean'] for k in sorted(h1b_h1a_psnr.keys())])
run_stats(d_h1b_h1a_all_psnr, img_pay_means_diff, "Delta PSNR H1b - H1a")

# Detailed PSNR and SSIM reporting table
print("\n" + "="*80)
print("TABEL RINGKASAN PER CITRA-PAYLOAD (MEAN +/- STD LINTAS 5 SEED)")
print("="*80)

for p in payloads:
    print(f"\n--- Payload {p} bit ---")
    print(f"{'Image':12s} | {'dPSNR H1a-V0':18s} | {'dSSIM H1a-V0':16s} | {'dPSNR H1b-V0':18s} | {'dSSIM H1b-V0':16s} | {'dPSNR H1b-H1a':18s}")
    print("-" * 110)
    for img in images:
        k = (img, p)
        d_p_a = h1a_v0_psnr[k]
        d_s_a = h1a_v0_ssim[k]
        d_p_b = h1b_v0_psnr[k]
        d_s_b = h1b_v0_ssim[k]
        d_p_ba = h1b_h1a_psnr[k]
        print(f"{img:12s} | {d_p_a['mean']:+.4f} +/- {d_p_a['std']:.4f} | {d_s_a['mean']:+.6f} | {d_p_b['mean']:+.4f} +/- {d_p_b['std']:.4f} | {d_s_b['mean']:+.6f} | {d_p_ba['mean']:+.4f} +/- {d_p_ba['std']:.4f}")

# Counting H1b >= H1a
print("\n" + "="*80)
print("PERBANDINGAN H1b vs H1a (50 kasus)")
print("="*80)
h1b_ge_h1a = np.sum(d_h1b_h1a_all_psnr >= 0.0)
h1b_gt_h1a_strict = np.sum(d_h1b_h1a_all_psnr > 1e-6)
h1b_eq_h1a = np.sum(np.abs(d_h1b_h1a_all_psnr) <= 1e-6)
h1b_lt_h1a = np.sum(d_h1b_h1a_all_psnr < -1e-6)

h1b_sig_gt = np.sum(d_h1b_h1a_all_psnr >= 0.05)
h1b_sig_lt = np.sum(d_h1b_h1a_all_psnr <= -0.05)
h1b_within = np.sum(np.abs(d_h1b_h1a_all_psnr) < 0.05)

print(f"Kasus H1b >= H1a (seluruh): {h1b_ge_h1a}/50 ({h1b_ge_h1a/50*100:.1f}%)")
print(f"  - H1b > H1a (naik) : {h1b_gt_h1a_strict}/50")
print(f"  - H1b == H1a (sama): {h1b_eq_h1a}/50")
print(f"  - H1b < H1a (turun): {h1b_lt_h1a}/50")
print(f"\nDitinjau dengan Ambang Bermakna (0.05 dB):")
print(f"  - H1b lebih unggul >= +0.05 dB : {h1b_sig_gt} kasus")
print(f"  - H1a lebih unggul >= +0.05 dB : {h1b_sig_lt} kasus")
print(f"  - Selisih di dalam |dPSNR| < 0.05 dB (tidak terdeteksi perbedaan): {h1b_within} kasus ({h1b_within/50*100:.1f}%)")

# Timing comparison across V0, H1a, H1b
t_search_v0 = [float(r['time_search']) for r in v0.values()]
t_search_h1a = [float(r['time_search']) for r in h1a.values()]
t_search_h1b = [float(r['time_search']) for r in h1b.values()]

t_embed_v0 = [float(r['time_embed_total']) for r in v0.values()]
t_embed_h1a = [float(r['time_embed_total']) for r in h1a.values()]
t_embed_h1b = [float(r['time_embed_total']) for r in h1b.values()]

print("\n" + "="*80)
print("PERBANDINGAN TIGA ARAH WAKTU KOMPUTASI")
print("="*80)
print(f"Waktu Pencarian Parameter (t_search):")
print(f"  V0  : {np.mean(t_search_v0):.3f} +/- {np.std(t_search_v0, ddof=1):.3f} s (median: {np.median(t_search_v0):.3f} s)")
print(f"  H1a : {np.mean(t_search_h1a):.3f} +/- {np.std(t_search_h1a, ddof=1):.3f} s (median: {np.median(t_search_h1a):.3f} s) [rasio vs V0: {np.mean(t_search_h1a)/np.mean(t_search_v0):.2f}x]")
print(f"  H1b : {np.mean(t_search_h1b):.3f} +/- {np.std(t_search_h1b, ddof=1):.3f} s (median: {np.median(t_search_h1b):.3f} s) [rasio vs V0: {np.mean(t_search_h1b)/np.mean(t_search_v0):.2f}x, hemat vs H1a: {(1 - np.mean(t_search_h1b)/np.mean(t_search_h1a))*100:.1f}%]")

print(f"\nWaktu Embedding Total (t_embed):")
print(f"  V0  : {np.mean(t_embed_v0):.3f} +/- {np.std(t_embed_v0, ddof=1):.3f} s (median: {np.median(t_embed_v0):.3f} s)")
print(f"  H1a : {np.mean(t_embed_h1a):.3f} +/- {np.std(t_embed_h1a, ddof=1):.3f} s (median: {np.median(t_embed_h1a):.3f} s) [selisih: {np.mean(t_embed_h1a)-np.mean(t_embed_v0):+.3f} s]")
print(f"  H1b : {np.mean(t_embed_h1b):.3f} +/- {np.std(t_embed_h1b, ddof=1):.3f} s (median: {np.median(t_embed_h1b):.3f} s) [selisih: {np.mean(t_embed_h1b)-np.mean(t_embed_v0):+.3f} s]")
