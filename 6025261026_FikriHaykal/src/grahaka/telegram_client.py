"""Download a Telegram file. Logs go through ``redact`` first."""

from __future__ import annotations

import hashlib
import logging

import httpx

from grahaka.redact import redact

log = logging.getLogger(__name__)


class TelegramClient:
    def __init__(self, token: str, timeout: float = 20.0) -> None:
        self.token = token
        self.timeout = timeout

    def _api(self, method: str) -> str:
        return f"https://api.telegram.org/bot{self.token}/{method}"

    def get_me(self) -> dict:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(self._api("getMe"))
            response.raise_for_status()
            return response.json()["result"]

    def get_file_path(self, file_id: str) -> str:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(self._api("getFile"), params={"file_id": file_id})
            response.raise_for_status()
            return response.json()["result"]["file_path"]

    def download(self, file_id: str) -> tuple[bytes, str, str]:
        file_path = self.get_file_path(file_id)
        url = f"https://api.telegram.org/file/bot{self.token}/{file_path}"
        log.info("download %s", redact(url, self.token))
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(url)
            response.raise_for_status()
            data = response.content
        return data, hashlib.sha256(data).hexdigest(), hashlib.md5(data).hexdigest()

    def set_webhook(self, public_url: str, secret: str) -> dict:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(
                self._api("setWebhook"),
                json={"url": public_url, "secret_token": secret},
            )
            response.raise_for_status()
            return response.json()

    def webhook_info(self) -> dict:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.get(self._api("getWebhookInfo"))
            response.raise_for_status()
            return response.json()["result"]

    def delete_webhook(self) -> dict:
        with httpx.Client(timeout=self.timeout) as client:
            response = client.post(self._api("deleteWebhook"))
            response.raise_for_status()
            return response.json()
