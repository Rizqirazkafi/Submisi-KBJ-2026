"""Decide what the bot replies. Extraction goes through HTTP when a client is passed.

The polling process posts to the API. Inside the webhook process, ``client``
may be an ASGI client or omitted, in which case extraction calls the service
directly so a single worker does not deadlock on itself.
"""

from __future__ import annotations

import httpx

from grahaka.guard import allow
from grahaka.service import perform_extract
from grahaka.settings import Settings
from grahaka.store import KeyStore


def post_extract(
    client: httpx.Client,
    content: bytes,
    password: str | None,
    restore: bool = False,
    metadata_only: bool = False,
    save: bool = False,
    name: str | None = None,
) -> dict:
    response = client.post(
        "/api/v1/extract",
        files={"file": ("sticker.tgs", content, "application/octet-stream")},
        data={
            "password": password or "",
            "restore": "true" if restore else "false",
            "metadata_only": "true" if metadata_only else "false",
            "save": "true" if save else "false",
            "name": name or "",
        },
    )
    response.raise_for_status()
    return response.json()


def save_name(message: dict) -> str | None:
    """Name under data/bot_stegiano. A sticker has no file name, so its file_unique_id is used."""
    sticker = message.get("sticker") or {}
    if sticker.get("file_unique_id"):
        return str(sticker["file_unique_id"])
    document = message.get("document") or {}
    if document.get("file_name"):
        # layout.base_name strips folders and unsafe characters from this user-controlled name.
        return str(document["file_name"])
    if document.get("file_unique_id"):
        return str(document["file_unique_id"])
    return None


def reply_for(payload: dict, metadata_only: bool = False) -> str:
    if payload.get("error") == "password_required":
        return "Pesan terenkripsi. Kirim /key <password> di chat ini, lalu teruskan stikernya lagi."
    if payload.get("error") == "password_wrong":
        return "Password salah atau tag AEAD tidak cocok."
    if payload.get("error") == "crc":
        return "CRC gagal: data rusak atau bukan stiker Stegiano."
    if not payload.get("found"):
        return "Stiker ini tidak mengandung pesan Stegiano."
    if metadata_only:
        return (
            f"metode={payload.get('method')} T={payload.get('T')} "
            f"sha256={payload.get('sha256')} crc_ok={payload.get('crc_ok')}"
        )
    return (
        f"{payload.get('message')}\n"
        f"metode={payload.get('method')} T={payload.get('T')} "
        f"sha256={payload.get('sha256')} crc_ok={payload.get('crc_ok')} "
        f"elapsed_ms={payload.get('elapsed_ms')}"
    )


def classify(update: dict) -> str:
    message = update.get("message") or {}
    if "text" in message and str(message["text"]).startswith("/"):
        return "command"
    sticker = message.get("sticker")
    if sticker:
        if sticker.get("is_animated"):
            return "tgs"
        return "unsupported"
    document = message.get("document")
    if document and str(document.get("file_name", "")).endswith(".tgs"):
        return "tgs"
    if message:
        return "unsupported"
    return "ignore"


def handle_update(update: dict, settings: Settings, content: bytes | None = None, client: httpx.Client | None = None) -> str:
    """Return the text the bot should send. ``content``, when given, skips the Telegram download."""
    kind = classify(update)
    message = update.get("message") or {}
    chat = message.get("chat") or {}
    chat_id = int(chat.get("id", 0))
    allowed = settings.allowed_ids()
    if allowed and chat_id not in allowed:
        return "Chat ini tidak ada di whitelist."
    if not allow(chat_id):
        return "Terlalu banyak permintaan. Coba lagi sebentar."
    if kind == "command":
        return _command(message, settings)
    if kind == "unsupported":
        return "Hanya stiker animasi TGS yang didukung. Stiker WebP dan video WebM tidak bisa diekstrak."
    if kind != "tgs":
        return ""
    if content is None:
        return "File stiker tidak terunduh."
    if len(content) > settings.grahaka_max_bytes:
        return "File terlalu besar."
    store = KeyStore(settings.database_path)
    password = store.get_password(chat_id)
    text = str(message.get("text") or "")
    metadata_only = text.startswith("/info")
    restore = text.startswith("/restore")
    name = save_name(message)
    if client is not None:
        # Polling posts to the API process. No client means this worker calls the service in-process.
        payload = post_extract(client, content, password, restore, metadata_only, save=True, name=name)
    else:
        payload = perform_extract(content, password, restore, metadata_only, save=True, name=name)
    return reply_for(payload, metadata_only=metadata_only)


def _command(message: dict, settings: Settings) -> str:
    text = str(message.get("text") or "")
    chat_id = int((message.get("chat") or {}).get("id", 0))
    command = text.split()[0]
    if command in {"/start", "/help"}:
        return (
            "Teruskan stiker animasi ke bot ini. "
            "Perintah: /status, /key <password>, /info (balas ke stiker), /restore (balas ke stiker)."
        )
    if command == "/status":
        return "Grahaka siap. Mode ekstraksi lewat POST /api/v1/extract."
    if command == "/key":
        parts = text.split(maxsplit=1)
        if len(parts) < 2:
            return "Pakai: /key <password>"
        KeyStore(settings.database_path).set_password(chat_id, parts[1].strip())
        return "Password disimpan untuk chat ini. Hapus pesan /key dari riwayat kalau klien Telegram mengizinkan."
    if command == "/info":
        return "Balas perintah ini ke stiker animasi."
    if command == "/restore":
        return "Balas perintah ini ke stiker animasi untuk menerima cover pulih."
    return "Perintah tidak dikenal. Kirim /help."
