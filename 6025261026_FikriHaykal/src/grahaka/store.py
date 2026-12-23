"""Per-chat passwords. The secret message itself is not stored."""

from __future__ import annotations

import sqlite3
from pathlib import Path


class KeyStore:
    def __init__(self, path: str) -> None:
        Path(path).parent.mkdir(parents=True, exist_ok=True)
        self._path = path
        with self._connect() as conn:
            conn.execute(
                # One password per chat. A later /key replaces it. The payload is never written here.
                "CREATE TABLE IF NOT EXISTS chat_keys (chat_id INTEGER PRIMARY KEY, password TEXT NOT NULL)"
            )

    def _connect(self) -> sqlite3.Connection:
        return sqlite3.connect(self._path)

    def set_password(self, chat_id: int, password: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "INSERT INTO chat_keys (chat_id, password) VALUES (?, ?) "
                "ON CONFLICT(chat_id) DO UPDATE SET password = excluded.password",
                (chat_id, password),
            )

    def get_password(self, chat_id: int) -> str | None:
        with self._connect() as conn:
            row = conn.execute("SELECT password FROM chat_keys WHERE chat_id = ?", (chat_id,)).fetchone()
        return None if row is None else str(row[0])
