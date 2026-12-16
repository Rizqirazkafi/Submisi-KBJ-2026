import csv
import glob
import numpy as np

v0_records = {}
for p in sorted(glob.glob('results/proposed/V0_seed*.csv')):
    with open(p) as f:
        for r in csv.DictReader(f):
            key = (r['image'], int(r['payload_target']), int(r['seed']))
            v0_records[key] = r

h1a_records = {}
for p in sorted(glob.glob('results/proposed/H1a_seed*.csv')):
    with open(p) as f:
        for r in csv.DictReader(f):
            key = (r['image'], int(r['payload_target']), int(r['seed']))
            h1a_records[key] = r

print(f"Total V0 records: {len(v0_records)}")
print(f"Total H1a records: {len(h1a_records)}")

# 1. msg_hash check
all_hash_matched = True
for key, r_h1a in h1a_records.items():
    r_v0 = v0_records[key]
    if r_h1a['msg_hash'] != r_v0['msg_hash']:
        all_hash_matched = False
        print(f"HASH MISMATCH on {key}!")
print(f"msg_hash match across 50 runs: {'100% IDENTICAL (50/50)' if all_hash_matched else 'FAILED'}")

# 2. Capacity check
v0_valid = sum(1 for r in v0_records.values() if int(r['capacity']) >= int(r['payload_target']) - 4)
h1a_valid = sum(1 for r in h1a_records.values() if int(r['capacity']) >= int(r['payload_target']) - 4)
print(f"Valid capacity V0:  {v0_valid}/50 ({v0_valid/50*100:.1f}%)")
print(f"Valid capacity H1a: {h1a_valid}/50 ({h1a_valid/50*100:.1f}%)")

# 3. Delta PSNR analysis per payload and image
images = sorted(list(set(k[0] for k in v0_records.keys())))
payloads = [10000, 20000]

for payload in payloads:
    print(f"\n==================== PAYLOAD {payload} BIT ====================")
    payload_deltas_all = []
    up_total, down_total, same_total = 0, 0, 0
    for img in images:
        deltas = []
        for s in range(5):
            key = (img, payload, s)
            v0_p = float(v0_records[key]['PSNR'])
            h1a_p = float(h1a_records[key]['PSNR'])
            d = h1a_p - v0_p
            deltas.append(d)
            payload_deltas_all.append(d)
            if d > 0.0001:
                up_total += 1
            elif d < -0.0001:
                down_total += 1
            else:
                same_total += 1
        mean_d = np.mean(deltas)
        std_d = np.std(deltas, ddof=1) if len(deltas) > 1 else 0.0
        up = sum(1 for d in deltas if d > 0.0001)
        down = sum(1 for d in deltas if d < -0.0001)
        same = sum(1 for d in deltas if abs(d) <= 0.0001)
        sig_flag = " (MELEWATI 0.05 dB)" if abs(mean_d) >= 0.05 else ""
        print(f"{img:14s}: dPSNR = {mean_d:+.4f} +/- {std_d:.4f} dB{sig_flag:20s} | naik={up}, turun={down}, sama={same} | deltas={[round(x, 4) for x in deltas]}")
    mean_all = np.mean(payload_deltas_all)
    std_all = np.std(payload_deltas_all, ddof=1)
    print(f"RATA-RATA KESELURUHAN ({payload}): {mean_all:+.4f} +/- {std_all:.4f} dB | naik={up_total}, turun={down_total}, sama={same_total}")

# 4. Tabel (n*, t*) per layer (Seed 0)
print("\n==================== TABEL (n*, t*) PER LAYER H1a (SEED 0) ====================")
print(f"{'Image':12s} | {'Payload':7s} | {'Layer 1':10s} | {'Layer 2':10s} | {'Layer 3':10s} | {'Layer 4':10s} | {'Perubahan vs L1'}")
print("-" * 85)
with open('results/proposed/H1a_seed0.csv') as f:
    for r in csv.DictReader(f):
        n_vals = r['n_star_per_layer'].split(';')
        t_vals = r['t_star_per_layer'].split(';')
        pairs = [f"({n},{t})" for n, t in zip(n_vals, t_vals)]
        diff_from_l1 = [f"L{lvl+1}:{pairs[lvl]}" for lvl in range(1, 4) if pairs[lvl] != pairs[0]]
        diff_str = ", ".join(diff_from_l1) if diff_from_l1 else "Identik (semua layer sama)"
        img = r['image']
        pay = r['payload_target']
        print(f"{img:12s} | {pay:7s} | {pairs[0]:10s} | {pairs[1]:10s} | {pairs[2]:10s} | {pairs[3]:10s} | {diff_str}")

# 5. Frekuensi variasi per-layer lintas 50 kasus
diff_cases = 0
for key, r in h1a_records.items():
    n_vals = r['n_star_per_layer'].split(';')
    t_vals = r['t_star_per_layer'].split(';')
    pairs = [f"({n},{t})" for n, t in zip(n_vals, t_vals)]
    if any(p != pairs[0] for p in pairs[1:]):
        diff_cases += 1
print(f"\nKasus di mana Layer 2-4 memilih (n*, t*) berbeda dari Layer 1: {diff_cases}/50 kasus ({diff_cases/50*100:.1f}%)")

# 6. Perbandingan Waktu
t_search_v0 = [float(r['time_search']) for r in v0_records.values()]
t_search_h1a = [float(r['time_search']) for r in h1a_records.values()]
t_embed_v0 = [float(r['time_embed_total']) for r in v0_records.values()]
t_embed_h1a = [float(r['time_embed_total']) for r in h1a_records.values()]

print(f"\nWaktu Pencarian Parameter:")
print(f"  V0  (Layer 1 saja) : {np.mean(t_search_v0):.3f} +/- {np.std(t_search_v0, ddof=1):.3f} detik (median: {np.median(t_search_v0):.3f} s)")
print(f"  H1a (Semua 4 layer): {np.mean(t_search_h1a):.3f} +/- {np.std(t_search_h1a, ddof=1):.3f} detik (median: {np.median(t_search_h1a):.3f} s)")
print(f"  Rasio kenaikan waktu pencarian: {np.mean(t_search_h1a)/np.mean(t_search_v0):.2f}x")

print(f"\nWaktu Embedding Total:")
print(f"  V0 : {np.mean(t_embed_v0):.3f} +/- {np.std(t_embed_v0, ddof=1):.3f} detik (median: {np.median(t_embed_v0):.3f} s)")
print(f"  H1a: {np.mean(t_embed_h1a):.3f} +/- {np.std(t_embed_h1a, ddof=1):.3f} detik (median: {np.median(t_embed_h1a):.3f} s)")
print(f"  Tambahan waktu embedding: {np.mean(t_embed_h1a) - np.mean(t_embed_v0):+.3f} detik")
