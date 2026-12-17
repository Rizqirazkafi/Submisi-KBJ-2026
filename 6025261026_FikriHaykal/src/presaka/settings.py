"""Embed settings, kept beside the stego files so ``metrics`` can show how each one was made.

``stego/embed-settings.json`` maps a base name to the settings of its last embed. One file per
folder, so a batch keeps its own record. A password or key is never written, only whether one was used.
"""

from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

from stegiano_core import layout

FILE_NAME = "embed-settings.json"


def _read(folder: Path) -> dict:
    target = folder / FILE_NAME
    if not target.is_file():
        return {}
    try:
        return json.loads(target.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        # A hand-edited or broken file should not stop an embed or a metrics run.
        return {}


def record(stego: Path, entry: dict) -> Path:
    """Store ``entry`` for this stego, replacing what an earlier embed of the same name wrote."""
    records = _read(stego.parent)
    records[layout.base_name(stego.name)] = {**entry, "at": datetime.now().isoformat(timespec="seconds")}
    target = stego.parent / FILE_NAME
    target.write_text(json.dumps(dict(sorted(records.items())), ensure_ascii=False, indent=2), encoding="utf-8")
    return target


def lookup(stego: Path) -> dict:
    """The recorded settings, or an empty dict for a stego embedded before records existed."""
    return _read(stego.parent).get(layout.base_name(stego.name), {})
