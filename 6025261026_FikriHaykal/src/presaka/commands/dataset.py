"""Dataset commands: normalize, batch, report."""

from __future__ import annotations

import csv
import hashlib
import json
import shutil
import time
from datetime import datetime
from pathlib import Path

import typer

from presaka import settings, state
from presaka.config import load_batch
from presaka.registry import add, help_text
from presaka.style import done, ok, step, warn
from stegiano_core import layout
from stegiano_core.engine import ABLATIONS, capacity, embed, extract
from stegiano_core.errors import StegianoError
from stegiano_core.verify import verify_pair
from stegiano_core.normalize import normalize_document
from stegiano_core.tgs_io import gzip_bytes, load_json_text, load_tgs, pack_tgs

NORMALIZE = add(
    "dataset normalize",
    "dataset",
    "Sesuaikan animasi ke aturan Telegram",
    "Set 512x512, 60 fps, tgs=1, dan skala durasi bila lebih dari 3 detik. Bekerja di data/batch/<nama>/cover/.",
    "presaka dataset normalize exp1",
)
BATCH = add(
    "batch",
    "dataset",
    "Satu kombinasi eksperimen pada semua cover",
    "Untuk setiap cover di data/batch/<nama>/cover/: kapasitas, embed, extract, cek level 1-4, lalu metrics. "
    "Satu run memakai satu kombinasi metode, T, presisi, profil, kunci, dan pesan, jadi tiap kombinasi punya folder batch sendiri. "
    "Menulis stego/, restored/, metrics/ (dengan summary.csv dan .html), dan results/batch.csv beserta run.json.",
    "presaka batch R01 --method pee --T 1 --prec 0 --message-file config/pesan-panjang.txt",
)
REPORT = add(
    "report",
    "dataset",
    "Grafik dari CSV",
    "Baca data/batch/<nama>/results/batch.csv, simpan kurva kapasitas lawan ukuran dan bar per kelas ke figures/.",
    "presaka report exp1",
)


def handle_normalize(folder: Path) -> int:
    count = 0
    for path in sorted(folder.rglob("*")):
        if path.suffix.lower() not in {".json", ".tgs"}:
            continue
        if path.suffix.lower() == ".tgs":
            document, _text = load_tgs(path.read_bytes())
        else:
            document = load_json_text(path.read_text(encoding="utf-8"))
        notes = normalize_document(document)
        packed, _text = pack_tgs(document)
        # JSON sources are written as a sibling .tgs. An existing .tgs is overwritten in place.
        target = path.with_suffix(".tgs")
        target.write_bytes(packed)
        count += 1
        if state.state.verbose:
            step(f"{path.name}: {', '.join(notes)}")
    if not state.state.quiet:
        ok(f"normalized {count} file")
    return count


# Columns copied from the metrics payload into batch.csv, so one CSV holds the whole run.
_METRIC_COLUMNS = (
    "coord_psnr",
    "coord_mse",
    "coord_changed",
    "coord_max_abs_error",
    "coord_ssim_mean",
    "coord_ssim_min",
    "pixel_psnr_mean",
    "pixel_psnr_min",
    "pixel_ssim_mean",
    "pixel_ssim_min",
    "pixel_identical_frames",
    "pixel_error",
)


def _ber(expected: bytes, got: bytes | None) -> float | None:
    if got is None:
        return None
    width = max(len(expected), len(got), 1)
    return sum(a != b for a, b in zip(expected.ljust(width, b"\0"), got.ljust(width, b"\0"))) / width


def _run_one(path: Path, name: str, run: dict, message: bytes, key: str | None, mode: str) -> dict:
    """Capacity, embed, extract, the four levels, and metrics for one cover. A failure is kept in ``error``."""
    from presaka.commands.eval import handle_metrics

    raw = path.read_bytes()
    method, threshold, precision, profile = run["method"], int(run["T"]), int(run["prec"]), run["profile"]
    # Distortion-only embed (see engine.embed); its stego is not extractable, so extract and levels are skipped.
    ablation = run.get("ablation") or None
    row: dict = {
        "file": path.name,
        "method": method,
        "T": threshold,
        "prec": precision,
        "profile": profile,
        "key": key is not None,
        "message_bytes": len(message),
        "bytes_before": len(raw),
    }
    try:
        document, _text = load_tgs(raw)
        report = capacity(document, method, threshold, profile, precision)
        row.update(
            {
                "slots": report.slots,
                "transform_slots": report.transform_slots,
                "path_slots": report.path_slots,
                "class": "path" if report.path_slots > report.transform_slots else "transform",
                "header_ok": report.header_ok,
                "capacity_bits": report.capacity_bits,
                "bits_per_kb": round(report.capacity_bits / max(len(raw) / 1024, 0.001), 4),
                "bits_per_slot": round(report.capacity_bits / report.slots, 6) if report.slots else 0,
                "payload_bits": len(message) * 8,
                "embedding_rate": round(len(message) * 8 / report.capacity_bits, 6) if report.capacity_bits else "",
            }
        )
        started = time.perf_counter()
        result = embed(
            raw,
            message,
            method=method,
            threshold=threshold,
            precision=precision,
            permute_key=key,
            profile=profile,
            gzip_level=int(run["gzip_level"]),
            ablation=ablation,
        )
        if ablation:
            row["ablation"] = ablation
        row["embed_ms"] = round((time.perf_counter() - started) * 1000, 1)
        stego = layout.output(path.name, layout.STEGO, name)
        stego.parent.mkdir(parents=True, exist_ok=True)
        stego.write_bytes(result.tgs)
        settings.record(
            stego,
            {
                "method": method,
                "T": threshold,
                "prec": precision,
                "profile": profile,
                "gzip_level": int(run["gzip_level"]),
                "key": key is not None,
                "password": False,
                "message_bytes": len(message),
                **({"ablation": ablation} if ablation else {}),
            },
        )
        row["bytes_after"] = len(result.tgs)
        row["bytes_delta"] = len(result.tgs) - len(raw)
        if ablation:
            return _metrics_only(row, path, stego, name, profile, key, mode)
        started = time.perf_counter()
        out = extract(result.tgs, permute_key=key, profile=profile, restore=True)
        row["extract_ms"] = round((time.perf_counter() - started) * 1000, 1)
        row["crc_ok"] = out.crc_ok
        row["ber"] = _ber(message, out.message)
        if out.restored_tgs is None:
            raise StegianoError(out.error or "ekstraksi tidak menghasilkan restored", 4)
        restored = layout.output(path.name, layout.RESTORED, name)
        restored.parent.mkdir(parents=True, exist_ok=True)
        restored.write_bytes(out.restored_tgs)
        levels = verify_pair(raw, out.restored_tgs, message, out.message)
        row.update(
            {
                "level1": levels.level1_message,
                "level2": levels.level2_numeric,
                "level3": levels.level3_json,
                "level4": levels.level4_tgs,
            }
        )
        try:
            text = message.decode("utf-8")
        except UnicodeDecodeError:
            text = None
        # The per-file metrics page and JSON, without printing a block for every cover.
        quiet, state.state.quiet = state.state.quiet, True
        try:
            payload = handle_metrics(
                path, stego, text, mode, profile, layout.output(path.name, layout.METRICS, name), key=key
            )
        finally:
            state.state.quiet = quiet
        row.update({column: payload.get(column, "") for column in _METRIC_COLUMNS})
        row["_metrics"] = payload
        row["error"] = ""
    except Exception as exc:  # noqa: BLE001 — a cover that fails is a result of the run, not a reason to stop
        row["error"] = str(exc)
    return row


def _metrics_only(row: dict, path: Path, stego: Path, name: str, profile: str, key: str | None, mode: str) -> dict:
    """Ablation rows: no extract and no levels, only metrics. The header read inside metrics may fail CRC."""
    from presaka.commands.eval import handle_metrics

    row.update({column: "" for column in ("extract_ms", "crc_ok", "ber", "level1", "level2", "level3", "level4")})
    quiet, state.state.quiet = state.state.quiet, True
    try:
        payload = handle_metrics(
            path, stego, None, mode, profile, layout.output(path.name, layout.METRICS, name), key=key
        )
    finally:
        state.state.quiet = quiet
    row.update({column: payload.get(column, "") for column in _METRIC_COLUMNS})
    row["_metrics"] = payload
    row["error"] = ""
    return row


def handle_batch(name: str, run: dict, message: bytes, key: str | None, mode: str, config: Path | None) -> Path:
    """Run one combination on every cover of the batch and write ``results/batch.csv``."""
    from presaka.commands.eval import _write_summary

    covers = layout.listing(layout.COVER, name)
    if not covers:
        raise StegianoError(f"Tidak ada .tgs di {layout.folder(layout.COVER, name)}", 2)
    results = layout.folder(layout.RESULTS, name)
    results.mkdir(parents=True, exist_ok=True)
    # A cover that fails this run must not leave the stego of an earlier run behind, so the
    # outputs of the last run in this folder go first. cover/ and results/figures/ stay.
    for kind, patterns in (
        (layout.STEGO, ("*.stego.tgs", settings.FILE_NAME)),
        (layout.RESTORED, ("*.restored.tgs",)),
        (layout.METRICS, ("*.metrics.json", "*.metrics.html", "summary.csv", "summary.html")),
        (layout.RESULTS, ("batch.csv", "run.json")),
    ):
        for pattern in patterns:
            for stale in layout.folder(kind, name).glob(pattern):
                stale.unlink()
    rows: list[dict] = []
    for path in covers:
        row = _run_one(path, name, run, message, key, mode)
        rows.append(row)
        if state.state.quiet:
            continue
        if row["error"]:
            warn(f"{path.name}: {row['error']}")
        elif row.get("ablation"):
            step(f"{path.name}: ablasi {row['ablation']}, PSNR koordinat {row.get('coord_psnr', '')}")
        else:
            step(
                f"{path.name}: kapasitas {row['capacity_bits']} bit, level 2 {'ya' if row['level2'] else 'TIDAK'}, "
                f"PSNR koordinat {row.get('coord_psnr', '')}"
            )
    metrics_rows = [row.pop("_metrics") for row in rows if "_metrics" in row]
    fields: list[str] = []
    for row in rows:
        fields.extend(field for field in row if field not in fields)
    output = results / "batch.csv"
    with output.open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    if metrics_rows:
        _write_summary(metrics_rows, layout.folder(layout.METRICS, name) / "summary.csv", name)
    succeeded = [row for row in rows if not row["error"]]
    # How this folder was made. The key and the message text are not written, only whether a key was used.
    record = {
        "batch": name,
        "method": run["method"],
        "T": int(run["T"]),
        "prec": int(run["prec"]),
        "profile": run["profile"],
        "gzip_level": int(run["gzip_level"]),
        "key": key is not None,
        "message_bytes": len(message),
        "message_sha256": hashlib.sha256(message).hexdigest(),
        "mode": mode,
        "covers": len(rows),
        "succeeded": len(succeeded),
        "level2_passed": sum(1 for row in succeeded if row.get("level2")),
        "at": datetime.now().isoformat(timespec="seconds"),
    }
    if run.get("ablation"):
        record["ablation"] = run["ablation"]
    (results / "run.json").write_text(json.dumps(record, ensure_ascii=False, indent=2), encoding="utf-8")
    if config is not None and config.is_file():
        shutil.copyfile(config, results / "presaka.toml")
    if not state.state.quiet:
        failed = len(rows) - len(succeeded)
        ok(f"{len(succeeded)}/{len(rows)} cover berhasil, level 2 lolos {record['level2_passed']}")
        if failed:
            warn(f"{failed} cover gagal; alasannya ada di kolom error")
        done(str(output))
    return output


def handle_report(csv_path: Path, out_dir: Path) -> None:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    with csv_path.open(encoding="utf-8") as handle:
        rows = list(csv.DictReader(handle))
    out_dir.mkdir(parents=True, exist_ok=True)
    by_method: dict[str, list[tuple[float, float]]] = {}
    classes: dict[str, list[float]] = {}
    for row in rows:
        # A failed embed has an error and no stego size, so it stays off the plots.
        bits_text = row.get("capacity_bits") or row.get("bits")
        if not bits_text or row.get("error") and not row.get("bytes_after"):
            continue
        try:
            bits = float(bits_text)
            size = float(row["bytes_after"] or row["bytes_before"])
        except ValueError:
            continue
        by_method.setdefault(row.get("method", "?"), []).append((bits, size))
        classes.setdefault(row.get("class", "?"), []).append(bits)
    figure, axis = plt.subplots()
    for method, points in by_method.items():
        axis.scatter([item[0] for item in points], [item[1] for item in points], label=method)
    axis.set_xlabel("capacity bits")
    axis.set_ylabel("stego bytes")
    axis.legend()
    figure.savefig(out_dir / "capacity_vs_size.png")
    plt.close(figure)
    figure, axis = plt.subplots()
    labels = list(classes)
    means = [sum(values) / len(values) if values else 0 for values in classes.values()]
    axis.bar(labels, means)
    axis.set_ylabel("mean capacity bits")
    figure.savefig(out_dir / "capacity_by_class.png")
    plt.close(figure)
    if not state.state.quiet:
        done(str(out_dir))


def _covers(name: str) -> Path:
    folder = layout.folder(layout.COVER, name)
    if not folder.is_dir():
        raise StegianoError(f"Folder batch tidak ada: {folder}", 2, f"Buat {folder}/ lalu isi dengan .tgs atau .json")
    return folder


def register(app: typer.Typer, dataset_app: typer.Typer) -> None:
    @dataset_app.command("normalize", help=help_text(NORMALIZE))
    def normalize_cmd(name: str = typer.Argument(..., help="Nama batch")) -> None:
        """Normalisasi dataset."""
        handle_normalize(_covers(name))

    @app.command("batch", help=help_text(BATCH))
    def batch_cmd(
        name: str = typer.Argument(..., help="Nama batch, satu folder per kombinasi"),
        config: Path = typer.Option(Path("config/presaka.toml"), "--config"),
        method: str | None = typer.Option(None, "--method", help="pee, de, atau hs. Default: [embed]"),
        threshold: int | None = typer.Option(None, "--T", help="Default: [embed]"),
        precision: int | None = typer.Option(None, "--prec", help="0 = digit asli. Default: [embed]"),
        profile: str | None = typer.Option(None, "--profile", help="safe atau all. Default: [embed]"),
        gzip_level: int | None = typer.Option(None, "--gzip-level", help="Default: [embed]"),
        message: str | None = typer.Option(None, "-m", "--message", help="Pesan teks. Default: [batch]"),
        message_file: Path | None = typer.Option(None, "--message-file", help="Byte pesan dari file"),
        key: str | None = typer.Option(None, "--key", help="Kunci permutasi slot. Tidak ditulis ke file"),
        mode: str = typer.Option("both", "--mode", help="Metrics: pixel, coordinate, atau both"),
        ablation: str = typer.Option(
            "", "--ablation",
            help="Hanya untuk ukur distorsi, stego tidak bisa di-extract: no_padding, header_only, atau header_aux. Butuh --prec 0",
        ),
    ) -> None:
        """Satu kombinasi."""
        _covers(name)
        if ablation and ablation not in ABLATIONS:
            raise typer.BadParameter(f"--ablation harus salah satu dari {', '.join(a for a in ABLATIONS if a)}")
        run = load_batch(config)
        if run["ignored"] and not state.state.quiet:
            warn(f"[batch] {', '.join(run['ignored'])} diabaikan: satu run = satu kombinasi, pakai flag per run")
        for field, value in (
            ("method", method),
            ("T", threshold),
            ("prec", precision),
            ("profile", profile),
            ("gzip_level", gzip_level),
        ):
            if value is not None:
                run[field] = value
        if message is not None and message_file is not None:
            raise typer.BadParameter("Pilih salah satu: -m atau --message-file")
        if message is not None:
            raw = message.encode("utf-8")
        elif message_file is not None:
            raw = message_file.read_bytes()
        elif run["message_file"]:
            raw = Path(run["message_file"]).read_bytes()
        else:
            raw = str(run["message"]).encode("utf-8")
        if ablation:
            if int(run["prec"]) != 0:
                raise typer.BadParameter("--ablation butuh --prec 0")
            run["ablation"] = ablation
        handle_batch(name, run, raw, key, mode, config)

    @app.command("report", help=help_text(REPORT))
    def report_cmd(name: str = typer.Argument(..., help="Nama batch")) -> None:
        """Grafik laporan."""
        results = layout.folder(layout.RESULTS, name)
        csv_path = results / "batch.csv"
        if not csv_path.is_file():
            raise StegianoError(f"File tidak ada: {csv_path}", 2, f"Jalankan dulu: presaka batch {name}")
        handle_report(csv_path, results / "figures")

    _ = json
    _ = gzip_bytes
