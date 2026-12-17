"""PSNR and SSIM two ways: on rendered pixels, and on the slot numbers themselves.

Pixel mode needs rlottie. Coordinate mode reads the JSON numbers and needs no renderer.
"""

from __future__ import annotations

import math
from pathlib import Path

import numpy as np
from PIL import Image

from stegiano_core.errors import EnvironmentError_, StegianoError
from stegiano_core.lottie_model import scan_document
from stegiano_core.tgs_io import load_tgs

# Coordinate peak is the 512 px sticker canvas, the same for every property.
COORD_PEAK = 512.0
# Shortest series that gets a 1D SSIM. Below this the window has no variance to compare.
SSIM_MIN_SLOTS = 3


def render_frames(path: Path, out_dir: Path) -> list[Path]:
    """Write one PNG per frame. Raises if rlottie is not installed."""
    try:
        from rlottie_python import LottieAnimation
    except ImportError as exc:
        raise EnvironmentError_(
            "rlottie-python belum terpasang",
            "pip install rlottie-python  (opsional, untuk PSNR/SSIM)",
        ) from exc
    out_dir.mkdir(parents=True, exist_ok=True)
    animation = LottieAnimation.from_tgs(str(path)) if path.suffix == ".tgs" else LottieAnimation.from_file(str(path))
    frames = animation.lottie_animation_get_totalframe()
    written: list[Path] = []
    for index in range(frames):
        image = animation.render_pillow_frame(frame_num=index)
        target = out_dir / f"frame_{index:04d}.png"
        image.save(target)
        written.append(target)
    if written:
        # Local preview only. It is not the frame Telegram will show.
        images = [Image.open(item) for item in written]
        images[0].save(out_dir / "preview.gif", save_all=True, append_images=images[1:], duration=40, loop=0)
    return written


def compare_arrays(left: np.ndarray, right: np.ndarray) -> tuple[float, float]:
    from skimage.metrics import peak_signal_noise_ratio, structural_similarity

    if left.shape != right.shape:
        raise EnvironmentError_("Ukuran frame cover dan stego berbeda")
    data_range = 255 if left.dtype == np.uint8 else 1.0
    channel_axis = -1 if left.ndim == 3 else None
    psnr = float(peak_signal_noise_ratio(left, right, data_range=data_range))
    ssim = float(structural_similarity(left, right, data_range=data_range, channel_axis=channel_axis))
    return psnr, ssim


def metrics_for_dirs(cover_dir: Path, stego_dir: Path) -> dict:
    # Pair frames by PNG name. A missing stego frame is skipped.
    cover_frames = sorted(cover_dir.glob("*.png"))
    scores = []
    values = 0
    for cover in cover_frames:
        other = stego_dir / cover.name
        if not other.is_file():
            continue
        left = np.asarray(Image.open(cover).convert("RGB"))
        right = np.asarray(Image.open(other).convert("RGB"))
        psnr, ssim = compare_arrays(left, right)
        # The same MSE skimage turns into PSNR, kept so the page can show the calculation.
        mse = float(np.mean((left.astype(np.float64) - right.astype(np.float64)) ** 2))
        values = left.size
        scores.append((psnr, ssim, mse))
    if not scores:
        return {
            "frames": 0,
            "identical_frames": 0,
            "values_per_frame": 0,
            "psnr_mean": None,
            "psnr_min": None,
            "ssim_mean": None,
            "ssim_min": None,
            "per_frame": [],
        }
    psnrs = [item[0] for item in scores]
    ssims = [item[1] for item in scores]
    # An identical frame has infinite PSNR, and one of them would make the mean infinite too.
    # The mean is over frames that changed; identical frames are counted on their own.
    changed = [value for value in psnrs if not math.isinf(value)]
    return {
        "frames": len(scores),
        "identical_frames": len(psnrs) - len(changed),
        # H × W × 3, the N in MSE = Σ(I − K)² / N.
        "values_per_frame": values,
        "psnr_mean": sum(changed) / len(changed) if changed else math.inf,
        "psnr_min": min(psnrs),
        # (PSNR, SSIM, MSE) per frame, for the HTML chart and calculation. Dropped before JSON and CSV.
        "per_frame": scores,
        "ssim_mean": sum(ssims) / len(ssims),
        "ssim_min": min(ssims),
    }


def coordinate_metrics(reference: bytes, stego: bytes, profile: str = "safe") -> dict:
    """PSNR = 10·log10(512² / MSE) and 1D SSIM on slot values, no rendering.

    MSE runs over every slot of the profile, changed or not, so it compares with pixel PSNR.
    SSIM runs along time inside each series, then the mean and minimum are taken.
    """
    from skimage.metrics import structural_similarity

    left = scan_document(load_tgs(reference)[0], profile=profile).slots
    right = scan_document(load_tgs(stego)[0], profile=profile).slots
    # Embedding never changes structure, so both scans list the same slots in the same order.
    if [(slot.path, slot.frame_index) for slot in left] != [(slot.path, slot.frame_index) for slot in right]:
        raise StegianoError("Struktur cover dan stego berbeda, slot tidak bisa dipasangkan", 3)
    empty = {
        "sse": None, "mse": None, "psnr": None, "max_abs_error": None,
        "ssim_mean": None, "ssim_min": None, "ssim_min_series": None,
    }
    if not left:
        return {"peak": COORD_PEAK, "slots": 0, "changed": 0, "series": 0, **empty}
    pairs = [
        (
            slot.series.id,
            float(slot.series.nums[slot.frame_index].decimal()),
            float(other.series.nums[other.frame_index].decimal()),
        )
        for slot, other in zip(left, right)
    ]
    errors = [b - a for _sid, a, b in pairs]
    sse = sum(error * error for error in errors)
    mse = sse / len(errors)
    psnr = math.inf if mse == 0 else 10 * math.log10(COORD_PEAK**2 / mse)
    grouped: dict[str, tuple[list[float], list[float]]] = {}
    for sid, a, b in pairs:
        cover_values, stego_values = grouped.setdefault(sid, ([], []))
        cover_values.append(a)
        stego_values.append(b)
    ssims: list[tuple[float, str]] = []
    for sid, (cover_values, stego_values) in grouped.items():
        if len(cover_values) < SSIM_MIN_SLOTS:
            continue
        # skimage wants an odd window no longer than the signal; 7 is its default.
        window = min(7, len(cover_values) if len(cover_values) % 2 else len(cover_values) - 1)
        ssims.append((float(structural_similarity(
            np.asarray(cover_values), np.asarray(stego_values), data_range=COORD_PEAK, win_size=window
        )), sid))
    lowest = min(ssims) if ssims else None
    return {
        "peak": COORD_PEAK,
        "slots": len(errors),
        "changed": sum(1 for error in errors if error != 0),
        "sse": sse,
        "mse": mse,
        "psnr": psnr,
        "max_abs_error": max(abs(error) for error in errors),
        "series": len(ssims),
        "ssim_mean": sum(value for value, _sid in ssims) / len(ssims) if ssims else None,
        "ssim_min": lowest[0] if lowest else None,
        "ssim_min_series": lowest[1] if lowest else None,
    }
