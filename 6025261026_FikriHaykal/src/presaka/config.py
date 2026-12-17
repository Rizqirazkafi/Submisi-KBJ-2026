"""Settings from ``config/presaka.toml``: ``[embed]`` for one embed, ``[batch]`` for the message a batch run embeds."""

from __future__ import annotations

import tomllib
from pathlib import Path

DEFAULTS = {"method": "pee", "T": 1, "profile": "safe", "gzip_level": 9, "prec": 0}
DEFAULT_PATH = Path("config/presaka.toml")


def _read(path: Path | None) -> dict:
    target = path or DEFAULT_PATH
    if not target.is_file():
        return {}
    return tomllib.loads(target.read_text(encoding="utf-8"))


def load_config(path: Path | None = None) -> dict:
    """Defaults for one embed."""
    merged = dict(DEFAULTS)
    merged.update(_read(path).get("embed", {}))
    return merged


# Grid keys from before one batch run became one combination. They are reported and ignored.
OLD_GRID_KEYS = ("methods", "thresholds", "precisions")


def load_batch(path: Path | None = None) -> dict:
    """Settings for one ``presaka batch`` run: the ``[embed]`` values plus the message from ``[batch]``.

    One run is one combination of method, T, precision, profile, key, and message. Each
    combination goes in its own batch folder, so a run never overwrites another run's stego files.
    """
    loaded = _read(path)
    run = dict(DEFAULTS)
    run.update(loaded.get("embed", {}))
    batch = loaded.get("batch", {})
    run["message"] = batch.get("message", "stegiano")
    run["message_file"] = batch.get("message_file")
    run["ignored"] = [key for key in OLD_GRID_KEYS if key in batch]
    return run
