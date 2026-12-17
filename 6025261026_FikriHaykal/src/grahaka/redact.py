"""Hide bot tokens before they reach a log line."""

from __future__ import annotations

import logging
import re

_BOT = re.compile(r"bot\d+:[A-Za-z0-9_-]+")
_PATH = re.compile(r"/bot[^/\s]+/")


def redact(text: str, token: str | None = None) -> str:
    if token:
        text = text.replace(token, "<redacted>")
    text = _BOT.sub("bot<redacted>", text)
    text = _PATH.sub("/bot<redacted>/", text)
    return text


class RedactFilter(logging.Filter):
    def __init__(self, token: str | None = None) -> None:
        super().__init__()
        self.token = token

    def filter(self, record: logging.LogRecord) -> bool:
        if isinstance(record.msg, str):
            record.msg = redact(record.msg, self.token)
        if record.args:
            record.args = tuple(
                redact(arg, self.token) if isinstance(arg, str) else arg for arg in record.args
            )
        return True
