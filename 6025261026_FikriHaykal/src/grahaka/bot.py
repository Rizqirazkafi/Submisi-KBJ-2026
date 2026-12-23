"""aiogram adapter. Polling posts to the API; it does not import the engine."""

from __future__ import annotations

import asyncio
import logging

import httpx
from aiogram import Bot, Dispatcher, F
from aiogram.types import BufferedInputFile, Message

from grahaka.bot_logic import classify, handle_update, post_extract, save_name
from grahaka.settings import Settings
from grahaka.telegram_client import TelegramClient

log = logging.getLogger(__name__)


def build_dispatcher(settings: Settings) -> Dispatcher:
    dispatcher = Dispatcher()
    bot_token = settings.telegram_bot_token

    async def _download(message: Message) -> bytes | None:
        file_id = None
        if message.sticker and message.sticker.is_animated:
            file_id = message.sticker.file_id
        elif message.document and (message.document.file_name or "").endswith(".tgs"):
            file_id = message.document.file_id
        if not file_id:
            return None
        client = TelegramClient(bot_token)
        data, _sha, _md5 = await asyncio.to_thread(client.download, file_id)
        return data

    @dispatcher.message(F.text.startswith("/"))
    async def on_command(message: Message) -> None:
        reply = handle_update(message.model_dump(), settings)
        if message.text and message.text.startswith("/key"):
            try:
                await message.delete()
            except Exception:
                log.info("tidak bisa menghapus pesan /key")
        await message.answer(reply)

    @dispatcher.message(F.sticker | F.document)
    async def on_file(message: Message) -> None:
        kind = classify({"message": message.model_dump()})
        if kind == "unsupported":
            await message.answer(
                "Hanya stiker animasi TGS yang didukung. Stiker WebP dan video WebM tidak bisa diekstrak."
            )
            return
        try:
            content = await _download(message)
        except Exception:
            await message.answer("Gagal mengunduh file atau waktu unduh habis.")
            return
        if content is None:
            await message.answer("File stiker tidak terunduh.")
            return
        async with httpx.AsyncClient(base_url=settings.grahaka_api_url, timeout=30) as async_client:
            # Sync client keeps the tested POST helper; run it off the loop.
            def _call() -> dict:
                with httpx.Client(base_url=settings.grahaka_api_url, timeout=30) as client:
                    from grahaka.store import KeyStore

                    password = KeyStore(settings.database_path).get_password(message.chat.id)
                    text = message.text or ""
                    if message.reply_to_message and message.reply_to_message.text:
                        # /info and /restore are on the message this sticker replies to, not on the sticker.
                        text = message.reply_to_message.text
                    return post_extract(
                        client,
                        content,
                        password,
                        restore=text.startswith("/restore"),
                        metadata_only=text.startswith("/info"),
                        save=True,
                        name=save_name(message.model_dump()),
                    )

            payload = await asyncio.to_thread(_call)
        from grahaka.bot_logic import reply_for

        await message.answer(reply_for(payload, metadata_only=(message.text or "").startswith("/info")))
        if payload.get("restore_b64"):
            import base64

            raw = base64.b64decode(payload["restore_b64"])
            await message.answer_document(BufferedInputFile(raw, filename="restored.tgs"))

    return dispatcher


async def poll(settings: Settings) -> None:
    bot = Bot(settings.telegram_bot_token)
    await build_dispatcher(settings).start_polling(bot)
