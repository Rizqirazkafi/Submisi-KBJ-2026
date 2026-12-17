"""Tian difference expansion (2003) on consecutive body slots of one series.

Preferred entrypoint: ``embed_pair`` / ``extract_pair``. The difference uses
the same threshold rule as PEE so capacity-versus-T plots stay comparable.
"""

from __future__ import annotations

from stegiano_core.pee import embed_error, extract_error


def embed_pair(
    values: list[int],
    first: int,
    second: int,
    bit: int,
    threshold: int,
    bounds: tuple[int, int],
) -> tuple[bool, bool]:
    """Return ``(stored_bit, overflow)``. On overflow both samples stay put."""
    # low is the integer average. The difference is expanded with the same rule as PEE.
    left = values[first]
    right = values[second]
    low = (left + right) // 2
    diff = left - right
    expandable = -threshold <= diff < threshold
    expanded, stored = embed_error(diff, bit if expandable else 0, threshold)
    new_left = low + (expanded + 1) // 2
    new_right = new_left - expanded
    if not (bounds[0] <= new_left <= bounds[1] and bounds[0] <= new_right <= bounds[1]):
        return False, True
    values[first] = new_left
    values[second] = new_right
    return stored, False


def extract_pair(
    values: list[int],
    first: int,
    second: int,
    threshold: int,
) -> int | None:
    left = values[first]
    right = values[second]
    expanded = left - right
    low = left - (expanded + 1) // 2
    diff, bit = extract_error(expanded, threshold)
    values[first] = low + (diff + 1) // 2
    values[second] = values[first] - diff
    return bit
