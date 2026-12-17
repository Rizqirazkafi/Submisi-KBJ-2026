"""Evaluation commands: render, metrics, compare, run."""

from __future__ import annotations

import csv
import json
import math
import tempfile
from pathlib import Path

import typer

from presaka import report_html, settings, state
from presaka.config import load_config
from presaka.evaluate import coordinate_metrics, metrics_for_dirs, render_frames
from presaka.registry import add, help_text
from presaka.source import batch_option, bot_option, each, inputs, pick, standalone_option
from presaka.style import banner, done, emit_json, show, table, warn
from stegiano_core import layout
from stegiano_core.engine import capacity, embed, extract
from stegiano_core.errors import EnvironmentError_
from stegiano_core.tgs_io import load_tgs
from stegiano_core.verify import verify_pair

RENDER = add(
    "render",
    "eval",
    "Render frame PNG dan GIF",
    "Butuh rlottie-python. Hasilnya proksi visual, belum tentu identik dengan klien Telegram. "
    "PNG ditulis ke results/frames/<nama file>/.",
    "presaka render sample.tgs",
)
METRICS = add(
    "metrics",
    "eval",
    "PSNR, SSIM, ukuran, BER",
    "Bandingkan stego dengan cover (bot: dengan restored). --mode pixel me-render frame lalu hitung per piksel; "
    "--mode coordinate menghitung langsung pada angka slot dengan peak 512. Hasil ditulis ke metrics/<nama>.metrics.json; "
    "tanpa nama file, semua stego di batch atau bot diproses dan summary.csv ikut ditulis. BER butuh --message.",
    "presaka metrics sample --mode both --message halo",
)
MODES = ("pixel", "coordinate", "both")
COMPARE = add(
    "compare",
    "eval",
    "Bandingkan PEE, DE, dan HS",
    "Kapasitas dan round-trip pada slot yang sama. Tidak menyimpan stego.",
    "presaka compare sample.tgs -m halo",
)
RUN = add(
    "run",
    "alur",
    "Alur lokal lengkap",
    "validate, scan, embed, validate, extract, verify. Menulis stego/ dan restored/ seperti embed dan extract.",
    'presaka run sample.tgs -m "halo"',
)


def handle_render(path: Path, out: Path) -> None:
    frames = render_frames(path, out)
    show("render", {"frames": len(frames), "out": str(out)})


def _pixel(reference: Path, stego: Path) -> dict:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp)
        render_frames(reference, root / "reference")
        render_frames(stego, root / "stego")
        return metrics_for_dirs(root / "reference", root / "stego")


def _json_safe(value: object) -> object:
    # JSON has no infinity. Identical inputs give infinite PSNR, written as the string "inf".
    if isinstance(value, float) and math.isinf(value):
        return "inf"
    return value


def handle_metrics(
    reference: Path,
    stego: Path,
    message: str | None,
    mode: str = "both",
    profile: str | None = None,
    out: Path | None = None,
    page: bool = True,
    key: str | None = None,
    password: str | None = None,
) -> dict:
    """``reference`` is the cover, or the restored cover for bot files, which is identical by level 2.

    ``profile`` None means the profile the stego was embedded with, from ``embed-settings.json``.
    A keyed or encrypted stego needs ``key`` or ``password`` for its message, CRC, and BER.
    """
    if mode not in MODES:
        raise typer.BadParameter(f"--mode harus salah satu dari {', '.join(MODES)}")
    payload: dict = {
        "stego": str(stego),
        "reference": str(reference),
        "mode": mode,
        "reference_bytes": reference.stat().st_size,
        "stego_bytes": stego.stat().st_size,
    }
    # How the stego was made. A stego from before settings were recorded still has method, T, and precision in its header.
    recorded = settings.lookup(stego)
    profile = profile or recorded.get("profile") or load_config()["profile"]
    extracted = extract(stego.read_bytes(), password=password, permute_key=key, profile=profile)
    header = {"method": extracted.method, "T": extracted.threshold, "prec": extracted.precision}
    for key in report_html.SETTING_KEYS:
        payload[f"embed_{key}"] = recorded.get(key, header.get(key))
    per_frame: list[tuple[float, float, float]] = []
    if mode in ("pixel", "both"):
        try:
            pixel = _pixel(reference, stego)
            per_frame = pixel.pop("per_frame")
            payload.update({f"pixel_{key}": value for key, value in pixel.items()})
        except EnvironmentError_ as exc:
            if mode == "pixel":
                raise
            # "both" still gives the coordinate numbers on a machine without rlottie.
            warn(f"pixel dilewati: {exc}")
            payload["pixel_error"] = str(exc)
    if mode in ("coordinate", "both"):
        coordinate = coordinate_metrics(reference.read_bytes(), stego.read_bytes(), profile)
        payload.update({f"coord_{key}": value for key, value in coordinate.items()})
    ber = None
    if message is not None and extracted.message is not None:
        left = message.encode()
        right = extracted.message
        # Byte mismatches, padded with NUL so a shorter message still counts as errors.
        width = max(len(left), len(right), 1)
        mismatches = sum(a != b for a, b in zip(left.ljust(width, b"\0"), right.ljust(width, b"\0")))
        ber = mismatches / width
    payload["ber"] = ber
    payload["crc_ok"] = extracted.crc_ok
    payload = {key: _json_safe(value) for key, value in payload.items()}
    if out is not None:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
        payload["out"] = str(out)
        if page:
            # Same numbers as the JSON, as a page a non-specialist can read.
            target = out.with_name(out.name.removesuffix(".json") + ".html")
            target.write_text(
                report_html.file_page({k: v for k, v in payload.items() if k != "out"}, per_frame), encoding="utf-8"
            )
            payload["html"] = str(target)
    show(f"metrics  {stego.name}", payload)
    return payload


def _write_summary(rows: list[dict], target: Path, title: str, page: bool = True) -> None:
    # One row per stego. Keys can differ when pixel was skipped on some files, so take the union.
    fields: list[str] = []
    for row in rows:
        fields.extend(key for key in row if key not in fields)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    if not state.state.quiet:
        done(str(target))
    if not page:
        return
    # Per-file pages sit in the same folder, so a bare file name is a working link.
    pages = {row["stego"]: Path(row["html"]).name for row in rows if row.get("html")}
    summary = target.with_suffix(".html")
    summary.write_text(report_html.summary_page(rows, title, pages), encoding="utf-8")
    if not state.state.quiet:
        done(str(summary))


def handle_compare(path: Path, message: str, threshold: int) -> None:
    raw = path.read_bytes()
    document, _text = load_tgs(raw)
    rows = []
    for method in ("pee", "de", "hs"):
        # Each method is its own embed. A failure stays on that row so the other two still print.
        report = capacity(document, method, threshold)
        try:
            result = embed(raw, message.encode(), method=method, threshold=threshold)
            out = extract(result.tgs, restore=True)
            ok = out.message == message.encode() and out.crc_ok
            rows.append(
                {
                    "method": method,
                    "bits": report.capacity_bits,
                    "stego_bytes": len(result.tgs),
                    "roundtrip": ok,
                    "T": result.threshold,
                }
            )
        except Exception as exc:  # noqa: BLE001 — compare should show the failure, not abort the table
            rows.append({"method": method, "error": str(exc), "bits": report.capacity_bits})
    payload = {"rows": rows}
    if state.state.json:
        emit_json(payload)
        return
    if state.state.quiet:
        return
    banner("compare")
    headers = ["method", "bits", "stego_bytes", "roundtrip", "T", "error"]
    table(headers, [[row.get(header, "") for header in headers] for row in rows])


def handle_run(path: Path, message: str, method: str, threshold: int, target: Path, restored: Path) -> None:
    # Local chain: validate and scan the cover, embed, then extract and verify the restore.
    from presaka.commands.file import handle_validate
    from presaka.commands.stego import handle_capacity, handle_scan

    handle_validate(path)
    handle_scan(path, "safe")
    handle_capacity(path, method, threshold, "safe")
    result = embed(path.read_bytes(), message.encode(), method=method, threshold=threshold)
    target.write_bytes(result.tgs)
    handle_validate(target)
    extracted = extract(result.tgs, restore=True)
    assert extracted.restored_tgs is not None
    restored.write_bytes(extracted.restored_tgs)
    report = verify_pair(path.read_bytes(), extracted.restored_tgs, message.encode(), extracted.message)
    show(
        "run",
        {
            "stego": str(target),
            "restored": str(restored),
            "message_ok": extracted.message == message.encode(),
            "level2": report.level2_numeric,
            "level3": report.level3_json,
            "level4": report.level4_tgs,
            "bytes": len(result.tgs),
        },
    )


def register(app: typer.Typer) -> None:
    config = load_config()

    @app.command("render", help=help_text(RENDER))
    def render_cmd(
        name: str = typer.Argument(..., help="Nama cover, stego, atau restored .tgs"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
    ) -> None:
        """Render frame."""
        batch = pick(standalone, batch)
        path = layout.existing(name, batch=batch)
        # Cover, stego, and restored frames of one name sit side by side under frames/.
        handle_render(path, layout.folder(layout.RESULTS, batch) / "frames" / path.name.removesuffix(".tgs"))

    @app.command("metrics", help=help_text(METRICS))
    def metrics_cmd(
        name: str | None = typer.Argument(None, help="Nama dasar, misalnya sample"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
        bot: bool = bot_option(),
        mode: str = typer.Option("both", "--mode", help="pixel, coordinate, atau both"),
        profile: str | None = typer.Option(
            None, help="safe atau all, untuk ekstraksi dan mode coordinate. Default: profil saat embed"
        ),
        message: str | None = typer.Option(None, "--message"),
        key: str | None = typer.Option(None, "--key", help="Kunci permutasi yang dipakai saat embed"),
        password: str | None = typer.Option(None, "--password"),
    ) -> None:
        """PSNR dan SSIM."""
        batch = pick(standalone, batch, bot)
        source = layout.BOT if bot else None
        # The bot keeps no cover. Its restored file is the cover, byte for byte at level 2.
        reference_kind = layout.RESTORED if bot else layout.COVER
        rows: list[dict] = []
        files = inputs(name, layout.STEGO, batch, source)
        each(
            files,
            lambda stego: rows.append(
                handle_metrics(
                    layout.existing(stego.name, reference_kind, batch, source),
                    stego,
                    message,
                    mode,
                    profile,
                    layout.output(stego.name, layout.METRICS, batch, source),
                    # Bot files only check the restore, so they get JSON and CSV without pages.
                    page=not bot,
                    key=key,
                    password=password,
                )
            ),
        )
        if name is None:
            _write_summary(
                rows, layout.folder(layout.METRICS, batch, source) / "summary.csv", batch or layout.BOT, page=not bot
            )

    @app.command("compare", help=help_text(COMPARE))
    def compare_cmd(
        name: str = typer.Argument(..., help="Nama cover .tgs"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
        message: str = typer.Option("halo", "-m", "--message"),
        threshold: int = typer.Option(config["T"], "--T"),
    ) -> None:
        """PEE vs DE vs HS."""
        handle_compare(layout.existing(name, layout.COVER, pick(standalone, batch)), message, threshold)

    @app.command("run", help=help_text(RUN))
    def run_cmd(
        name: str = typer.Argument(..., help="Nama cover .tgs"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
        message: str = typer.Option(..., "-m", "--message"),
        method: str = typer.Option(config["method"], "--method"),
        threshold: int = typer.Option(config["T"], "--T"),
    ) -> None:
        """Alur lokal."""
        batch = pick(standalone, batch)
        handle_run(
            layout.existing(name, layout.COVER, batch),
            message,
            method,
            threshold,
            layout.output(name, layout.STEGO, batch),
            layout.output(name, layout.RESTORED, batch),
        )
