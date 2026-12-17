"""Fit a Lottie document to Telegram's animated-sticker rules.

Preferred entrypoint: ``normalize_document``.
"""

from __future__ import annotations

from decimal import Decimal, ROUND_HALF_EVEN
from typing import Any

from stegiano_core.quantize import Num


def _dec(node: Any) -> Decimal | None:
    if isinstance(node, Num):
        return node.decimal()
    return None


def _set_num(document: dict, key: str, literal: str) -> None:
    document[key] = Num(literal)


def _scale_times(node: Any, factor: Decimal) -> None:
    if isinstance(node, dict):
        stamp = node.get("t")
        if isinstance(stamp, Num) and "s" in node:
            updated = (stamp.decimal() * factor).to_integral_value(rounding=ROUND_HALF_EVEN)
            stamp.set_int(int(updated))
        for value in node.values():
            _scale_times(value, factor)
    elif isinstance(node, list):
        for value in node:
            _scale_times(value, factor)


def normalize_document(document: dict) -> list[str]:
    """Mutate ``document`` in place. Returns notes about what changed."""
    notes: list[str] = []
    _set_num(document, "w", "512")
    _set_num(document, "h", "512")
    _set_num(document, "fr", "60")
    _set_num(document, "tgs", "1")
    notes.append("w,h=512 fr=60 tgs=1")
    if "ip" not in document:
        _set_num(document, "ip", "0")
    if "op" not in document:
        _set_num(document, "op", "120")
    start = _dec(document["ip"]) or Decimal(0)
    end = _dec(document["op"]) or Decimal(120)
    fps = Decimal(60)
    seconds = (end - start) / fps
    if seconds > 3 and seconds != 0:
        factor = Decimal(3) / seconds
        new_end = start + (end - start) * factor
        document["op"].set_int(int(new_end.to_integral_value(rounding=ROUND_HALF_EVEN)))
        _scale_times(document, factor)
        notes.append("durasi diskalakan ke <= 3 detik")
    return notes
