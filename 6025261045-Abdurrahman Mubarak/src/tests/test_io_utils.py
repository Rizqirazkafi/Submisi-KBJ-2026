"""Unit tests for `maf_ppvo.io_utils` (`imcpsnr.m`, `rgb2gray`, `ssim`, `matlab_round`)."""

from pathlib import Path
import numpy as np
import scipy.io

from maf_ppvo.io_utils import (
    imcpsnr,
    imread_double,
    matlab_round,
    rgb2gray_matlab,
    ssim_matlab,
)

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
CODE_DIR = Path(__file__).resolve().parent.parent / "data" / "standard5"


def test_matlab_round():
    """Verify round-half-away-from-zero behavior against MATLAB `round`."""
    assert matlab_round(2.5) == 3.0
    assert matlab_round(1.5) == 2.0
    assert matlab_round(-1.5) == -2.0
    assert matlab_round(-2.5) == -3.0
    assert matlab_round(0.0) == 0.0
    arr = np.array([-2.5, -1.5, -0.5, 0.0, 0.5, 1.5, 2.5])
    expected = np.array([-3.0, -2.0, -1.0, 0.0, 1.0, 2.0, 3.0])
    assert np.array_equal(matlab_round(arr), expected)


def test_imcpsnr_against_matlab():
    """Verify `imcpsnr` matches MATLAB `imcpsnr.m` (rtol=1e-12)."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = data["I_small"]
    stego_small = data["stego_small"]
    expected_psnr = float(data["psnr_small"].squeeze())
    expected_mse = float(data["mse_small"].squeeze())

    psnr, mse = imcpsnr(stego_small, I_small)
    assert np.isclose(mse, expected_mse, rtol=1e-12, atol=0.0)
    assert np.isclose(psnr, expected_psnr, rtol=1e-12, atol=0.0)


def test_rgb2gray_against_matlab():
    """Verify `rgb2gray_matlab` matches MATLAB `rgb2gray(uint8(...))` pixel-for-pixel."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    rgb_patch = data["rgb_patch"]
    expected_gray = data["gray_patch"]

    gray = rgb2gray_matlab(rgb_patch).astype(np.float64)
    assert np.array_equal(gray, expected_gray)


def test_ssim_against_matlab():
    """Verify `ssim_matlab` matches MATLAB `ssim(stego, I, 'DynamicRange', 255)`."""
    data = scipy.io.loadmat(GOLDEN_DIR / "golden_unit_small.mat")
    I_small = data["I_small"]
    stego_small = data["stego_small"]
    expected_ssim = float(data["ssim_small"].squeeze())

    val_exact = ssim_matlab(stego_small, I_small, dynamic_range=255.0, use_skimage=False)
    assert np.isclose(val_exact, expected_ssim, rtol=1e-12, atol=1e-12)

    # Also check skimage variant is close (within border difference tolerance)
    val_sk = ssim_matlab(stego_small, I_small, dynamic_range=255.0, use_skimage=True)
    assert abs(val_sk - expected_ssim) < 1e-2


def test_imread_double():
    """Verify reading `Airplane.bmp` produces `(512, 512)` float64 array."""
    img = imread_double(CODE_DIR / "Airplane.bmp")
    assert img.shape == (512, 512)
    assert img.dtype == np.float64
