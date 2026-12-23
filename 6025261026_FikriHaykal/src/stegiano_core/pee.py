"""Two-pass prediction-error expansion.

Preferred entrypoint: ``embed_passes`` / ``extract_passes``.
Prediction uses the nearest samples that are not in ``blocked`` (header and
auxiliary carriers), so those regions do not move body neighbors.
"""

from __future__ import annotations


def predict(left: int, right: int) -> int:
    return (left + right) // 2


def embed_error(error: int, bit: int, threshold: int) -> tuple[int, bool]:
    """Return ``(expanded_or_shifted, bit_was_stored)``."""
    # Inside [-T, T) the error doubles and stores the bit. Outside, it only shifts to make room.
    if -threshold <= error < threshold:
        return 2 * error + bit, True
    if error >= threshold:
        return error + threshold, False
    return error - threshold, False


def extract_error(expanded: int, threshold: int) -> tuple[int, int | None]:
    """Return ``(original_error, bit_or_none)``."""
    # The doubled range holds a stored bit. Outside it, the value was only shifted.
    if -2 * threshold <= expanded < 2 * threshold:
        return expanded // 2, expanded & 1
    if expanded >= 2 * threshold:
        return expanded - threshold, None
    return expanded + threshold, None


def _neighbors(values: list[int], index: int, blocked: set[int]) -> tuple[int, int]:
    # Header and auxiliary indices are blocked, so they are not used as body neighbors.
    left = index - 1
    while left > 0 and left in blocked:
        left -= 1
    right = index + 1
    last = len(values) - 1
    while right < last and right in blocked:
        right += 1
    return values[left], values[right]


def _in_bounds(value: int, bounds: tuple[int, int]) -> bool:
    return bounds[0] <= value <= bounds[1]


def embed_slot(
    values: list[int],
    index: int,
    blocked: set[int],
    bit: int,
    threshold: int,
    bounds: tuple[int, int],
) -> tuple[bool, bool]:
    """Embed one slot. Returns ``(stored_bit, overflow_skipped)``."""
    left, right = _neighbors(values, index, blocked)
    base = predict(left, right)
    error = values[index] - base
    expanded, stored = embed_error(error, bit if stored_candidate(error, threshold) else 0, threshold)
    updated = base + expanded
    if not _in_bounds(updated, bounds):
        return False, True
    values[index] = updated
    return stored, False


def stored_candidate(error: int, threshold: int) -> bool:
    return -threshold <= error < threshold


def extract_slot(
    values: list[int],
    index: int,
    blocked: set[int],
    threshold: int,
) -> int | None:
    left, right = _neighbors(values, index, blocked)
    base = predict(left, right)
    expanded = values[index] - base
    error, bit = extract_error(expanded, threshold)
    values[index] = base + error
    return bit


def anchor_embed(
    values: list[int],
    index: int,
    bit: int,
    threshold: int,
    bounds: tuple[int, int],
) -> tuple[bool, bool]:
    """Predict from the series anchors only. Independent of other slots."""
    base = predict(values[0], values[-1])
    error = values[index] - base
    stored = stored_candidate(error, threshold)
    expanded, took = embed_error(error, bit if stored else 0, threshold)
    updated = base + expanded
    if not _in_bounds(updated, bounds):
        return False, True
    values[index] = updated
    return took, False


def anchor_extract(values: list[int], index: int, threshold: int) -> int | None:
    base = predict(values[0], values[-1])
    expanded = values[index] - base
    error, bit = extract_error(expanded, threshold)
    values[index] = base + error
    return bit
