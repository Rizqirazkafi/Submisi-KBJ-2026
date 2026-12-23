"""Presaka CLI. Preferred entrypoint: ``python -m presaka``."""

from __future__ import annotations

import typer

from presaka import state
from presaka.commands import dataset, eval as eval_commands, file as file_commands, meta, stego
from presaka.style import fail
from stegiano_core.errors import StegianoError

app = typer.Typer(no_args_is_help=True, help="Presaka — reversible data hiding for TGS stickers.")
docs_app = typer.Typer(no_args_is_help=True, help="Dokumentasi yang di-generate dari registry.")
dataset_app = typer.Typer(no_args_is_help=True, help="Normalisasi dataset Lottie.")
app.add_typer(docs_app, name="docs")
app.add_typer(dataset_app, name="dataset")


@app.callback()
def _global(
    json_output: bool = typer.Option(False, "--json", help="Cetak JSON"),
    verbose: bool = typer.Option(False, "--verbose", help="Lebih banyak log"),
    quiet: bool = typer.Option(False, "--quiet", help="Hanya error"),
) -> None:
    """CLI pengirim. Logika ada di stegiano_core."""
    state.state.json = json_output
    state.state.verbose = verbose
    state.state.quiet = quiet


def main() -> None:
    try:
        app()
    except StegianoError as exc:
        fail(str(exc), exc.hint)
        raise SystemExit(exc.exit_code) from exc


meta.register(app, docs_app)
file_commands.register(app)
stego.register(app)
eval_commands.register(app)
dataset.register(app, dataset_app)
