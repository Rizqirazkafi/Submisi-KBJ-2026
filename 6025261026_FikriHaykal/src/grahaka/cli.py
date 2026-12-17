"""Grahaka CLI. Preferred entrypoint: ``python -m grahaka``."""

from __future__ import annotations

import typer

from grahaka.registry import SPECS, help_text
from grahaka.settings import Settings
from grahaka.style import banner, bold, dim, emit_json, fail, kv, ok, warn
from stegiano_core import layout

app = typer.Typer(no_args_is_help=True, help="Grahaka — API dan bot @Stegiano.")
webhook_app = typer.Typer(no_args_is_help=True, help="Kelola webhook Telegram.")
docs_app = typer.Typer(no_args_is_help=True, help="Dokumentasi CLI penerima.")
app.add_typer(webhook_app, name="webhook")
app.add_typer(docs_app, name="docs")


@app.command("doctor", help=help_text("doctor"))
def doctor() -> None:
    """Cek token dan konfigurasi tanpa mencetak rahasia."""
    settings = Settings()
    payload = {
        "token": "set" if settings.telegram_bot_token else "missing",
        "api_url": settings.grahaka_api_url,
        "webhook_path": settings.webhook_path_secret,
        "allowed_chats": len(settings.allowed_ids()),
    }
    if settings.telegram_bot_token:
        from grahaka.telegram_client import TelegramClient

        try:
            me = TelegramClient(settings.telegram_bot_token).get_me()
            payload["bot"] = me.get("username", "")
        except Exception as exc:  # noqa: BLE001
            payload["bot_error"] = str(exc)
    banner("doctor")
    for key, value in payload.items():
        kv(key, value)
    if payload.get("token") == "set" and "bot_error" not in payload:
        ok(str(payload.get("bot") or "token set"))


@app.command("serve", help=help_text("serve"))
def serve(host: str = typer.Option("127.0.0.1", "--host"), port: int = typer.Option(8000, "--port")) -> None:
    """Jalankan web service."""
    import uvicorn

    uvicorn.run("grahaka.api:create_app", factory=True, host=host, port=port)


@app.command("bot", help=help_text("bot"))
def bot(mode: str = typer.Option("polling", "--mode", help="polling atau webhook")) -> None:
    """Jalankan bot."""
    settings = Settings()
    if not settings.telegram_bot_token:
        fail("TELEGRAM_BOT_TOKEN kosong", "Isi .env. Jangan tempel token di chat.")
        raise typer.Exit(5)
    if mode == "polling":
        import asyncio

        from grahaka.bot import poll

        asyncio.run(poll(settings))
        return
    if mode == "webhook":
        warn("Webhook dilayani oleh `grahaka serve`. Set URL dengan `webhook set`.")
        return
    fail("mode harus polling atau webhook")
    raise typer.Exit(2)


@webhook_app.command("set", help=help_text("webhook set"))
def webhook_set(public_url: str = typer.Argument(..., help="URL HTTPS publik")) -> None:
    """setWebhook."""
    settings = Settings()
    from grahaka.telegram_client import TelegramClient

    result = TelegramClient(settings.telegram_bot_token).set_webhook(
        public_url.rstrip("/") + f"/telegram/webhook/{settings.webhook_path_secret}",
        settings.webhook_secret,
    )
    banner("webhook set")
    emit_json(result)


@webhook_app.command("info", help=help_text("webhook info"))
def webhook_info() -> None:
    """getWebhookInfo."""
    settings = Settings()
    from grahaka.telegram_client import TelegramClient

    banner("webhook info")
    emit_json(TelegramClient(settings.telegram_bot_token).webhook_info())


@webhook_app.command("delete", help=help_text("webhook delete"))
def webhook_delete() -> None:
    """deleteWebhook."""
    settings = Settings()
    from grahaka.telegram_client import TelegramClient

    banner("webhook delete")
    emit_json(TelegramClient(settings.telegram_bot_token).delete_webhook())


@app.command("fetch", help=help_text("fetch"))
def fetch(file_id: str = typer.Argument(...)) -> None:
    """Unduh .tgs dari Bot API."""
    settings = Settings()
    from grahaka.service import perform_extract
    from grahaka.telegram_client import TelegramClient

    data, sha, md5 = TelegramClient(settings.telegram_bot_token).download(file_id)
    # Same rule as the bot: only a stego is kept, under data/bot_stegiano/.
    payload = perform_extract(data, metadata_only=True, save=True, name=file_id)
    banner("fetch")
    kv("found", payload["found"])
    if payload["found"]:
        kv("out", layout.path_for(file_id, layout.STEGO, source=layout.BOT))
    kv("bytes", len(data))
    kv("sha256", sha)
    kv("md5", md5)


@app.command("commands", help=help_text("commands"))
def commands_cmd() -> None:
    """Daftar perintah penerima."""
    banner("commands")
    width = max(len(spec.name) for spec in SPECS)
    for spec in SPECS:
        print(f"  {bold(spec.name.ljust(width))}  {dim(spec.short)}")


@docs_app.command("generate", help=help_text("docs generate"))
def docs_generate() -> None:
    """Tunjuk dokumen penerima."""
    ok("README.md")


def main() -> None:
    app()
