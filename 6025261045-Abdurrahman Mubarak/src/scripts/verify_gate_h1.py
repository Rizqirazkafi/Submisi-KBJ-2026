"""Verification Gate for Proposed Method H1 (Layerwise parameter search).

1. Baseline validation (`layer_search="layer1"`):
   - 4 golden stego bit-identical (Barbara 10k, Airplane 10k, Airplane 20k, Boat 20k).
   - Numba vs Pure-Python equivalence on Barbara 10k (stego np.array_equal, PSNR equal).
   - Reversibility 100% (EER=0, cover recovered bit-identically).

2. H1a validation (`layer_search="all"`):
   - Reversible on Barbara 10,000 and Boat 20,000.
   - Numba vs Pure-Python equivalence (np.array_equal stego, identical recovery).

3. H1b validation (`layer_search="narrow"`):
   - Reversible on Barbara 10,000 and Boat 20,000.
   - Numba vs Pure-Python equivalence (np.array_equal stego, identical recovery).
"""

import sys
from pathlib import Path
import numpy as np
import scipy.io as sio

ROOT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT_DIR))

from maf_ppvo import embed_data, extract_data, imread_double
from maf_ppvo.config import AblationConfig
from run_experiments import load_matlab_test_multi_msgs

GOLDEN_STEGO_MAT = ROOT_DIR / "tests" / "golden" / "golden_full_stego.mat"
GOLDEN_MSGS_MAT = ROOT_DIR / "tests" / "golden" / "golden_rng_msgs.mat"
IMAGES_DIR = ROOT_DIR / "data" / "standard5"

golden = sio.loadmat(str(GOLDEN_STEGO_MAT))
rng_msgs = sio.loadmat(str(GOLDEN_MSGS_MAT))
test_msgs = load_matlab_test_multi_msgs(ROOT_DIR / "tests" / "golden")

print("=== 1. Baseline Verification Gate (layer_search='layer1') ===")
# Barbara 10k
I_barb = imread_double(IMAGES_DIR / "Barbara.bmp")
msg_barb = [m.reshape(-1) for m in rng_msgs["msgs_single_10k"][0]]
cfg_base = AblationConfig(layer_search="layer1")
perf_b, stego_b, side_b = embed_data(I_barb, 10000, msg=msg_barb, config=cfg_base, use_numba=True)
assert np.array_equal(stego_b, golden["stego_barb_10k"]), "Barbara 10k stego mismatch vs golden!"
rec_b, _ = extract_data(stego_b, side_b, use_numba=True)
assert np.array_equal(rec_b, I_barb), "Barbara 10k reversibility failed!"
print("  [OK] Barbara 10k (layer1): bit-identical to golden_full_stego.mat, 100% reversible")

# Airplane 10k
I_air = imread_double(IMAGES_DIR / "Airplane.bmp")
_, stego_a10, side_a10 = embed_data(I_air, 10000, msg=test_msgs[(0, 0)], config=cfg_base, use_numba=True)
assert np.array_equal(stego_a10, golden["stego_air_10k"]), "Airplane 10k stego mismatch vs golden!"
rec_a10, _ = extract_data(stego_a10, side_a10, use_numba=True)
assert np.array_equal(rec_a10, I_air), "Airplane 10k reversibility failed!"
print("  [OK] Airplane 10k (layer1): bit-identical to golden_full_stego.mat, 100% reversible")

# Airplane 20k
_, stego_a20, side_a20 = embed_data(I_air, 20000, msg=test_msgs[(0, 1)], config=cfg_base, use_numba=True)
assert np.array_equal(stego_a20, golden["stego_air_20k"]), "Airplane 20k stego mismatch vs golden!"
rec_a20, _ = extract_data(stego_a20, side_a20, use_numba=True)
assert np.array_equal(rec_a20, I_air), "Airplane 20k reversibility failed!"
print("  [OK] Airplane 20k (layer1): bit-identical to golden_full_stego.mat, 100% reversible")

# Boat 20k
I_boat = imread_double(IMAGES_DIR / "Boat.bmp")
_, stego_bt20, side_bt20 = embed_data(I_boat, 20000, msg=test_msgs[(3, 1)], config=cfg_base, use_numba=True)
assert np.array_equal(stego_bt20, golden["stego_boat_20k"]), "Boat 20k stego mismatch vs golden!"
rec_bt20, _ = extract_data(stego_bt20, side_bt20, use_numba=True)
assert np.array_equal(rec_bt20, I_boat), "Boat 20k reversibility failed!"
print("  [OK] Boat 20k (layer1): bit-identical to golden_full_stego.mat, 100% reversible")

# Numba vs Pure Python on Barbara 10k
perf_py, stego_py, side_py = embed_data(I_barb, 10000, msg=msg_barb, config=cfg_base, use_numba=False)
assert np.array_equal(stego_b, stego_py), "Numba vs Python stego mismatch on Barbara 10k baseline!"
rec_py, _ = extract_data(stego_py, side_py, use_numba=False)
assert np.array_equal(rec_py, I_barb), "Python extraction failed on Barbara 10k baseline!"
print("  [OK] Numba == Pure Python on Barbara 10k baseline: bit-identical stego and cover recovery")

print("\n=== 2. H1a ('all' full layerwise search) Verification Gate ===")
cfg_all = AblationConfig(layer_search="all")
# Barbara 10k
p_nb, s_nb, side_nb = embed_data(I_barb, 10000, msg=msg_barb, config=cfg_all, use_numba=True)
p_py, s_py, side_py = embed_data(I_barb, 10000, msg=msg_barb, config=cfg_all, use_numba=False)
assert np.array_equal(s_nb, s_py), "H1a Numba vs Python stego mismatch on Barbara 10k!"
rec_nb, _ = extract_data(s_nb, side_nb, use_numba=True)
rec_py, _ = extract_data(s_py, side_py, use_numba=False)
assert np.array_equal(rec_nb, I_barb), "H1a Numba reversibility failed on Barbara 10k!"
assert np.array_equal(rec_py, I_barb), "H1a Python reversibility failed on Barbara 10k!"
print(f"  [OK] Barbara 10k (all): PSNR={p_nb[2, 0]:.4f} dB, n*={side_nb.stats['n_star_per_layer']}, t*={side_nb.stats['t_star_per_layer']}, 100% reversible, Numba==Py")

# Boat 20k
msg_boat_20k = test_msgs[(3, 1)]
p_nb, s_nb, side_nb = embed_data(I_boat, 20000, msg=msg_boat_20k, config=cfg_all, use_numba=True)
p_py, s_py, side_py = embed_data(I_boat, 20000, msg=msg_boat_20k, config=cfg_all, use_numba=False)
assert np.array_equal(s_nb, s_py), "H1a Numba vs Python stego mismatch on Boat 20k!"
rec_nb, _ = extract_data(s_nb, side_nb, use_numba=True)
rec_py, _ = extract_data(s_py, side_py, use_numba=False)
assert np.array_equal(rec_nb, I_boat), "H1a Numba reversibility failed on Boat 20k!"
assert np.array_equal(rec_py, I_boat), "H1a Python reversibility failed on Boat 20k!"
print(f"  [OK] Boat 20k (all): PSNR={p_nb[2, 0]:.4f} dB, n*={side_nb.stats['n_star_per_layer']}, t*={side_nb.stats['t_star_per_layer']}, 100% reversible, Numba==Py")

print("\n=== 3. H1b ('narrow' layerwise search) Verification Gate ===")
cfg_nar = AblationConfig(layer_search="narrow", narrow_dn=8, narrow_dt=2)
# Barbara 10k
p_nb, s_nb, side_nb = embed_data(I_barb, 10000, msg=msg_barb, config=cfg_nar, use_numba=True)
p_py, s_py, side_py = embed_data(I_barb, 10000, msg=msg_barb, config=cfg_nar, use_numba=False)
assert np.array_equal(s_nb, s_py), "H1b Numba vs Python stego mismatch on Barbara 10k!"
rec_nb, _ = extract_data(s_nb, side_nb, use_numba=True)
rec_py, _ = extract_data(s_py, side_py, use_numba=False)
assert np.array_equal(rec_nb, I_barb), "H1b Numba reversibility failed on Barbara 10k!"
assert np.array_equal(rec_py, I_barb), "H1b Python reversibility failed on Barbara 10k!"
print(f"  [OK] Barbara 10k (narrow): PSNR={p_nb[2, 0]:.4f} dB, n*={side_nb.stats['n_star_per_layer']}, t*={side_nb.stats['t_star_per_layer']}, 100% reversible, Numba==Py")

# Boat 20k
p_nb, s_nb, side_nb = embed_data(I_boat, 20000, msg=msg_boat_20k, config=cfg_nar, use_numba=True)
p_py, s_py, side_py = embed_data(I_boat, 20000, msg=msg_boat_20k, config=cfg_nar, use_numba=False)
assert np.array_equal(s_nb, s_py), "H1b Numba vs Python stego mismatch on Boat 20k!"
rec_nb, _ = extract_data(s_nb, side_nb, use_numba=True)
rec_py, _ = extract_data(s_py, side_py, use_numba=False)
assert np.array_equal(rec_nb, I_boat), "H1b Numba reversibility failed on Boat 20k!"
assert np.array_equal(rec_py, I_boat), "H1b Python reversibility failed on Boat 20k!"
print(f"  [OK] Boat 20k (narrow): PSNR={p_nb[2, 0]:.4f} dB, n*={side_nb.stats['n_star_per_layer']}, t*={side_nb.stats['t_star_per_layer']}, 100% reversible, Numba==Py")

print("\n>>> ALL VERIFICATION GATE CHECKS FOR H1 PASSED SUCCESSFULLY! <<<")
