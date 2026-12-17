"""Simple per-chat rate limit."""

from __future__ import annotations

import time

_hits: dict[int, list[float]] = {}


def allow(chat_id: int, limit: int = 5, window: float = 10.0, now: float | None = None) -> bool:
    current = time.monotonic() if now is None else now
    bucket = [stamp for stamp in _hits.get(chat_id, []) if current - stamp < window]
    if len(bucket) >= limit:
        _hits[chat_id] = bucket
        return False
    bucket.append(current)
    _hits[chat_id] = bucket
    return True
