"""File commands: inspect, validate, unpack, pack."""

from __future__ import annotations

from pathlib import Path

import typer

from presaka import state
from presaka.registry import add, help_text
from presaka.source import batch_option, pick, standalone_option
from presaka.style import done, emit_json, ok, show
from stegiano_core import layout
from stegiano_core.errors import ValidationError
from stegiano_core.limits import validate_document
from stegiano_core.lottie_model import is_animated, scan_document
from stegiano_core.quantize import Num
from stegiano_core.tgs_io import dump_json, gzip_bytes, load_json_text, load_tgs, pack_tgs

INSPECT = add(
    "inspect",
    "file",
    "Ringkasan stiker TGS",
    "Ukuran file, dimensi, fps, durasi, jumlah layer, dan properti beranimasi.",
    "presaka inspect sample.tgs",
)
VALIDATE = add(
    "validate",
    "file",
    "Cek aturan stiker Telegram",
    "512x512, 60 fps, durasi <= 3 detik, field tgs=1, ukuran <= 64 KB.",
    "presaka validate sample.tgs",
)
UNPACK = add(
    "unpack",
    "file",
    "tgs menjadi JSON",
    "Dekompresi gzip dan tulis JSON minified untuk debugging. Alat konversi: path bebas, bukan aturan data/.",
    "presaka unpack data/standalone/cover/sample.tgs -o /tmp/sample.json",
)
PACK = add(
    "pack",
    "file",
    "JSON menjadi tgs",
    "Tulis ulang JSON dan gzip dengan mtime=0 serta level kompresi tetap.",
    "presaka pack sample.json -o sample.tgs",
)


def _decimal(node: object) -> str:
    if isinstance(node, Num):
        return str(node.decimal())
    return "-"


def _count_animated(node: object) -> int:
    if is_animated(node):
        return 1
    if isinstance(node, dict):
        return sum(_count_animated(value) for value in node.values())
    if isinstance(node, list):
        return sum(_count_animated(value) for value in node)
    return 0


def handle_inspect(path: Path) -> None:
    data = path.read_bytes()
    document, _text = load_tgs(data)
    scan = scan_document(document)
    layers = document.get("layers") if isinstance(document, dict) else []
    payload = {
        "file": str(path),
        "bytes": len(data),
        "w": _decimal(document.get("w")),
        "h": _decimal(document.get("h")),
        "fr": _decimal(document.get("fr")),
        "ip": _decimal(document.get("ip")),
        "op": _decimal(document.get("op")),
        "layers": len(layers) if isinstance(layers, list) else 0,
        "animated_properties": _count_animated(document),
        "series": len(scan.series),
        "slots": len(scan.slots),
    }
    show(f"inspect  {path.name}", payload)


def handle_validate(path: Path) -> None:
    data = path.read_bytes()
    document, _text = load_tgs(data)
    problems = validate_document(document, len(data))
    if state.state.json:
        emit_json({"ok": not problems, "problems": problems})
    if problems:
        raise ValidationError("; ".join(problems))
    if not state.state.quiet and not state.state.json:
        ok(str(path))


def handle_unpack(path: Path, output: Path) -> None:
    document, _text = load_tgs(path.read_bytes())
    output.write_text(dump_json(document), encoding="utf-8")
    if not state.state.quiet:
        done(str(output))


def handle_pack(path: Path, output: Path, level: int) -> None:
    document = load_json_text(path.read_text(encoding="utf-8"))
    packed, _text = pack_tgs(document, level)
    output.write_bytes(packed)
    if not state.state.quiet:
        ok(f"{len(packed)} bytes")
        done(str(output))


def register(app: typer.Typer) -> None:
    @app.command("inspect", help=help_text(INSPECT))
    def inspect_cmd(
        name: str = typer.Argument(..., help="Nama cover, stego, atau restored .tgs"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
    ) -> None:
        """Ringkasan stiker."""
        handle_inspect(layout.existing(name, batch=pick(standalone, batch)))

    @app.command("validate", help=help_text(VALIDATE))
    def validate_cmd(
        name: str = typer.Argument(..., help="Nama cover, stego, atau restored .tgs"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
    ) -> None:
        """Cek aturan Telegram."""
        handle_validate(layout.existing(name, batch=pick(standalone, batch)))

    @app.command("unpack", help=help_text(UNPACK))
    def unpack_cmd(
        path: Path = typer.Argument(..., help="File .tgs"),
        output: Path = typer.Option(..., "--out", "-o", help="JSON tujuan"),
    ) -> None:
        """tgs ke JSON."""
        handle_unpack(path, output)

    @app.command("pack", help=help_text(PACK))
    def pack_cmd(
        path: Path = typer.Argument(..., help="File JSON"),
        output: Path = typer.Option(..., "--out", "-o", help="tgs tujuan"),
        level: int = typer.Option(9, help="Level gzip"),
    ) -> None:
        """JSON ke tgs."""
        handle_pack(path, output, level)
        _ = gzip_bytes
