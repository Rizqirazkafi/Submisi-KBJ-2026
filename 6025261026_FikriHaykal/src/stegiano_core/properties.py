"""Which animated Lottie properties may carry a payload.

Safe names are unbounded (or wide) transform channels. Path vertices are safe
even when the parent key is not in that set. Bounded channels are skipped
unless the caller asks for profile ``all``.
"""

from __future__ import annotations

SAFE_NAMES = frozenset({"p", "a", "s", "r", "sk", "sa", "px", "py", "pz", "or"})
UNSAFE_NAMES = frozenset({"o", "c", "tm", "w", "sw", "g"})

# Integer-domain guards. Real sticker coordinates never approach these.
WIDE = (-10**12, 10**12)


def is_path_channel(channel: str) -> bool:
    return channel[:1] in {"v", "i", "o"} and channel != "v"


def kind_of(channel: str, shaped: bool) -> str:
    """``path`` for bezier components, otherwise ``transform``."""
    if shaped and (channel == "v" or is_path_channel(channel) or channel[:1] in {"v", "i", "o"}):
        return "path"
    return "transform"


def allowed(prop_name: str, shaped: bool, profile: str) -> bool:
    if shaped:
        return True
    if prop_name in SAFE_NAMES:
        return True
    if profile == "all" and prop_name in UNSAFE_NAMES:
        return True
    return False


def integer_bounds(prop_name: str, digits: int, shaped: bool, profile: str) -> tuple[int, int]:
    """Inclusive integer bounds after scaling by ``10**digits``."""
    if shaped or prop_name in SAFE_NAMES or profile == "safe":
        return WIDE
    scale = 10**digits
    if prop_name in {"o", "tm"}:
        return (0, 100 * scale)
    if prop_name == "c":
        return (0, scale)
    if prop_name in {"w", "sw"}:
        return (0, 10**12)
    return WIDE
