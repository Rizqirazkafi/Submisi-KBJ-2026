# Full-factorial experiment (224,000 runs): python run_factorial.py [--quick] [--workers N] [--ssim] [--summary]
import argparse
import itertools
import os
import random
import sys
import time
from multiprocessing import get_context

import cv2
import numpy as np
import pandas as pd
from skimage.metrics import structural_similarity

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)
from Utility.Convert import bin2hex, dec2bin, hex2bin   # noqa: E402
from Utility.Huffman import huffman_compress            # noqa: E402


# ---- Factors: every combination is run
GENERATORS = ['random (MT19937)', 'NumPy RandomState (MT19937)', 'NumPy PCG64 (default_rng)',
              'NumPy PCG64DXSM', 'NumPy MT19937', 'NumPy Philox', 'NumPy SFC64']
SEEDS = [0, 2, 42, 1234, 1,
         39608, 115642, 158837, 219818, 267661, 272940, 320732, 477956,
         505759, 507898, 554403, 582822, 819216, 884842, 974224]
IMAGES = {'Baboon': 'Images/Baboon.tiff', 'Peppers': 'Images/Pepper.tiff',
          'Barbara': 'Images/Barbara.tiff', 'Goldhill': 'Images/Goldhill.tiff',
          'CT-Chest': 'Images-dicom/CT-Chest.tiff', 'XRay-Chest': 'Images-dicom/XRay-Chest.tiff',
          'CT-Abdomen': 'Images-dicom/CT-Abdomen.tiff', 'MRI-Brain': 'Images-dicom/MRI-Brain.tiff'}
PAYLOADS = [1, 10, 50, 100]                      # kb
MESSAGES = ['biner-1', 'biner-2', 'biner-3', 'biner-4', 'biner-5',
            'teks-1', 'teks-2', 'teks-3', 'teks-4', 'teks-5']
KS = [1, 2, 3, 4, 5]

N_PIXELS = 512 * 512
PERMS = np.array(list(itertools.permutations(range(4))))   # the 24 orders of the 4 stego values
PERMS_BACK = np.argsort(PERMS, axis=1)                      # their inverses (for decryption)
KEYS = {}                                                   # (generator, seed) -> (key_bin, key_perm)
WITH_SSIM = False


# ---- Quality metrics (same as the notebooks)
def psnr(cover, stego):
    mse = np.mean((cover - stego) ** 2)
    if abs(mse) < 1e-9:
        return 100
    return 20 * np.log10(255.0 / np.sqrt(mse))


def mse(cover, stego):
    return np.square(np.subtract(np.uint8(cover), np.uint8(stego))).mean()


def ssim(cover, stego):
    return structural_similarity(np.uint8(cover.reshape(512, 512)), np.uint8(stego.reshape(512, 512)))


def metrics(cover, stegos):
    psnrs = [psnr(cover, s) for s in stegos]
    ssims = [ssim(cover, s) for s in stegos] if WITH_SSIM else [np.nan]
    return {'PSNR': np.mean(psnrs), 'PSNR_min': min(psnrs), 'PSNR_max': max(psnrs),
            'SSIM': np.mean(ssims), 'MSE': np.mean([mse(cover, s) for s in stegos])}


# ---- Read the cover image and the message as a bit string
def read_data(image, payload, message):
    kind, number = message.split('-')
    img = cv2.imread(IMAGES[image], cv2.IMREAD_GRAYSCALE)
    text = open(f'Payloads-variasi/{kind}-{payload}Kb-{number}.txt').read()
    if kind == 'biner':
        bits = text.replace('\t', '')                                 # file of 0/1
    else:
        bits = ''.join(dec2bin(ord(ch), bit=8) for ch in text)        # 8 bits per character
    return img, bits


# ---- Huffman compression and the ABCD block
def huffman_abcd(bits):
    encoded, codes = huffman_compress(bin2hex(bits))
    dictionary = ''.join(hex2bin(h, bit=4) + dec2bin(len(c), bit=4) + c for h, c in codes.items())
    A = dec2bin(len(dictionary), bit=8)
    C = dec2bin(len(encoded), bit=32)
    return A + dictionary + C + encoded


# ---- Embedding: one (k+1)-bit symbol per valid pixel -> four stego images
def bounds(k):
    return 3 * 2 ** (k - 2), 256 - 3 * 2 ** (k - 2)


def embed(img, data, k):
    l = k + 1
    data += '0' * ((l - len(data) % l) % l)
    symbols = np.array([int(data[i:i + l], 2) for i in range(0, len(data), l)])

    cover = np.int16(img.flatten())
    g = cover // 2 ** (8 - k)
    d = symbols - g[:len(symbols)] - 2 ** (k - 1)
    d1, d2 = np.floor(d / 2), np.floor(d / -2)
    changes = [np.floor(d1 / 2), np.floor(d2 / 2), np.ceil(d1 / 2), np.ceil(d2 / 2)]   # d3, d4, d5, d6

    low, high = bounds(k)
    used = np.flatnonzero((cover > low) & (cover < high))[:len(symbols)]
    stegos = []
    for change in changes:
        stego = cover.copy()
        stego[used] += change.astype(np.int16)
        stegos.append(stego)
    return cover, symbols, stegos


# ---- Keys: count random integers in 0..high from one generator and seed
def make_key(generator, seed, count, high):
    if generator == 'random (MT19937)':
        random.seed(seed)
        return np.array([random.randint(0, high) for _ in range(count)], dtype=np.int8)
    if generator == 'NumPy RandomState (MT19937)':
        return np.random.RandomState(seed).randint(0, high + 1, count).astype(np.int8)
    bitgen = {'NumPy PCG64 (default_rng)': np.random.PCG64, 'NumPy PCG64DXSM': np.random.PCG64DXSM,
              'NumPy MT19937': np.random.MT19937, 'NumPy Philox': np.random.Philox,
              'NumPy SFC64': np.random.SFC64}[generator]
    return np.random.Generator(bitgen(seed)).integers(0, high + 1, count).astype(np.int8)


def make_all_keys():
    for generator in GENERATORS:
        for seed in SEEDS:
            key_bin = make_key(generator, seed, 4 * N_PIXELS, 1).reshape(4, N_PIXELS)   # IRJT-Secure
            key_perm = make_key(generator, seed, N_PIXELS, 23)                          # permutation
            KEYS[generator, seed] = (key_bin, key_perm)


# ---- Encryption: proposed permutation and original +1 (with its bug: stego4 uses key_bin[1])
def permute(stegos, key_perm):
    return list(np.take_along_axis(np.array(stegos), PERMS[key_perm].T, axis=0))


def unpermute(stegos, key_perm):
    return list(np.take_along_axis(np.array(stegos), PERMS_BACK[key_perm].T, axis=0))


def encrypt_irjt(stegos, key_bin):
    s1, s2, s3, s4 = (s.copy() for s in stegos)
    for stego, bits in ((s1, key_bin[0]), (s2, key_bin[1]), (s3, key_bin[2]), (s4, key_bin[1])):
        allowed = (s1 < 255) | ~((s1 == s2) & (s2 == s3) & (s3 == s4))
        stego += bits * allowed
    return [s1, s2, s3, s4]


# ---- Extraction: cover and symbols back from the four stego images
def extract(stegos, k):
    s1, s2, s3, s4 = stegos
    cover = np.ceil((s1 + s2 + s3 + s4) / 4).astype(np.int64)
    g = cover // 2 ** (8 - k)

    low, high = bounds(k)
    used = np.zeros(cover.shape, bool)
    for s in stegos:
        used |= (low < s) & (s < high)

    c = cover[used]
    d = ((s1[used] - c) + (s3[used] - c)) - ((s2[used] - c) + (s4[used] - c))
    return cover, d + g[:len(d)] + 2 ** (k - 1)


# ---- One configuration (image, payload, message, k): embed once, then try every key
def run_config(config):
    image, payload, message, k = config
    img, bits = read_data(image, payload, message)
    cover, symbols, stegos = embed(img, huffman_abcd(bits), k)

    info = {'image': image, 'payload_kb': payload, 'message': message, 'k': k, 'n_symbols': len(symbols)}
    rows = [{**info, 'scheme': 'No encryption', 'generator': '-', 'seed': -1,
             **metrics(cover, stegos), 'recovered': True}]

    for (generator, seed), (key_bin, key_perm) in KEYS.items():
        key = {'generator': generator, 'seed': seed}

        rows.append({**info, 'scheme': 'IRJT-Secure (+1)', **key,
                     **metrics(cover, encrypt_irjt(stegos, key_bin)), 'recovered': np.nan})

        encrypted = permute(stegos, key_perm)
        cover_out, symbols_out = extract(unpermute(encrypted, key_perm), k)
        recovered = bool((cover_out == cover).all() and (symbols_out[:len(symbols)] == symbols).all())
        rows.append({**info, 'scheme': 'Permutation', **key,
                     **metrics(cover, encrypted), 'recovered': recovered})
    return rows


# ---- Summary: recovery, mean PSNR per k, eta squared per factor, key ranking
def summary(path):
    df = pd.read_csv(path)
    perm = df[df.scheme == 'Permutation']
    irjt = df[df.scheme == 'IRJT-Secure (+1)']
    config_cols = ['image', 'payload_kb', 'message', 'k']

    print(f'\nfile: {path}')
    print(f'permutation runs: {len(perm):,} | data and cover recovered: {int(perm.recovered.sum()):,} of {len(perm):,}')

    both = perm.merge(irjt[config_cols + ['generator', 'seed', 'PSNR']],
                      on=config_cols + ['generator', 'seed'], suffixes=('', '_irjt'))
    gain = both.PSNR - both.PSNR_irjt
    print(f'permutation PSNR > IRJT-Secure PSNR in {(gain > 0).sum():,} of {len(both):,} runs '
          f'(gain {gain.min():.2f} to {gain.max():.2f} dB)')

    print('\nmean PSNR (dB) by k:')
    print(df.groupby(['k', 'scheme']).PSNR.mean().unstack('scheme').round(3).to_string())

    print('\nshare of the PSNR variance explained by each factor (eta squared, %):')
    total = ((perm.PSNR - perm.PSNR.mean()) ** 2).sum()
    factors = [f for f in ['payload_kb', 'k', 'image', 'message', 'generator', 'seed'] if perm[f].nunique() > 1]
    eta = {f: (perm.groupby(f).PSNR.transform('mean') - perm.PSNR.mean()).pow(2).sum() / total * 100
           for f in factors}
    for f, value in sorted(eta.items(), key=lambda x: -x[1]):
        print(f'  {f:<11} {value:8.4f}')

    deviation = (perm.PSNR - perm.groupby(config_cols).PSNR.transform('mean')) * 1000
    ranking = deviation.groupby([perm.generator, perm.seed]).agg(['mean', 'std'])
    ranking = ranking.sort_values('mean', ascending=False)
    print(f'\ngenerator-seed pairs ranked by mean PSNR difference (10^-3 dB), {len(ranking)} pairs:')
    shown = ranking if len(ranking) <= 7 else pd.concat([ranking.head(5), ranking.tail(2)])   # top 5 + bottom 2
    print(shown.round(3).to_string())


# ---- Main: choose the factors, skip finished configurations, run in parallel, save to CSV
if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--quick', action='store_true', help='small test run')
    parser.add_argument('--workers', type=int, default=4, help='number of processes')
    parser.add_argument('--ssim', action='store_true', help='also compute SSIM (much slower)')
    parser.add_argument('--out', help='output CSV file')
    parser.add_argument('--summary', action='store_true', help='only print the summary')
    args = parser.parse_args()

    if args.quick:
        GENERATORS, SEEDS = ['random (MT19937)', 'NumPy PCG64 (default_rng)'], [0, 554403]
        IMAGES = {name: IMAGES[name] for name in ('Baboon', 'CT-Chest')}
        PAYLOADS, MESSAGES, KS = [1], ['biner-1', 'teks-1'], [1, 3]
    out = args.out or ('factorial_quick.csv' if args.quick else 'factorial_results.csv')
    if args.summary:
        summary(out)
        sys.exit()
    WITH_SSIM = args.ssim

    configs = list(itertools.product(IMAGES, PAYLOADS, MESSAGES, KS))
    print(f'{len(GENERATORS) * len(SEEDS) * len(configs):,} permutation runs '
          f'({len(GENERATORS)} generators x {len(SEEDS)} seeds x {len(configs)} configurations)')

    done = set()
    if os.path.exists(out):
        done = set(map(tuple, pd.read_csv(out, usecols=['image', 'payload_kb', 'message', 'k'])
                       .drop_duplicates().values.tolist()))
    todo = [c for c in configs if c not in done]
    print(f'{len(done)} configurations already done, {len(todo)} to run')

    start = time.time()
    make_all_keys()
    print(f'{len(KEYS)} keys made in {time.time() - start:.0f} s')

    start = time.time()
    with get_context('fork').Pool(args.workers) as pool:      # fork: the workers share KEYS
        for i, rows in enumerate(pool.imap_unordered(run_config, todo), 1):
            pd.DataFrame(rows).to_csv(out, mode='a', header=not os.path.exists(out), index=False)
            if i % max(1, len(todo) // 50) == 0 or i == len(todo):
                minutes = (time.time() - start) / 60
                print(f'{i}/{len(todo)}  {minutes:.1f} min, about {minutes / i * (len(todo) - i):.1f} min left',
                      flush=True)
    summary(out)
