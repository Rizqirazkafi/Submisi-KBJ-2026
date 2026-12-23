"""Environment. The token is never printed."""

from __future__ import annotations

from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    telegram_bot_token: str = Field(
        default="",
        validation_alias=AliasChoices("TELEGRAM_BOT_TOKEN", "BOT_TOKEN"),
    )
    webhook_secret: str = ""
    webhook_path_secret: str = "grahaka"
    grahaka_api_url: str = "http://127.0.0.1:8000"
    grahaka_allowed_chats: str = ""
    grahaka_max_bytes: int = 70000
    database_path: str = "data/grahaka.sqlite"

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    def allowed_ids(self) -> set[int]:
        if not self.grahaka_allowed_chats.strip():
            return set()
        return {int(part) for part in self.grahaka_allowed_chats.split(",") if part.strip()}
