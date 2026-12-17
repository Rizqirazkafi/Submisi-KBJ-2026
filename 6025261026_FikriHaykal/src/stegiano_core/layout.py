"""Folder rules under ``data/``. Presaka and Grahaka resolve every file path here.

Three sources, each with fixed folders::

    standalone/{cover,stego,restored,metrics,results}/
    batch/<batch>/{cover,stego,restored,metrics,results}/
    bot_stegiano/{stego,restored,metrics}/

One base name follows a file through the chain: ``a.tgs``, ``a.stego.tgs``,
``a.restored.tgs``. ``STEGIANO_DATA_DIR`` moves the root.
"""

from __future__ import annotations

import os
import re
from pathlib import Path

from stegiano_core.errors import StegianoError

STANDALONE = "standalone"
BATCH = "batch"
BOT = "bot_stegiano"

COVER = "cover"
STEGO = "stego"
RESTORED = "restored"
METRICS = "metrics"
RESULTS = "results"

FOLDERS = {
    STANDALONE: (COVER, STEGO, RESTORED, METRICS, RESULTS),
    BATCH: (COVER, STEGO, RESTORED, METRICS, RESULTS),
    BOT: (STEGO, RESTORED, METRICS),
}

_UNSAFE = re.compile(r"[^A-Za-z0-9._-]+")


def data_root() -> Path:
    return Path(os.environ.get("STEGIANO_DATA_DIR", "data"))


def base_name(name: str) -> str:
    """``a``, ``a.tgs``, ``a.stego.tgs``, and ``a.restored.tgs`` all give ``a``."""
    # Only the last component counts, and unsafe characters go, so a Telegram file name cannot leave the folder.
    stem = _UNSAFE.sub("_", Path(name).name)
    for suffix in (".tgs", ".json", f".{STEGO}", f".{RESTORED}", f".{METRICS}"):
        if stem.endswith(suffix):
            stem = stem[: -len(suffix)]
    stem = stem.strip(".")
    if not stem:
        raise StegianoError(f"Nama file tidak valid: {name!r}", 2)
    return stem


def folder(kind: str, batch: str | None = None, source: str | None = None) -> Path:
    """No batch and no source means standalone."""
    source = source or (BATCH if batch else STANDALONE)
    if kind not in FOLDERS[source]:
        raise StegianoError(f"{source} tidak punya folder {kind}", 2)
    if source != BATCH:
        return data_root() / source / kind
    if not batch:
        raise StegianoError("Mode batch butuh nama batch", 2)
    # One folder per batch, so a whole run can be moved, zipped, or deleted as one.
    return data_root() / BATCH / base_name(batch) / kind


def file_name(name: str, kind: str) -> str:
    base = base_name(name)
    if kind == COVER:
        return f"{base}.tgs"
    if kind == METRICS:
        return f"{base}.{METRICS}.json"
    return f"{base}.{kind}.tgs"


def path_for(name: str, kind: str, batch: str | None = None, source: str | None = None) -> Path:
    return folder(kind, batch, source) / file_name(name, kind)


def kind_of(name: str) -> str:
    """Pick the folder from the suffix. A plain name is a cover."""
    lowered = Path(name).name.lower()
    for kind in (STEGO, RESTORED):
        if lowered.endswith(f".{kind}.tgs") or lowered.endswith(f".{kind}"):
            return kind
    return COVER


def existing(name: str, kind: str | None = None, batch: str | None = None, source: str | None = None) -> Path:
    """Resolve an input name and require the file to be there."""
    kind = kind or kind_of(name)
    path = path_for(name, kind, batch, source)
    if not path.is_file():
        raise StegianoError(f"File tidak ada: {path}", 2, f"Taruh file di {path.parent}/")
    return path


def listing(kind: str, batch: str | None = None, source: str | None = None) -> list[Path]:
    """Every ``.tgs`` of one kind, in name order."""
    root = folder(kind, batch, source)
    if not root.is_dir():
        return []
    suffix = ".tgs" if kind == COVER else f".{kind}.tgs"
    files = sorted(path for path in root.glob("*.tgs") if path.name.endswith(suffix))
    if kind == COVER:
        # A stego copied into cover/ by hand is not a cover.
        files = [path for path in files if kind_of(path.name) == COVER]
    return files


def output(name: str, kind: str, batch: str | None = None, source: str | None = None) -> Path:
    """Output path with its folder created. An existing file is overwritten by the caller."""
    path = path_for(name, kind, batch, source)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def all_folders() -> list[Path]:
    """Fixed folders for ``doctor``. A batch's own folders are created on demand, so only ``batch/`` is fixed."""
    fixed = [data_root() / source / kind for source, kinds in FOLDERS.items() if source != BATCH for kind in kinds]
    return fixed + [data_root() / BATCH]
