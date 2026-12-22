"""Image I/O, MATLAB-compatible rounding, rgb2gray, PSNR (imcpsnr), and SSIM utilities.

Sources:
- `MAF_PPVO/imcpsnr.m` (lines 1–21)
- `MAF_PPVO/main.m` (lines 7–8)
- `MAF_PPVO/Embed_data.m` (lines 57–58)
"""

from __future__ import annotations

from pathlib import Path
from typing import Tuple, Union

import numpy as np
from PIL import Image
from scipy.ndimage import correlate1d
from skimage.metrics import structural_similarity


def matlab_round(x: Union[np.ndarray, np.floating, float, int]) -> Union[np.ndarray, float]:
    """Round half away from zero, matching MATLAB `round(x)`.

    In MATLAB, `round(2.5) == 3` and `round(-2.5) == -3`, whereas `np.round`
    uses round-half-to-even.

    Parameters
    ----------
    x : array_like or scalar
        Input numeric value(s).

    Returns
    -------
    np.ndarray or float
        Rounded value(s) with half-way cases rounded away from zero.
    """
    arr = np.asarray(x, dtype=np.float64)
    res = np.sign(arr) * np.floor(np.abs(arr) + 0.5)
    if np.ndim(x) == 0:
        return float(res)
    return res


def rgb2gray_matlab(rgb: np.ndarray) -> np.ndarray:
    """Convert an RGB image to grayscale matching MATLAB `rgb2gray(uint8(I))`.

    MATLAB's `rgb2gray` computes weights from the first row of
    `inv([1.0 0.956 0.621; 1.0 -0.272 -0.647; 1.0 -1.106 1.703])`,
    which equals `[0.29893602129377539, 0.58704307445112136, 0.11402090425510325]`,
    and rounds half away from zero to `uint8` when the input is `uint8`.

    Source: `MAF_PPVO/main.m` (line 8), `MAF_PPVO/test_multi.m` (line 5).

    Parameters
    ----------
    rgb : np.ndarray
        Input RGB array of shape `(H, W, 3)`.

    Returns
    -------
    np.ndarray
        2D grayscale array of shape `(H, W)` with `dtype=np.uint8` if input is
        `uint8`, or `np.float64` otherwise.
    """
    inv_mat = np.linalg.inv(
        np.array(
            [
                [1.0, 0.956, 0.621],
                [1.0, -0.272, -0.647],
                [1.0, -1.106, 1.703],
            ],
            dtype=np.float64,
        )
    )
    coefs = inv_mat[0, :]
    rgb_f = np.asarray(rgb, dtype=np.float64)
    gray = (
        rgb_f[..., 0] * coefs[0]
        + rgb_f[..., 1] * coefs[1]
        + rgb_f[..., 2] * coefs[2]
    )
    if rgb.dtype == np.uint8:
        return np.clip(matlab_round(gray), 0, 255).astype(np.uint8)
    return gray


def imread_double(path: Union[str, Path]) -> np.ndarray:
    """Read an image file as a 2D `float64` grayscale matrix, matching `main.m`.

    Executes the exact equivalent of:
    ```matlab
    I = double(imread(imgs{i}));
    if ndims(I) == 3, I = double(rgb2gray(uint8(I))); end
    ```
    Source: `MAF_PPVO/main.m` (lines 7–8), `MAF_PPVO/test_multi.m` (lines 4–5).

    Parameters
    ----------
    path : str or Path
        Path to the `.bmp` image file.

    Returns
    -------
    np.ndarray
        2D `float64` array of shape `(H, W)` with pixel values in `[0.0, 255.0]`.
    """
    with Image.open(path) as img:
        arr = np.array(img)
    if arr.ndim == 3:
        arr = rgb2gray_matlab(arr.astype(np.uint8))
    return arr.astype(np.float64)


def imwrite_double(path: Union[str, Path], img: np.ndarray) -> None:
    """Save a 2D `float64` image matrix as an 8-bit grayscale image file.

    Parameters
    ----------
    path : str or Path
        Output path (e.g. `.bmp` or `.png`).
    img : np.ndarray
        2D array of shape `(H, W)` with pixel values in `[0.0, 255.0]`.
    """
    arr = np.clip(matlab_round(img), 0, 255).astype(np.uint8)
    Image.fromarray(arr).save(path)


def imcpsnr(
    X: np.ndarray,
    Y: np.ndarray,
    peak: float = 255.0,
    b: int = 0,
) -> Tuple[float, float]:
    """Compute PSNR and MSE between two images, matching `imcpsnr.m`.

    Source: `MAF_PPVO/imcpsnr.m` (lines 1–21).
    Paper reference: Section 4 (Experimental results, PSNR evaluation).

    Indexing note:
    In MATLAB (`imcpsnr.m` lines 11–14):
    `if b > 0, X = X(b:size(X,1)-b, b:size(X,2)-b, :); end`
    1-based inclusive range `b : H - b` maps to 0-based slice `[b - 1 : H - b]`.
    `sum(dif(:))` sums in column-major (`order='F'`) order.

    Parameters
    ----------
    X : np.ndarray
        First image array (`float64`).
    Y : np.ndarray
        Second image array (`float64`).
    peak : float, default=255.0
        Peak signal value (`255` in `imcpsnr.m` line 4).
    b : int, default=0
        Border width parameter (`0` in `imcpsnr.m` line 8).

    Returns
    -------
    cpsnr : float
        Peak Signal-to-Noise Ratio in dB.
    mse : float
        Mean Squared Error (with `+ 1e-32` offset as in line 18).
    """
    X_arr = np.asarray(X, dtype=np.float64)
    Y_arr = np.asarray(Y, dtype=np.float64)

    if b > 0:
        X_arr = X_arr[b - 1 : X_arr.shape[0] - b, b - 1 : X_arr.shape[1] - b]
        Y_arr = Y_arr[b - 1 : Y_arr.shape[0] - b, b - 1 : Y_arr.shape[1] - b]

    dif = X_arr - Y_arr
    dif = dif * dif
    mse = float(np.sum(dif.ravel(order="F"), dtype=np.float64) / dif.size + 1e-32)
    cpsnr = float(10.0 * np.log10((peak * peak) / mse))
    return cpsnr, mse


def ssim_matlab(
    X: np.ndarray,
    Y: np.ndarray,
    dynamic_range: float = 255.0,
    use_skimage: bool = False,
) -> float:
    """Compute SSIM matching MATLAB `ssim(stego, I, 'DynamicRange', 255)`.

    Source: `MAF_PPVO/Embed_data.m` (line 58).
    Paper reference: Section 4.3, Fig. 13 (SSIM evaluation).

    Notes
    -----
    MATLAB's `ssim` uses an isotropic Gaussian filter of standard deviation
    `sigma = 1.5` and radius `ceil(3 * sigma) = 5` (`11 x 11` window) with
    `'replicate'` boundary padding (`mode='nearest'` in `scipy.ndimage`),
    and averages the SSIM map over all `H x W` pixels.
    By contrast, `skimage.metrics.structural_similarity(..., gaussian_weights=True,
    sigma=1.5, use_sample_covariance=False, data_range=255)` crops a 5-pixel
    border (`valid` convolution). Both are supported; the default (`use_skimage=False`)
    replicates MATLAB's exact `imfilter(..., 'replicate')` behavior to within
    floating-point precision (`rtol < 1e-12`).

    Parameters
    ----------
    X : np.ndarray
        First 2D image (`float64`).
    Y : np.ndarray
        Second 2D image (`float64`).
    dynamic_range : float, default=255.0
        Dynamic range of the images (`255` in `Embed_data.m` line 58).
    use_skimage : bool, default=False
        If True, call `skimage.metrics.structural_similarity` with matched
        Gaussian parameters (`gaussian_weights=True, sigma=1.5,
        use_sample_covariance=False, data_range=dynamic_range`).

    Returns
    -------
    float
        Mean SSIM value.
    """
    A = np.asarray(X, dtype=np.float64)
    B = np.asarray(Y, dtype=np.float64)

    if use_skimage:
        return float(
            structural_similarity( # type: ignore[arg-type]
                A,
                B,
                data_range=dynamic_range,
                gaussian_weights=True,
                sigma=1.5,
                use_sample_covariance=False,
            )
        )

    sigma = 1.5
    radius = int(np.ceil(3.0 * sigma))  # 5 -> 11x11 window
    coords = np.arange(-radius, radius + 1, dtype=np.float64)
    w1d = np.exp(-(coords * coords) / (2.0 * sigma * sigma))
    w1d = w1d / np.sum(w1d)

    def _gauss_filter(img: np.ndarray) -> np.ndarray:
        tmp = correlate1d(img, w1d, axis=0, mode="nearest")
        return correlate1d(tmp, w1d, axis=1, mode="nearest")

    C1 = (0.01 * dynamic_range) ** 2
    C2 = (0.03 * dynamic_range) ** 2

    mux = _gauss_filter(A)
    muy = _gauss_filter(B)
    muL = mux * muy
    mux2 = mux * mux
    muy2 = muy * muy

    sigmax2 = _gauss_filter(A * A) - mux2
    sigmay2 = _gauss_filter(B * B) - muy2
    sigmaxy = _gauss_filter(A * B) - muL

    num = (2.0 * muL + C1) * (2.0 * sigmaxy + C2)
    den = (mux2 + muy2 + C1) * (sigmax2 + sigmay2 + C2)
    ssim_map = num / den
    return float(np.mean(ssim_map.ravel(order="F"), dtype=np.float64))
