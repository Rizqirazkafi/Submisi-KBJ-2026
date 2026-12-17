"""Telegram animated-sticker limits.

Preferred entrypoint: ``validate_document``.
"""

from __future__ import annotations

from decimal import Decimal
from typing import Any

from stegiano_core.quantize import Num

MAX_BYTES = 64 * 1024
MAX_SECONDS = Decimal(3)
REQUIRED_SIZE = 512
REQUIRED_FPS = 60


def _decimal(node: Any) -> Decimal | None:
    if isinstance(node, Num):
        return node.decimal()
    if isinstance(node, bool):
        return None
    if isinstance(node, (int, float)):
        return Decimal(str(node))
    return None


def validate_document(document: Any, file_size: int | None = None) -> list[str]:
    """Return human-readable problems. An empty list means the file passes."""
    problems: list[str] = []
    if not isinstance(document, dict):
        return ["Akar JSON bukan objek"]
    width = _decimal(document.get("w"))
    height = _decimal(document.get("h"))
    if width != REQUIRED_SIZE or height != REQUIRED_SIZE:
        problems.append(f"Ukuran harus {REQUIRED_SIZE}x{REQUIRED_SIZE} (sekarang {width}x{height})")
    fps = _decimal(document.get("fr"))
    if fps != REQUIRED_FPS:
        problems.append(f"Frame rate harus {REQUIRED_FPS} (sekarang {fps})")
    tgs_flag = _decimal(document.get("tgs"))
    if tgs_flag != 1:
        problems.append('Field "tgs" harus 1')
    start = _decimal(document.get("ip"))
    end = _decimal(document.get("op"))
    if start is None or end is None or fps in (None, 0):
        problems.append("ip, op, atau fr tidak ada")
    else:
        seconds = (end - start) / fps
        if seconds > MAX_SECONDS:
            problems.append(f"Durasi {seconds} dtk melebihi {MAX_SECONDS} dtk")
        if seconds < 0:
            problems.append("Durasi negatif")
    if file_size is not None and file_size > MAX_BYTES:
        problems.append(f"Ukuran file {file_size} byte melebihi {MAX_BYTES} byte")
    return problems
