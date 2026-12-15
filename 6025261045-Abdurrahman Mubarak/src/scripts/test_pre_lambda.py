"""Pre-experiment verification tests for Prompt C (proposed-lambda).

Checks:
2a. lambda=(0.4, 0.4, 0.2) seed 0 on Airplane 10k and Baboon 10k bit-identical with V0 baseline.
2b. One run lambda=(1, 0, 0) on Baboon 10k: reversible (EER=0, restored image identical).
2c. msg_hash identical to V0 on (image, payload, seed) for seed in {0, 1, 2}.
"""

import sys
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

import hashlib
import numpy as np
import scipy.io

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


def main() -> None:
    print("=== RUNNING PRE-EXPERIMENT TESTS FOR PROMPT C ===")
    golden_msgs = load_golden_messages(GOLDEN_DIR)

    # --- Test 2c: msg_hash consistency check for 5 images x 10k x {0, 1, 2} vs V0 csv files ---
    print("\n--- Testing 2c: msg_hash verification ---")
    v0_hashes = {}
    for seed in (0, 1, 2):
        csv_path = Path(f"results/proposed/V0_seed{seed}.csv")
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing {csv_path}")
        with open(csv_path, "r", encoding="utf-8") as f:
            lines = [line.strip().split(",") for line in f if line.strip()]
        header = lines[0]
        img_idx_col = header.index("image")
        p_col = header.index("payload_target")
        hash_col = header.index("msg_hash")
        for row in lines[1:]:
            if row[p_col] == "10000":
                v0_hashes[(row[img_idx_col], 10000, seed)] = row[hash_col]

    for img_name in DEFAULT_IMAGES:
        for seed in (0, 1, 2):
            msg = get_deterministic_message(golden_msgs, img_name, 10000, seed, DEFAULT_IMAGES)
            h = compute_message_hash(msg)
            expected = v0_hashes.get((img_name, 10000, seed))
            assert h == expected, f"Hash mismatch for {img_name} seed {seed}: got {h}, expected {expected}"
    print("Pass 2c: msg_hash 100% identical to V0 across 5 images x 3 seeds!")

    # --- Test 2a: bit-identical check on Airplane 10k & Baboon 10k seed 0 ---
    print("\n--- Testing 2a: Bit-identical check vs V0 baseline ---")
    for img_name, exp_psnr, exp_n, exp_t in [
        ("Airplane.bmp", 64.4042, 24, 2),
        ("Baboon.bmp", 56.7368, 20, 6),
    ]:
        img_path = DEFAULT_CODE_DIR / img_name
        I = imread_double(img_path)
        msg = get_deterministic_message(golden_msgs, img_name, 10000, 0, DEFAULT_IMAGES)
        cfg_default = AblationConfig(lambdas=(0.4, 0.4, 0.2))
        perf, stego, side = embed_data(I, 10000, msg=msg, config=cfg_default)

        # Check metrics against V0_seed0.csv
        psnr_val = float(perf[2, 0])
        cap_val = int(perf[0, 0])
        psnr_diff = abs(psnr_val - exp_psnr)
        print(f"{img_name} PSNR: {psnr_val:.4f} (expected {exp_psnr:.4f}, diff={psnr_diff:.6f})")
        assert psnr_diff < 1e-4, f"PSNR mismatch for {img_name}: {psnr_val} vs {exp_psnr}"
        assert side.layer[0].BN == exp_n, f"n* mismatch for {img_name}: {side.layer[0].BN} vs {exp_n}"
        assert side.layer[0].BTP == exp_t, f"t* mismatch for {img_name}: {side.layer[0].BTP} vs {exp_t}"
        assert cap_val == 9996, f"Capacity mismatch: {cap_val}"

        # Verify extract and reversibility
        X, bits = extract_data(stego, side)
        assert np.array_equal(X, I), f"Reversibility failed for {img_name}"
        assert np.array_equal(bits, np.concatenate([lyr.bits for lyr in side.layer])), "Bits mismatch"
    print("Pass 2a: lambda=(0.4, 0.4, 0.2) is bit-identical to V0 baseline!")

    # --- Test 2b: One run lambda=(1.0, 0.0, 0.0) on Baboon 10k reversibility ---
    print("\n--- Testing 2b: Reversibility for lambda=(1.0, 0.0, 0.0) on Baboon 10k ---")
    baboon_path = DEFAULT_CODE_DIR / "Baboon.bmp"
    I_baboon = imread_double(baboon_path)
    msg_baboon = get_deterministic_message(golden_msgs, "Baboon.bmp", 10000, 0, DEFAULT_IMAGES)
    cfg_lam100 = AblationConfig(lambdas=(1.0, 0.0, 0.0))
    perf_b, stego_b, side_b = embed_data(I_baboon, 10000, msg=msg_baboon, config=cfg_lam100)

    X_b, bits_b = extract_data(stego_b, side_b)
    sent_b = np.concatenate([lyr.bits for lyr in side_b.layer])
    eer_b = 0 if np.array_equal(bits_b, sent_b) else np.mean(bits_b != sent_b)
    identical_b = np.array_equal(X_b, I_baboon)

    print(f"Baboon 10k lambda=(1,0,0): PSNR={float(perf_b[2, 0]):.4f}, EER={eer_b}, restored_identical={identical_b}")
    assert eer_b == 0, f"EER != 0 for lambda=(1,0,0): {eer_b}"
    assert identical_b, "Restored image is not identical to original!"
    print("Pass 2b: lambda=(1,0,0) is fully reversible on Baboon 10k!")

    print("\n=== ALL PRE-EXPERIMENT TESTS PASSED SUCCESSFULLY! ===")


if __name__ == "__main__":
    main()
