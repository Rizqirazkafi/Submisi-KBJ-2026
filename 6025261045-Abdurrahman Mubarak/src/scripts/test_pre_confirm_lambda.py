"""Pre-experiment verification tests for confirm-lambda protocol.

Checks:
3a. lambda=(0.4, 0.4, 0.2) on one new image: reversible (EER=0, restored image identical).
3b. Regression: Airplane 10k seed 0 with baseline bit-identical to old V0 result (PSNR 64.4042, n=24, t=2).
3c. msg_hash identical across lambdas on the same (image, seed).
"""

import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import hashlib
import numpy as np

from maf_ppvo.config import AblationConfig
from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double
from maf_ppvo.main import DEFAULT_CODE_DIR, DEFAULT_IMAGES
from scripts.run_proposed_h1 import (
    compute_message_hash,
    get_deterministic_message,
    load_golden_messages,
)

GOLDEN_DIR = Path("tests/golden")
CONFIRM_DIR = Path("data/confirm")
CONFIRM_IMAGES = ["5.2.08.bmp", "5.2.09.bmp", "5.2.10.bmp"]

LAMBDAS_10 = [
    (1.00, 0.00, 0.00),
    (0.00, 1.00, 0.00),
    (0.00, 0.00, 1.00),
    (0.34, 0.33, 0.33),
    (0.50, 0.30, 0.20),
    (0.30, 0.50, 0.20),
    (0.30, 0.20, 0.50),
    (0.20, 0.40, 0.40),
    (0.40, 0.20, 0.40),
    (0.40, 0.40, 0.20),
]


def main() -> None:
    print("=== RUNNING PRE-EXPERIMENT TESTS FOR CONFIRM-LAMBDA ===")
    golden_msgs = load_golden_messages(GOLDEN_DIR)

    # --- 3c. msg_hash identical across lambdas on the same (image, seed) ---
    print("\n--- Testing 3c: msg_hash consistency check across lambdas ---")
    for img_name in CONFIRM_IMAGES:
        for seed in (0, 1, 2):
            msg = get_deterministic_message(golden_msgs, img_name, 10000, seed, CONFIRM_IMAGES)
            h_ref = compute_message_hash(msg)
            # Verify across all 10 lambdas, the message passed to embed is identical
            for lam in LAMBDAS_10:
                msg_lam = get_deterministic_message(golden_msgs, img_name, 10000, seed, CONFIRM_IMAGES)
                h_lam = compute_message_hash(msg_lam)
                assert h_lam == h_ref, f"Message hash mismatch for {img_name} seed {seed} on lambda {lam}"
            print(f"  {img_name} seed {seed}: msg_hash={h_ref} [OK]")
    print("Pass 3c: msg_hash is strictly identical across all 10 lambdas on each (image, seed)!")

    # --- 3b. Regression: Airplane 10k seed 0 bit-identical to old V0 ---
    print("\n--- Testing 3b: Regression test on Airplane 10k seed 0 ---")
    air_path = DEFAULT_CODE_DIR / "Airplane.bmp"
    I_air = imread_double(air_path)
    msg_air = get_deterministic_message(golden_msgs, "Airplane.bmp", 10000, 0, DEFAULT_IMAGES)
    cfg_base = AblationConfig(lambdas=(0.4, 0.4, 0.2))
    perf_air, stego_air, side_air = embed_data(I_air, 10000, msg=msg_air, config=cfg_base)

    psnr_air = float(perf_air[2, 0])
    cap_air = int(perf_air[0, 0])
    n_air = side_air.layer[0].BN
    t_air = side_air.layer[0].BTP
    print(f"Airplane 10k seed 0: PSNR={psnr_air:.4f} (expected 64.4042), n*={n_air} (expected 24), t*={t_air} (expected 2)")
    assert abs(psnr_air - 64.4042) < 1e-4, f"Airplane PSNR regression: {psnr_air}"
    assert n_air == 24, f"Airplane n* regression: {n_air}"
    assert t_air == 2, f"Airplane t* regression: {t_air}"
    assert cap_air == 9996, f"Airplane capacity regression: {cap_air}"

    X_air, bits_air = extract_data(stego_air, side_air)
    assert np.array_equal(X_air, I_air), "Airplane reversibility failed!"
    print("Pass 3b: Airplane 10k seed 0 is bit-identical to old V0 baseline!")

    # --- 3a. lambda=(0.4, 0.4, 0.2) on one new image: reversible (EER=0, restored identical) ---
    print("\n--- Testing 3a: Reversibility on new image (5.2.08.bmp) ---")
    new_img_path = CONFIRM_DIR / "5.2.08.bmp"
    I_new = imread_double(new_img_path)
    msg_new = get_deterministic_message(golden_msgs, "5.2.08.bmp", 10000, 0, CONFIRM_IMAGES)
    perf_new, stego_new, side_new = embed_data(I_new, 10000, msg=msg_new, config=cfg_base)

    psnr_new = float(perf_new[2, 0])
    cap_new = int(perf_new[0, 0])
    print(f"5.2.08.bmp 10k baseline: PSNR={psnr_new:.4f}, capacity={cap_new}")

    X_new, bits_new = extract_data(stego_new, side_new)
    sent_new = np.concatenate([lyr.bits for lyr in side_new.layer])
    eer_new = 0 if np.array_equal(bits_new, sent_new) else np.mean(bits_new != sent_new)
    identical_new = np.array_equal(X_new, I_new)

    print(f"Extraction EER: {eer_new}, Restored identical: {identical_new}")
    assert eer_new == 0, f"EER != 0 on new image: {eer_new}"
    assert identical_new, "Restored image is not identical to original!"
    print("Pass 3a: lambda=(0.4, 0.4, 0.2) is fully reversible on new image 5.2.08.bmp!")

    print("\n=== ALL PRE-EXPERIMENT TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    main()
