"""FastAPI app. OpenAPI lives at ``/docs``."""

from __future__ import annotations

import logging

from fastapi import FastAPI, File, Form, Header, HTTPException, UploadFile
from pydantic import BaseModel, Field

from grahaka.service import perform_extract
from grahaka.settings import Settings
from grahaka.telegram_client import TelegramClient

log = logging.getLogger(__name__)


class FileIdBody(BaseModel):
    file_id: str = Field(examples=["AgAD..."])
    password: str | None = None
    restore: bool = False


class ExtractResponse(BaseModel):
    found: bool
    message: str | None = None
    method: str | None = None
    T: int | None = None
    bits: int = 0
    sha256: str
    md5: str
    crc_ok: bool
    elapsed_ms: float
    error: str | None = None
    restore_b64: str | None = None


def _file_id(update: dict) -> str | None:
    message = update.get("message") or {}
    sticker = message.get("sticker") or {}
    if sticker.get("is_animated") and sticker.get("file_id"):
        return str(sticker["file_id"])
    document = message.get("document") or {}
    if str(document.get("file_name", "")).endswith(".tgs") and document.get("file_id"):
        return str(document["file_id"])
    return None


def create_app(settings: Settings | None = None) -> FastAPI:
    settings = settings or Settings()
    app = FastAPI(
        title="Grahaka",
        version="0.1.0",
        description="Ekstraksi buta pesan dari stiker TGS. Bot memanggil POST /api/v1/extract.",
    )
    app.state.settings = settings

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "grahaka"}

    @app.post("/api/v1/extract", response_model=ExtractResponse)
    async def extract_route(
        file: UploadFile = File(...),
        password: str = Form(default=""),
        restore: str = Form(default="false"),
        metadata_only: str = Form(default="false"),
        save: str = Form(default="false"),
        name: str = Form(default=""),
    ) -> dict:
        data = await file.read()
        if len(data) > settings.grahaka_max_bytes:
            raise HTTPException(status_code=413, detail="File melebihi batas ukuran")
        # Multipart fields arrive as strings, not booleans. Only the bot sends save=true.
        return perform_extract(
            data,
            password or None,
            restore.lower() == "true",
            metadata_only.lower() == "true",
            save.lower() == "true",
            name or None,
        )

    @app.post("/api/v1/extract/by-file-id", response_model=ExtractResponse)
    def extract_by_file_id(body: FileIdBody) -> dict:
        if not settings.telegram_bot_token:
            raise HTTPException(status_code=500, detail="Token bot tidak di-set")
        client = TelegramClient(settings.telegram_bot_token)
        data, _sha, _md5 = client.download(body.file_id)
        if len(data) > settings.grahaka_max_bytes:
            raise HTTPException(status_code=413, detail="File melebihi batas ukuran")
        return perform_extract(data, body.password, body.restore, False)

    @app.post("/telegram/webhook/{secret_path}")
    async def webhook(
        secret_path: str,
        update: dict,
        x_telegram_bot_api_secret_token: str | None = Header(default=None),
    ) -> dict:
        if secret_path != settings.webhook_path_secret:
            raise HTTPException(status_code=404, detail="Not found")
        if settings.webhook_secret and x_telegram_bot_api_secret_token != settings.webhook_secret:
            raise HTTPException(status_code=401, detail="Secret token webhook salah")
        from grahaka.bot_logic import handle_update
        from grahaka.telegram_client import TelegramClient

        content = None
        file_id = _file_id(update)
        if file_id and settings.telegram_bot_token:
            content, _sha, _md5 = TelegramClient(settings.telegram_bot_token).download(file_id)
        # No HTTP client: handle_update calls the service, so this process does not POST to itself.
        reply = handle_update(update, settings, content=content)
        return {"ok": True, "reply": reply}

    return app
