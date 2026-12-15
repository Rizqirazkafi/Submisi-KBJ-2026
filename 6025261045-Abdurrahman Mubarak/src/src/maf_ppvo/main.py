"""Driver functions corresponding to `main.m` and `test_multi.m`.

Sources:
- `MAF_PPVO/main.m` (lines 1–27)
- `MAF_PPVO/test_multi.m` (lines 1–13)
"""

from __future__ import annotations

from pathlib import Path
import time
from typing import Any, Dict, List, Mapping, Optional, Sequence, Union

import numpy as np

from maf_ppvo.embed import embed_data
from maf_ppvo.extract import extract_data
from maf_ppvo.io_utils import imread_double


DEFAULT_CODE_DIR = Path(__file__).resolve().parent.parent.parent / "data" / "standard5"
DEFAULT_IMAGES = (
    "Airplane.bmp",
    "Baboon.bmp",
    "Barbara.bmp",
    "Boat.bmp",
    "Peppers.bmp",
)


def run_main(
    imgs: Sequence[str] = ("Barbara.bmp",),
    payloads: Sequence[int] = (10000,),
    verify: bool = True,
    image_dir: Union[str, Path] = DEFAULT_CODE_DIR,
    msgs_per_run: Optional[Mapping[Any, Sequence[np.ndarray]]] = None,
) -> List[np.ndarray]:
    """Run the equivalent of `MAF_PPVO/main.m` (lines 1–27).

    In `main.m`, for each image `i = 1..numel(imgs)` and payload `p`, records:
    `rec = [i, p, Capacy, SSIMV, psnr, BN, elapsedTime, EER, isequal(X, I), te]`.

    Parameters
    ----------
    imgs : sequence of str, default=('Barbara.bmp',)
        Image filenames inside `image_dir`.
    payloads : sequence of int, default=(10000,)
        Target payloads in bits.
    verify : bool, default=True
        Whether to run `extract_data` and verify lossless recovery (`EER == 0`, `X == I`).
    image_dir : str or Path, default=DEFAULT_CODE_DIR
        Directory containing the `.bmp` images.
    msgs_per_run : dict, optional
        Optional mapping `(img_idx_0based, payload)` -> list of 4 per-layer message arrays.

    Returns
    -------
    list of np.ndarray
        List of 1D `float64` record vectors (length 10 if `verify=True`, else 7).
    """
    img_dir = Path(image_dir)
    results: List[np.ndarray] = []

    for i_idx, img_name in enumerate(imgs):
        i_1based = i_idx + 1
        I = imread_double(img_dir / img_name)
        for p in payloads:
            msg_arg = None
            if msgs_per_run is not None and (i_idx, int(p)) in msgs_per_run:
                msg_arg = msgs_per_run[(i_idx, int(p))]

            perf, stego, side = embed_data(I, int(p), msg=msg_arg)
            if perf[0, 0] == 0:
                print(f"{img_name} {p} bit: kapasitas tidak tercapai")
                continue

            print(
                f"{img_name} | payload {int(perf[0, 0])} | PSNR {perf[2, 0]:.2f} dB | "
                f"SSIM {perf[1, 0]:.4f} | n*={int(perf[3, 0])} | {perf[4, 0]:.1f} s"
            )
            rec_list = [
                float(i_1based),
                float(p),
                float(perf[0, 0]),
                float(perf[1, 0]),
                float(perf[2, 0]),
                float(perf[3, 0]),
                float(perf[4, 0]),
            ]
            if verify:
                t0 = time.perf_counter()
                X, bits = extract_data(stego, side)
                te = time.perf_counter() - t0
                sent = np.concatenate([lyr.bits for lyr in side.layer])
                min_len = min(bits.size, sent.size)
                mismatch = float(np.mean(bits[:min_len] != sent[:min_len])) if min_len > 0 else 0.0
                EER = mismatch + float(abs(bits.size - sent.size))
                identik = int(np.array_equal(X, I))
                print(f"   ekstraksi {te:.1f} s | EER = {EER:g} | citra identik = {identik}")
                rec_list.extend([EER, float(identik), float(te)])

            results.append(np.array(rec_list, dtype=np.float64))

    return results


def run_test_multi(
    imgs: Sequence[str] = DEFAULT_IMAGES,
    payloads: Sequence[int] = (10000, 20000),
    image_dir: Union[str, Path] = DEFAULT_CODE_DIR,
    msgs_per_run: Optional[Mapping[Any, Sequence[np.ndarray]]] = None,
) -> List[Dict[str, Any]]:
    """Run the equivalent of `MAF_PPVO/test_multi.m` (lines 1–13).

    Parameters
    ----------
    imgs : sequence of str
        5 standard test images (`Airplane.bmp`, `Baboon.bmp`, `Barbara.bmp`, `Boat.bmp`, `Peppers.bmp`).
    payloads : sequence of int
        Target payloads (`10000`, `20000`).
    image_dir : str or Path
        Directory containing the `.bmp` images.
    msgs_per_run : dict, optional
        Optional mapping `(i_idx, p_idx)` or `(img_name, p)` -> list of 4 per-layer message arrays.
        If `None`, uses a single continuous `np.random.default_rng(0)` stream across all images
        and payloads, mirroring `rng(0)` at line 1 of `test_multi.m`.

    Returns
    -------
    list of dict
        List of result dictionaries for each `(image, payload)` combination.
    """
    img_dir = Path(image_dir)
    rng = np.random.default_rng(0) if msgs_per_run is None else None
    records: List[Dict[str, Any]] = []

    for i_idx, img_name in enumerate(imgs):
        I = imread_double(img_dir / img_name)
        for p_idx, p in enumerate(payloads):
            Pylod = int(np.ceil(p / 4.0))
            if msgs_per_run is not None:
                if (i_idx, p_idx) in msgs_per_run:
                    msg_arg = msgs_per_run[(i_idx, p_idx)]
                elif (img_name, int(p)) in msgs_per_run:
                    msg_arg = msgs_per_run[(img_name, int(p))]
                else:
                    msg_arg = None
            else:
                msg_arg = [
                    rng.integers(0, 2, size=Pylod + 2, dtype=np.int64).astype(np.float64) # type: ignore[union-attr]
                    for _ in range(4)
                ]

            perf, st, side = embed_data(I, int(p), msg=msg_arg)
            if perf[0, 0] == 0:
                print(f"{img_name} {p}: gagal")
                continue

            t0 = time.perf_counter()
            X, b = extract_data(st, side)
            te = time.perf_counter() - t0
            sent = np.concatenate([lyr.bits for lyr in side.layer])
            eer = float(np.mean(b != sent) + abs(b.size - sent.size))
            identik = bool(np.array_equal(X, I))

            print(
                f"{img_name} p={p} cap={int(perf[0, 0])} PSNR={perf[2, 0]:.2f} "
                f"EER={eer:g} identik={int(identik)}"
            )
            records.append(
                {
                    "image": img_name,
                    "payload": int(p),
                    "capacity": int(perf[0, 0]),
                    "ssim": float(perf[1, 0]),
                    "psnr": float(perf[2, 0]),
                    "n_star": int(perf[3, 0]),
                    "t_star": int(side.layer[0].BTP),
                    "embed_time": float(perf[4, 0]),
                    "extract_time": float(te),
                    "eer": eer,
                    "identical": identik,
                }
            )

    return records
