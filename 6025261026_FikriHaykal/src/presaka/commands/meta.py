"""General commands: doctor, commands, docs."""

from __future__ import annotations

import importlib
import sys

import typer

from presaka import state
from presaka.registry import SPECS, add, help_text
from presaka.style import banner, bold, dim, emit_json, kv, ok
from stegiano_core import __version__, layout
from stegiano_core.errors import EnvironmentError_

DOCTOR = add(
    "doctor",
    "umum",
    "Cek environment",
    "Versi Python, dependensi, folder data, dan renderer opsional.",
    "presaka doctor",
)
COMMANDS = add(
    "commands",
    "umum",
    "Daftar perintah",
    "Semua command yang terdaftar beserta ringkasan satu baris.",
    "presaka commands",
)
DOCS = add(
    "docs generate",
    "umum",
    "Generate dokumentasi perintah",
    "Command details live in README.md. This command does not write a generated file.",
    "presaka docs generate",
)


def handle_doctor() -> dict:
    problems: list[str] = []
    if sys.version_info < (3, 11):
        problems.append(f"Python {sys.version.split()[0]} terlalu lama; butuh 3.11+")
    modules = {}
    for name in ("typer", "rich", "cryptography", "numpy", "PIL", "skimage", "matplotlib"):
        try:
            importlib.import_module(name)
            modules[name] = "ok"
        except ImportError:
            modules[name] = "missing"
            if name in {"typer", "rich", "cryptography"}:
                problems.append(f"modul {name} belum terpasang")
    renderer = "missing"
    for candidate in ("rlottie_python", "rlottie"):
        try:
            importlib.import_module(candidate)
            renderer = candidate
            break
        except ImportError:
            continue
    folders = {}
    for path in layout.all_folders():
        folders[str(path)] = path.is_dir()
        if not path.is_dir():
            problems.append(f"folder {path} tidak ada")
    payload = {
        "version": __version__,
        "python": sys.version.split()[0],
        "modules": modules,
        "renderer": renderer,
        "folders": folders,
        "ok": not problems,
        "problems": problems,
    }
    if problems:
        raise EnvironmentError_("; ".join(problems), "pip install -r requirements.txt")
    return payload


def handle_docs_generate() -> None:
    if not state.state.quiet:
        ok("README.md")


def register(app: typer.Typer, docs_app: typer.Typer) -> None:
    @app.command("doctor", help=help_text(DOCTOR))
    def doctor_cmd() -> None:
        """Cek environment."""
        payload = handle_doctor()
        if state.state.json:
            emit_json(payload)
        elif not state.state.quiet:
            banner("doctor")
            kv("version", payload["version"])
            kv("python", payload["python"])
            kv("renderer", payload["renderer"])
            for name, status in payload["modules"].items():
                kv(name, status)
            ok(f"presaka {payload['version']}")

    @app.command("commands", help=help_text(COMMANDS))
    def commands_cmd() -> None:
        """Daftar perintah."""
        if state.state.json:
            emit_json([{"name": spec.name, "group": spec.group, "short": spec.short} for spec in SPECS])
            return
        banner("commands")
        width = max(len(spec.name) for spec in SPECS)
        for spec in SPECS:
            print(f"  {bold(spec.name.ljust(width))}  {dim(spec.short)}")

    @docs_app.command("generate", help=help_text(DOCS))
    def docs_generate_cmd() -> None:
        """Tulis markdown perintah."""
        handle_docs_generate()
