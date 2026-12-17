"""Histogram shifting on anchor prediction errors.

Preferred entrypoint: ``choose_bins`` / ``embed_value`` / ``extract_value``.
Anchor prediction keeps each slot independent, so the inverse does not depend
on visit order. Peak and zero travel in the auxiliary header block.
"""

from __future__ import annotations

from collections import Counter

from stegiano_core.errors import CapacityError
from stegiano_core.pee import predict


def errors_from_anchors(values: list[int], indices: list[int]) -> list[int]:
    base = predict(values[0], values[-1])
    return [values[index] - base for index in indices]


def choose_bins(errors: list[int]) -> tuple[int, int]:
    # Peak is the most common error. Zero is the nearest empty bin, searched outward from the peak.
    counts: Counter[int] = Counter(error for error in errors if -255 <= error <= 255)
    if not counts:
        raise CapacityError("Histogram shifting tidak menemukan error prediksi")
    peak = counts.most_common(1)[0][0]
    for distance in range(1, 512):
        for zero in (peak + distance, peak - distance):
            if -255 <= zero <= 255 and counts[zero] == 0:
                return peak, zero
    raise CapacityError("Histogram shifting tidak menemukan bin kosong")


def embed_value(error: int, bit: int, peak: int, zero: int) -> tuple[int, bool]:
    # A peak error stores the bit by stepping toward zero. Values between the bins shift one step.
    if peak < zero:
        if error == peak:
            return peak + bit, True
        if peak < error < zero:
            return error + 1, False
        return error, False
    if error == peak:
        return peak - bit, True
    if zero < error < peak:
        return error - 1, False
    return error, False


def extract_value(error: int, peak: int, zero: int) -> tuple[int, int | None]:
    if peak < zero:
        if error == peak:
            return peak, 0
        if error == peak + 1:
            return peak, 1
        if peak + 1 < error <= zero:
            return error - 1, None
        return error, None
    if error == peak:
        return peak, 0
    if error == peak - 1:
        return peak, 1
    if zero <= error < peak - 1:
        return error + 1, None
    return error, None


def apply_embed(
    values: list[int],
    index: int,
    bit: int,
    peak: int,
    zero: int,
    bounds: tuple[int, int],
) -> tuple[bool, bool]:
    base = predict(values[0], values[-1])
    error = values[index] - base
    updated_error, stored = embed_value(error, bit, peak, zero)
    updated = base + updated_error
    if not bounds[0] <= updated <= bounds[1]:
        return False, True
    values[index] = updated
    return stored, False


def apply_extract(values: list[int], index: int, peak: int, zero: int) -> int | None:
    base = predict(values[0], values[-1])
    error = values[index] - base
    restored, bit = extract_value(error, peak, zero)
    values[index] = base + restored
    return bit
