#!/usr/bin/env python3
"""Check fallback frequency across all seeds 1 to 4 for V0, H1a, H1b.

Instruments select_calculate_predicted to log fallback occurrences (BACC == -inf).
Combined with existing seed 0 results to provide complete 5-seed fallback statistics.
"""

import sys
from pathlib import Path
import numpy as np

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR / "src"))
sys.path.insert(0, str(ROOT_DIR))

import maf_ppvo.embed as embed_mod
from maf_ppvo.embed import embed_data
from maf_ppvo.io_utils import imread_double
from maf_ppvo.config import AblationConfig

IMAGES = ["Airplane.bmp", "Baboon.bmp", "Barbara.bmp", "Boat.bmp", "Peppers.bmp"]
PAYLOADS = [10000, 20000]
SEEDS = [1, 2, 3, 4]

def get_message(image_name: str, payload: int, seed: int):
    img_idx = IMAGES.index(image_name) if image_name in IMAGES else 0
    combined_seed = int((seed * 1000003) ^ (img_idx * 1009) ^ int(payload)) & 0xFFFFFFFF
    rng = np.random.default_rng(combined_seed)
    pylod = int(np.ceil(payload / 4.0))
    return [
        rng.integers(0, 2, size=pylod + 2, dtype=np.int64).astype(np.float64)
        for _ in range(4)
    ]

orig_select = embed_mod.select_calculate_predicted
tracking_log = []

def tracking_select(*args, **kwargs):
    bn, btp, bacc = orig_select(*args, **kwargs)
    is_fallback = (bacc == -np.inf)
    tracking_log.append({
        'method': tracking_select.current_method,
        'image': tracking_select.current_image,
        'payload': tracking_select.current_payload,
        'seed': tracking_select.current_seed,
        'layer': tracking_select.current_layer,
        'bn': bn, 'btp': btp, 'bacc': bacc,
        'is_fallback': is_fallback
    })
    tracking_select.current_layer += 1
    return bn, btp, bacc

embed_mod.select_calculate_predicted = tracking_select

def main():
    print("=" * 80)
    print("CHECKING FALLBACK FREQUENCY ON SEEDS 1 TO 4 (V0, H1a, H1b)")
    print("=" * 80)

    for m_name, cfg in [
        ('V0', AblationConfig(layer_search='layer1')),
        ('H1a', AblationConfig(layer_search='all')),
        ('H1b', AblationConfig(layer_search='narrow', narrow_dn=8, narrow_dt=2))
    ]:
        tracking_select.current_method = m_name
        for p in PAYLOADS:
            tracking_select.current_payload = p
            for img_name in IMAGES:
                tracking_select.current_image = img_name
                I = imread_double(ROOT_DIR / "data" / "standard5" / img_name)
                for s in SEEDS:
                    tracking_select.current_seed = s
                    tracking_select.current_layer = 1
                    msg = get_message(img_name, p, s)
                    embed_data(I, p, msg=msg, config=cfg, use_numba=True)
                print(f"Done: {m_name:4s} | P={p:5d} | {img_name:12s} across seeds 1-4", flush=True)

    print("\n" + "=" * 80)
    print("RINGKASAN FALLBACK (SEEDS 1-4)")
    print("=" * 80)
    print(f"Total search calls recorded: {len(tracking_log)}")
    fb_entries = [e for e in tracking_log if e['is_fallback']]
    print(f"Total fallback events: {len(fb_entries)}")
    for e in fb_entries:
        print(f"  FALLBACK: {e['method']:4s} | {e['image']:12s} | P={e['payload']:5d} | Seed {e['seed']} | Layer {e['layer']} -> ({e['bn']}, {e['btp']}), BACC={e['bacc']}")

    print("\nRekapitulasi per Sel Citra-Payload:")
    for img in IMAGES:
        for p in PAYLOADS:
            sub = [e for e in tracking_log if e['image'] == img and e['payload'] == p]
            fb_v0 = [e['is_fallback'] for e in sub if e['method'] == 'V0']
            fb_h1a = [e['is_fallback'] for e in sub if e['method'] == 'H1a']
            fb_h1b = [e['is_fallback'] for e in sub if e['method'] == 'H1b']
            print(f"  {img:12s} P={p:5d} | V0 ({len(fb_v0)} calls, {sum(fb_v0)} FB) | H1a ({len(fb_h1a)} calls, {sum(fb_h1a)} FB) | H1b ({len(fb_h1b)} calls, {sum(fb_h1b)} FB)")

if __name__ == "__main__":
    main()
