"""Gzip TGS bytes and JSON with number literals left intact.

Preferred entrypoint: ``load_tgs`` / ``pack_tgs``.
"""

from __future__ import annotations

import gzip
import io
import json
from typing import Any

from stegiano_core.errors import ValidationError
from stegiano_core.quantize import Num

GZIP_LEVEL = 9


def parse_json(text: str) -> Any:
    """Parse Lottie JSON. Integers and floats stay as :class:`Num`."""
    return json.loads(text, parse_int=Num.parse, parse_float=Num.parse)


def dump_json(node: Any) -> str:
    """Minified JSON. :class:`Num` values are written as bare literals."""
    if isinstance(node, Num):
        return node.literal
    if isinstance(node, dict):
        parts = [f"{json.dumps(key)}:{dump_json(value)}" for key, value in node.items()]
        return "{" + ",".join(parts) + "}"
    if isinstance(node, list):
        return "[" + ",".join(dump_json(value) for value in node) + "]"
    if isinstance(node, bool):
        return "true" if node else "false"
    if node is None:
        return "null"
    if isinstance(node, str):
        return json.dumps(node, ensure_ascii=False)
    raise TypeError(f"Tidak bisa menulis tipe {type(node).__name__}")


def gunzip_tgs(data: bytes) -> bytes:
    try:
        return gzip.decompress(data)
    except gzip.BadGzipFile as exc:
        raise ValidationError("File bukan gzip .tgs yang valid") from exc


def gzip_bytes(data: bytes, level: int = GZIP_LEVEL) -> bytes:
    """Deterministic gzip: mtime 0 and a fixed compression level."""
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0, compresslevel=level) as handle:
        handle.write(data)
    return buffer.getvalue()


def load_tgs(data: bytes) -> tuple[Any, str]:
    """Return ``(document, json_text)``."""
    raw = gunzip_tgs(data)
    try:
        text = raw.decode("utf-8")
        return parse_json(text), text
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValidationError("JSON Lottie di dalam .tgs tidak valid") from exc


def pack_tgs(document: Any, level: int = GZIP_LEVEL) -> tuple[bytes, str]:
    """Return ``(tgs_bytes, json_text)``."""
    text = dump_json(document)
    return gzip_bytes(text.encode("utf-8"), level), text


def load_json_text(text: str) -> Any:
    try:
        return parse_json(text)
    except json.JSONDecodeError as exc:
        raise ValidationError("JSON Lottie tidak valid") from exc
