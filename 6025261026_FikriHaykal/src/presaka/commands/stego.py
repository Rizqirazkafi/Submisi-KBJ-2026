"""Stego commands: scan, capacity, embed, extract, verify."""

from __future__ import annotations

from pathlib import Path

import typer

from presaka import settings, state
from presaka.config import load_config
from presaka.registry import add, help_text
from presaka.source import batch_option, each, inputs, pick, standalone_option
from presaka.style import banner, done, emit_json, show, step, table, warn
from stegiano_core import layout
from stegiano_core.engine import capacity, embed, extract_or_raise
from stegiano_core.lottie_model import scan_document
from stegiano_core.tgs_io import load_tgs
from stegiano_core.verify import verify_pair

SCAN = add(
    "scan",
    "stego",
    "Lokasi penyisipan",
    "Daftar slot struktural: path JSON, jenis properti, dan jumlah slot interior. "
    "Nama berakhiran .stego.tgs dibaca dari stego/, selain itu dari cover/.",
    "presaka scan sample.tgs",
)
CAPACITY = add(
    "capacity",
    "stego",
    "Estimasi kapasitas",
    "Bit payload yang muat untuk metode dan threshold yang dipilih. Tidak menulis stego.",
    "presaka capacity sample.tgs --method pee --T 1",
)
EMBED = add(
    "embed",
    "stego",
    "Buat stego object",
    "Baca cover/<nama>.tgs, tulis stego/<nama>.stego.tgs, lalu cetak langkah unggah ke @Stickers. "
    "Dengan --batch tanpa nama file, semua cover di batch itu diproses.",
    'presaka embed sample.tgs -m "halo"',
)
EXTRACT = add(
    "extract",
    "stego",
    "Ekstraksi lokal",
    "Baca pesan dari stego/<nama>.stego.tgs dan tulis restored/<nama>.restored.tgs. "
    "Produksi memakai Grahaka; perintah ini untuk pengujian.",
    "presaka extract sample.stego.tgs",
)
VERIFY = add(
    "verify",
    "stego",
    "Empat level reversibilitas",
    "Bandingkan cover/<nama>.tgs dengan restored/<nama>.restored.tgs. Level 1 butuh --message dari ekstraksi.",
    "presaka verify sample --message halo",
)


def handle_scan(path: Path, profile: str) -> None:
    document, _text = load_tgs(path.read_bytes())
    scan = scan_document(document, profile=profile)
    rows = []
    grouped: dict[str, dict] = {}
    for slot in scan.slots:
        row = grouped.setdefault(
            slot.series.id,
            {"path": slot.series.path, "kind": slot.kind, "prop": slot.prop_name, "slots": 0},
        )
        row["slots"] += 1
    rows = list(grouped.values())
    payload = {"slots": len(scan.slots), "series": rows}
    if state.state.json:
        emit_json(payload)
        return
    if state.state.quiet:
        return
    banner(f"scan  {len(scan.slots)} slot")
    table(
        ["path", "prop", "kind", "slots"],
        [[row["path"], row["prop"], row["kind"], row["slots"]] for row in rows],
    )


def handle_capacity(path: Path, method: str, threshold: int, profile: str) -> None:
    document, _text = load_tgs(path.read_bytes())
    report = capacity(document, method, threshold, profile)
    file_kb = max(path.stat().st_size / 1024, 0.001)
    payload = {
        "method": method,
        "T": threshold,
        "slots": report.slots,
        "header_expandable": report.header_expandable,
        "header_ok": report.header_ok,
        "data_slots": report.data_slots,
        "bits": report.capacity_bits,
        "bytes": report.capacity_bits // 8,
        "bits_per_slot": round(report.capacity_bits / report.slots, 4) if report.slots else 0,
        "bits_per_kb": round(report.capacity_bits / file_kb, 4),
        "transform_slots": report.transform_slots,
        "path_slots": report.path_slots,
        "note": report.note,
    }
    show("capacity", payload)


def handle_embed(
    path: Path,
    message: str | None,
    message_file: Path | None,
    output: Path,
    method: str,
    threshold: int,
    precision: int,
    password: str | None,
    key: str | None,
    profile: str,
    gzip_level: int,
) -> None:
    if message is None and message_file is None:
        raise typer.BadParameter("Isi -m atau --message-file")
    raw = message.encode("utf-8") if message is not None else message_file.read_bytes()  # type: ignore[union-attr]
    result = embed(
        path.read_bytes(),
        raw,
        method=method,
        threshold=threshold,
        precision=precision,
        password=password,
        permute_key=key,
        profile=profile,
        gzip_level=gzip_level,
    )
    from stegiano_core.limits import validate_document
    from stegiano_core.tgs_io import load_tgs

    # The engine already checked the cover. This checks the packed stego before the upload hint.
    document, _text = load_tgs(result.tgs)
    problems = validate_document(document, len(result.tgs))
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_bytes(result.tgs)
    settings.record(
        output,
        {
            "method": result.method,
            "T": result.threshold,
            "prec": precision,
            "profile": profile,
            "gzip_level": gzip_level,
            "key": key is not None,
            "password": password is not None,
            "message_bytes": len(raw),
        },
    )
    payload = {
        "output": str(output),
        "bytes": len(result.tgs),
        "method": result.method,
        "T": result.threshold,
        "bits": result.bits,
        "slots": result.slots,
        "valid": not problems,
        "problems": problems,
    }
    if state.state.json:
        emit_json(
            {
                **payload,
                "next": "Unggah file ini ke @Stickers (/newpack atau /addsticker), lalu kirim stikernya ke penerima.",
            }
        )
    elif not state.state.quiet:
        show("embed", payload)
        if problems:
            warn("; ".join(problems))
        else:
            step("Unggah file ini ke @Stickers (/newpack atau /addsticker), lalu kirim stikernya ke penerima.")
        done(str(output))
    if problems:
        from stegiano_core.errors import ValidationError

        raise ValidationError("; ".join(problems))


def handle_extract(
    path: Path, restore_out: Path | None, password: str | None, key: str | None, profile: str | None = None
) -> None:
    # The header does not store the profile. Take it from the embed record unless the flag names one.
    profile = profile or settings.lookup(path).get("profile") or load_config()["profile"]
    result = extract_or_raise(
        path.read_bytes(),
        password=password,
        permute_key=key,
        profile=profile,
        restore=restore_out is not None,
    )
    if restore_out is not None and result.restored_tgs is not None:
        restore_out.parent.mkdir(parents=True, exist_ok=True)
        restore_out.write_bytes(result.restored_tgs)
    text = (result.message or b"").decode("utf-8", errors="replace")
    show(
        "extract",
        {
            "message": text,
            "method": result.method,
            "T": result.threshold,
            "bits": result.bits,
            "crc_ok": result.crc_ok,
            "restore_out": str(restore_out) if restore_out else "",
        },
    )


def handle_verify(cover: Path, restored: Path, message: str | None) -> None:
    extracted = message.encode("utf-8") if message is not None else None
    report = verify_pair(
        cover.read_bytes(),
        restored.read_bytes(),
        original_message=extracted,
        extracted_message=extracted,
    )
    show(
        "verify",
        {
            "level1_message": report.level1_message,
            "level2_numeric": report.level2_numeric,
            "level3_json": report.level3_json,
            "level4_tgs": report.level4_tgs,
        },
    )


def register(app: typer.Typer) -> None:
    config = load_config()

    @app.command("scan", help=help_text(SCAN))
    def scan_cmd(
        name: str = typer.Argument(..., help="Nama cover atau stego .tgs"),
        profile: str = typer.Option(config["profile"], help="safe atau all"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
    ) -> None:
        """Lokasi slot."""
        handle_scan(layout.existing(name, batch=pick(standalone, batch)), profile)

    @app.command("capacity", help=help_text(CAPACITY))
    def capacity_cmd(
        name: str = typer.Argument(..., help="Nama cover .tgs"),
        method: str = typer.Option(config["method"], "--method", help="pee, de, atau hs"),
        threshold: int = typer.Option(config["T"], "--T", help="Threshold ekspansi"),
        profile: str = typer.Option(config["profile"], help="safe atau all"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
    ) -> None:
        """Estimasi bit."""
        handle_capacity(layout.existing(name, batch=pick(standalone, batch)), method, threshold, profile)

    @app.command("embed", help=help_text(EMBED))
    def embed_cmd(
        name: str | None = typer.Argument(None, help="Nama cover .tgs di cover/"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
        message: str | None = typer.Option(None, "-m", "--message", help="Pesan teks"),
        message_file: Path | None = typer.Option(None, "--message-file", help="File pesan"),
        method: str = typer.Option(config["method"], "--method"),
        threshold: int = typer.Option(config["T"], "--T"),
        precision: int = typer.Option(config["prec"], "--prec", help="0 = digit asli"),
        password: str | None = typer.Option(None, "--password", help="Enkripsi AES-GCM"),
        key: str | None = typer.Option(None, "--key", help="Kunci permutasi slot"),
        profile: str = typer.Option(config["profile"]),
        gzip_level: int = typer.Option(config["gzip_level"]),
    ) -> None:
        """Buat stego."""
        batch = pick(standalone, batch)
        each(
            inputs(name, layout.COVER, batch),
            lambda path: handle_embed(
                path,
                message,
                message_file,
                layout.output(path.name, layout.STEGO, batch),
                method,
                threshold,
                precision,
                password,
                key,
                profile,
                gzip_level,
            ),
        )

    @app.command("extract", help=help_text(EXTRACT))
    def extract_cmd(
        name: str | None = typer.Argument(None, help="Nama stego .tgs di stego/"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
        password: str | None = typer.Option(None, "--password"),
        key: str | None = typer.Option(None, "--key"),
        profile: str | None = typer.Option(None, "--profile", help="safe atau all. Default: profil saat embed"),
    ) -> None:
        """Ekstrak lokal."""
        batch = pick(standalone, batch)
        each(
            inputs(name, layout.STEGO, batch),
            lambda path: handle_extract(
                path, layout.output(path.name, layout.RESTORED, batch), password, key, profile
            ),
        )

    @app.command("verify", help=help_text(VERIFY))
    def verify_cmd(
        name: str = typer.Argument(..., help="Nama dasar, misalnya sample"),
        standalone: bool = standalone_option(),
        batch: str | None = batch_option(),
        message: str | None = typer.Option(None, "--message", help="Pesan yang diharapkan"),
    ) -> None:
        """Cek reversibilitas."""
        batch = pick(standalone, batch)
        handle_verify(
            layout.existing(name, layout.COVER, batch),
            layout.existing(name, layout.RESTORED, batch),
            message,
        )
