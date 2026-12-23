"""``--standalone``, ``--batch``, and ``--bot``, shared by every command that reads ``data/``."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path

import typer

from presaka.style import warn
from stegiano_core import layout
from stegiano_core.errors import StegianoError


def standalone_option() -> bool:
    return typer.Option(False, "--standalone", help="data/standalone (default)")


def batch_option() -> str | None:
    return typer.Option(None, "--batch", help="Nama batch di data/batch/<nama>/<folder>")


def bot_option() -> bool:
    return typer.Option(False, "--bot", help="data/bot_stegiano, hasil simpanan bot")


def pick(standalone: bool, batch: str | None, bot: bool = False) -> str | None:
    """Return the batch name, or None for standalone and bot."""
    if sum((standalone, batch is not None, bot)) > 1:
        raise typer.BadParameter("Pilih salah satu: --standalone, --batch, atau --bot")
    return batch


def inputs(name: str | None, kind: str, batch: str | None, source: str | None = None) -> list[Path]:
    """One named file, or every file of that kind in the batch or bot folder."""
    if name is not None:
        return [layout.existing(name, kind, batch, source)]
    if batch is None and source != layout.BOT:
        raise typer.BadParameter("Isi nama file, atau pakai --batch <nama> untuk semua file di batch")
    files = layout.listing(kind, batch, source)
    if not files:
        raise StegianoError(f"Tidak ada file di {layout.folder(kind, batch, source)}", 2)
    return files


def each(files: list[Path], action: Callable[[Path], object]) -> None:
    # A batch keeps going after one bad file, then fails once at the end.
    if len(files) == 1:
        action(files[0])
        return
    failed = 0
    for path in files:
        try:
            action(path)
        except StegianoError as exc:
            failed += 1
            warn(f"{path.name}: {exc}")
    if failed:
        raise StegianoError(f"{failed} dari {len(files)} file gagal", 3)
