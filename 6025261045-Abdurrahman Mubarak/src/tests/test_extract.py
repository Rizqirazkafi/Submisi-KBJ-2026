"""Unit tests for `maf_ppvo.extract` against MATLAB R2025b golden outputs."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.embed import LayerSideInfo, SideInfo, embed_data
from maf_ppvo.extract import dec_bits, extract_data, inv_pair

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"


def test_dec_bits_and_inv_pair():
    """Verify `dec_bits` and `inv_pair` invert all valid 2D mapping codes."""
    assert np.array_equal(dec_bits([0, 1, 2], 1), np.array([1.0, 0.0]))
    assert np.array_equal(dec_bits([0, 1, 2], 2), np.array([1.0, 1.0]))
    assert np.array_equal(dec_bits([0, 1, 2], 0), np.array([0.0]))
    assert np.array_equal(dec_bits([1, 2, 3], 2), np.array([0.0]))
    assert np.array_equal(dec_bits([0, 1], 1), np.array([0.0]))
    assert np.array_equal(dec_bits([0, 1], 0), np.array([1.0]))

    map_data = scipy.io.loadmat(GOLDEN_DIR / "golden_mapping.mat")
    m0 = map_data["mapList"][0, :]
    o1, o2, bits = inv_pair(0, 0, m0)
    assert (o1, o2) == (0, 0)
    assert bits.size in (1, 2)


def test_extract_data_small_against_matlab():
    """Verify `extract_data` on `stego_small` matches MATLAB `Extract_data.m` bit-for-bit and pixel-for-pixel."""
    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = unit_data["I_small"]
    stego_small = unit_data["stego_small"]
    expected_X = unit_data["X_small"]
    expected_bits = unit_data["bits_small"].reshape(-1)
    raw_side = unit_data["side_small"][0, 0]
    raw_layers = raw_side["layer"][0]

    side = SideInfo(
        LL=int(raw_side["LL"].squeeze()),
        payload=int(raw_side["payload"].squeeze()),
        lmIdx=raw_side["lmIdx"].reshape(-1).astype(np.int64),
        lmVal=raw_side["lmVal"].reshape(-1).astype(np.float64),
        layer=[
            LayerSideInfo(
                BN=int(raw_layers[k]["BN"].squeeze()),
                BTP=int(raw_layers[k]["BTP"].squeeze()),
                T=float(raw_layers[k]["T"].squeeze()),
                a=raw_layers[k]["a"].reshape(-1).astype(np.int64),
                last=raw_layers[k]["last"].reshape(-1).astype(np.int64),
                map=raw_layers[k]["map"].reshape(-1).astype(np.float64),
                mapID=int(raw_layers[k]["mapID"].squeeze()),
                bits=raw_layers[k]["bits"].reshape(-1).astype(np.float64),
            )
            for k in range(4)
        ],
    )

    X, bits = extract_data(stego_small, side)
    assert np.array_equal(X, expected_X)
    assert np.array_equal(X, I_small)
    assert np.array_equal(bits, expected_bits)

    sent = np.concatenate([lyr.bits for lyr in side.layer])
    assert np.array_equal(bits, sent)


def test_roundtrip_reversibility_small():
    """Verify `embed_data` -> `extract_data` round-trip recovers `I_small` and bits with EER = 0."""
    unit_data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = unit_data["I_small"]

    perf, stego, side = embed_data(I_small, 32)
    assert perf[0, 0] == 28.0  # 4 layers * (8 - 1) = 28 bits
    X, bits = extract_data(stego, side)
    sent = np.concatenate([lyr.bits for lyr in side.layer])
    assert np.array_equal(X, I_small)
    assert np.array_equal(bits, sent)
