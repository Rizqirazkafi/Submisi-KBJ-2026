#!/usr/bin/env python3
"""Single-session interleaved benchmark for V0, H1a, H1b timing.

Images: Airplane.bmp, Baboon.bmp, Boat.bmp
Payload: 10,000 bits
Seed: 0 (golden MATLAB rng(0))
Order: Interleaved (V0, H1a, H1b, V0, H1a, H1b, V0, H1a, H1b) across 3 repetitions.
Reports median time_search and time_embed_total per image and overall.
"""

from pathlib import Path
import sys
import time
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR))

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double
from scripts.run_proposed_h1 import load_golden_messages, get_deterministic_message, DEFAULT_IMAGES

BENCH_IMAGES = ["Airplane.bmp", "Baboon.bmp", "Boat.bmp"]
PAYLOAD = 10000
SEED = 0
REPETITIONS = 3

METHODS = {
    "V0": AblationConfig(layer_search="layer1"),
    "H1a": AblationConfig(layer_search="all"),
    "H1b": AblationConfig(layer_search="narrow", narrow_dn=8, narrow_dt=2),
}

def main():
    images_dir = ROOT_DIR / "data" / "standard5"
    golden_dir = ROOT_DIR / "tests" / "golden"
    golden_msgs = load_golden_messages(golden_dir)

    # Warmup Numba once on small data
    print("Warming up Numba kernels...")
    dummy_img = imread_double(images_dir / "Airplane.bmp")
    dummy_msg = get_deterministic_message(golden_msgs, "Airplane.bmp", 1000, 0, DEFAULT_IMAGES)
    embed_data(dummy_img, 1000, msg=dummy_msg, use_numba=True, config=METHODS["V0"])
    print("Warmup complete.\n")

    # Storage: raw_records[(img, method)] = list of (time_search, time_embed_total)
    raw_records = { (img, m): [] for img in BENCH_IMAGES for m in METHODS }

    print(f"=== Starting Interleaved Benchmark (3 Repetitions, Single Session) ===")
    print(f"Images: {BENCH_IMAGES}")
    print(f"Payload: {PAYLOAD} bits, Seed: {SEED}")
    print(f"Order: Interleaved V0 -> H1a -> H1b per repetition\n")

    for rep in range(1, REPETITIONS + 1):
        print(f"--- Repetition {rep}/{REPETITIONS} ---")
        for img_name in BENCH_IMAGES:
            img_path = images_dir / img_name
            I = imread_double(img_path)
            msg_arg = get_deterministic_message(golden_msgs, img_name, PAYLOAD, SEED, DEFAULT_IMAGES)

            for method_name, config in METHODS.items():
                t0 = time.perf_counter()
                perf, stego, side = embed_data(I, PAYLOAD, msg=msg_arg, use_numba=True, config=config)
                t_embed = time.perf_counter() - t0
                t_search = side.stats.get("time_search_total", 0.0)

                # Reversibility sanity check
                rec, ext = extract_data(stego, side, use_numba=True, config=config)
                assert np.array_equal(rec, I), f"Reversibility failed for {img_name} {method_name}!"

                raw_records[(img_name, method_name)].append((t_search, t_embed))
                print(f"  Rep {rep} | {img_name:12s} | {method_name:4s} | t_search={t_search:.4f}s | t_embed={t_embed:.4f}s")

    print("\n" + "="*80)
    print("HASIL BENCHMARK WAKTU SATU SESI (MEDIAN DARI 3 REPETISI)")
    print("="*80)
    print(f"{'Image':12s} | {'Metode':6s} | {'t_search Median':15s} | {'t_search Runs (s)':22s} | {'t_embed Median':15s} | {'t_embed Runs (s)':22s}")
    print("-" * 105)

    summary_medians = { m: {'search': [], 'embed': []} for m in METHODS }

    for img_name in BENCH_IMAGES:
        for m in METHODS:
            runs = raw_records[(img_name, m)]
            searches = [r[0] for r in runs]
            embeds = [r[1] for r in runs]
            med_s = float(np.median(searches))
            med_e = float(np.median(embeds))
            summary_medians[m]['search'].append(med_s)
            summary_medians[m]['embed'].append(med_e)
            s_str = f"[{searches[0]:.3f}, {searches[1]:.3f}, {searches[2]:.3f}]"
            e_str = f"[{embeds[0]:.3f}, {embeds[1]:.3f}, {embeds[2]:.3f}]"
            print(f"{img_name:12s} | {m:6s} | {med_s:10.4f} s    | {s_str:22s} | {med_e:10.4f} s    | {e_str:22s}")
        print("-" * 105)

    print("\nRATA-RATA MEDIAN LINTAS 3 CITRA:")
    for m in METHODS:
        avg_s = np.mean(summary_medians[m]['search'])
        avg_e = np.mean(summary_medians[m]['embed'])
        print(f"  {m:4s}: t_search = {avg_s:.4f} s, t_embed_total = {avg_e:.4f} s")

    print("\nRASIO DAN SELISIH RELATIF TERHADAP V0:")
    v0_s = np.mean(summary_medians['V0']['search'])
    v0_e = np.mean(summary_medians['V0']['embed'])
    for m in ['H1a', 'H1b']:
        cur_s = np.mean(summary_medians[m]['search'])
        cur_e = np.mean(summary_medians[m]['embed'])
        print(f"  {m:4s} vs V0:")
        print(f"    - Waktu pencarian: {cur_s/v0_s:.2f}x ({cur_s - v0_s:+.4f} s)")
        print(f"    - Waktu embedding : {cur_e/v0_e:.2f}x ({cur_e - v0_e:+.4f} s)")

    h1a_s = np.mean(summary_medians['H1a']['search'])
    h1b_s = np.mean(summary_medians['H1b']['search'])
    print(f"\nH1b vs H1a (Penghematan Pencarian):")
    print(f"    - Waktu pencarian H1b: {(1.0 - h1b_s/h1a_s)*100:.1f}% lebih cepat dari H1a ({h1b_s - h1a_s:+.4f} s)")

if __name__ == "__main__":
    main()
