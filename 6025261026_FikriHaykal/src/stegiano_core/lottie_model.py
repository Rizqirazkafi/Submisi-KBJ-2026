"""Walk a Lottie document into temporal scalar series.

Preferred entrypoint: ``scan_document``. Slot order is structural (DFS, then
keyframe, then component), so a stego file yields the same slots.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Iterator

from stegiano_core.properties import allowed, integer_bounds, kind_of
from stegiano_core.quantize import Num


def _as_int(node: Any) -> int | None:
    if isinstance(node, Num):
        return int(node.decimal())
    if isinstance(node, bool) or node is None:
        return None
    if isinstance(node, int):
        return node
    return None


def is_animated(node: Any) -> bool:
    if not isinstance(node, dict) or "a" not in node or "k" not in node:
        return False
    if _as_int(node.get("a")) != 1 or not isinstance(node["k"], list):
        return False
    keyframes = node["k"]
    return bool(keyframes) and all(isinstance(item, dict) for item in keyframes)


@dataclass
class Series:
    """One scalar channel across keyframes, anchors included."""

    id: str
    path: str
    prop_name: str
    kind: str
    values: list[int]
    nums: list[Num]
    bounds: tuple[int, int]
    shaped: bool


@dataclass
class Slot:
    """An interior keyframe of a series. Anchors are never slots."""

    series: Series
    frame_index: int
    path: str

    @property
    def kind(self) -> str:
        return self.series.kind

    @property
    def prop_name(self) -> str:
        return self.series.prop_name


@dataclass
class Scan:
    slots: list[Slot] = field(default_factory=list)
    series: list[Series] = field(default_factory=list)
    animated_properties: int = 0
    skipped_short: int = 0
    skipped_unsafe: int = 0


def _scalars(value: Any) -> tuple[bool, list[tuple[str, int, Num]]]:
    """Return ``(shaped, components)`` from a keyframe ``s`` value."""
    if isinstance(value, Num):
        return False, [("v", 0, value)]
    if not isinstance(value, list) or not value:
        return False, []
    if isinstance(value[0], Num):
        found = [("v", index, item) for index, item in enumerate(value) if isinstance(item, Num)]
        return False, found
    if isinstance(value[0], dict):
        # Bezier keyframes split into vertex and tangent channels. Each axis is its own component.
        found: list[tuple[str, int, Num]] = []
        for shape_index, shape in enumerate(value):
            if not isinstance(shape, dict):
                continue
            for channel in ("v", "i", "o"):
                points = shape.get(channel)
                if not isinstance(points, list):
                    continue
                for point_index, point in enumerate(points):
                    if isinstance(point, Num):
                        found.append((f"{channel}{shape_index}", point_index, point))
                    elif isinstance(point, list):
                        for axis, item in enumerate(point):
                            if isinstance(item, Num):
                                found.append((f"{channel}{shape_index}", point_index * 8 + axis, item))
        return True, found
    return False, []


def _sync_tree(source: Any, target: Any) -> None:
    if isinstance(source, Num) and isinstance(target, Num):
        target.literal = source.literal
        target._digits = source._digits
        target._forced_digits = source._forced_digits
        return
    if isinstance(source, list) and isinstance(target, list):
        for left, right in zip(source, target):
            _sync_tree(left, right)
        return
    if isinstance(source, dict) and isinstance(target, dict):
        for key, value in source.items():
            if key in target:
                _sync_tree(value, target[key])


def sync_end_values(document: Any) -> None:
    """Where a keyframe still has legacy ``e``, set it from the next ``s``."""

    def visit(node: Any) -> None:
        if is_animated(node):
            keyframes = node["k"]
            for index in range(len(keyframes) - 1):
                if "e" in keyframes[index] and "s" in keyframes[index + 1]:
                    _sync_tree(keyframes[index + 1]["s"], keyframes[index]["e"])
            for key in ("x", "y", "z"):
                if key in node:
                    visit(node[key])
            return
        if isinstance(node, dict):
            for value in node.values():
                visit(value)
        elif isinstance(node, list):
            for value in node:
                visit(value)

    visit(document)


def _collect_property(node: dict, path: str, prop_name: str, profile: str, scan: Scan) -> None:
    keyframes = node["k"]
    if len(keyframes) < 3:
        # The first and last keyframes are anchors, so a slot needs at least three frames.
        scan.skipped_short += 1
        return
    scan.animated_properties += 1
    per_frame: list[dict[tuple[str, int], Num]] = []
    shaped = False
    for keyframe in keyframes:
        frame_shaped, components = _scalars(keyframe.get("s"))
        shaped = shaped or frame_shaped
        per_frame.append({(channel, index): num for channel, index, num in components})
    if not allowed(prop_name, shaped, profile):
        scan.skipped_unsafe += 1
        return
    if not per_frame or not per_frame[0]:
        return
    shared = set(per_frame[0])
    # Only components present on every keyframe become a series.
    for frame in per_frame[1:]:
        shared &= set(frame)
    ordered = sorted(shared)
    if not ordered:
        return
    for channel, component in ordered:
        nums = [frame[(channel, component)] for frame in per_frame]
        digits = nums[0].digits
        series = Series(
            id=f"{path}:{channel}:{component}",
            path=path,
            prop_name=prop_name,
            kind=kind_of(channel, shaped),
            values=[num.to_int() for num in nums],
            nums=nums,
            bounds=integer_bounds(prop_name, digits, shaped, profile),
            shaped=shaped,
        )
        scan.series.append(series)
        # Interior frames only. The ends stay as prediction anchors and are never slots.
        for frame_index in range(1, len(nums) - 1):
            scan.slots.append(
                Slot(
                    series=series,
                    frame_index=frame_index,
                    path=f"{path}.k[{frame_index}].s:{channel}[{component}]",
                )
            )


def scan_document(document: Any, profile: str = "safe") -> Scan:
    """Interior slots of animated properties with at least three keyframes."""
    scan = Scan()

    def visit(node: Any, path: str, parent_key: str) -> None:
        if isinstance(node, dict):
            if is_animated(node):
                _collect_property(node, path or parent_key or "$", parent_key, profile, scan)
                for axis in ("x", "y", "z"):
                    if axis in node:
                        visit(node[axis], f"{path}.{axis}", axis)
                return
            for key, value in node.items():
                visit(value, f"{path}.{key}" if path else key, key)
        elif isinstance(node, list):
            for index, value in enumerate(node):
                visit(value, f"{path}[{index}]", parent_key)

    visit(document, "", "")
    return scan


def iter_numbers(node: Any) -> Iterator[Num]:
    if isinstance(node, Num):
        yield node
    elif isinstance(node, dict):
        for value in node.values():
            yield from iter_numbers(value)
    elif isinstance(node, list):
        for value in node:
            yield from iter_numbers(value)


def write_back(scan: Scan) -> None:
    """Push integer series values into their JSON literals."""
    for series in scan.series:
        for num, value in zip(series.nums, series.values):
            current = num.to_int()
            if current != value:
                num.set_int(value)
