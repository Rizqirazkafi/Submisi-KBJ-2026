"""The only module that calls ``stegiano_core.engine``.

HTTP routes and the webhook handler both go through ``perform_extract``.
The polling bot is a separate process and POSTs to ``/api/v1/extract``.
"""

from __future__ import annotations

import hashlib
import logging
import time

from stegiano_core import layout
from stegiano_core.engine import ExtractResult, extract
from stegiano_core.errors import StegianoError

log = logging.getLogger(__name__)


def perform_extract(
    data: bytes,
    password: str | None = None,
    restore: bool = False,
    metadata_only: bool = False,
    save: bool = False,
    name: str | None = None,
) -> dict:
    started = time.perf_counter()
    # Saving keeps the restored cover too, so it needs the restore pass even when the reply does not.
    result: ExtractResult = extract(data, password=password, restore=restore or save)
    elapsed_ms = (time.perf_counter() - started) * 1000
    if save and result.found:
        _save(name, data, result.restored_tgs)
    message = None if result.message is None else result.message.decode("utf-8", errors="replace")
    if metadata_only:
        # /info still checks CRC and method, but the plaintext stays off the reply.
        message = None
    payload = {
        "found": result.found,
        "message": message,
        "method": result.method,
        "T": result.threshold,
        "bits": result.bits,
        # Hashes are of the uploaded bytes, not of the restored cover.
        "sha256": hashlib.sha256(data).hexdigest(),
        "md5": hashlib.md5(data).hexdigest(),
        "crc_ok": result.crc_ok,
        "elapsed_ms": round(elapsed_ms, 3),
        "error": result.error,
        "restore_b64": _b64(result.restored_tgs) if restore else None,
    }
    log.info(
        "extract sha256=%s found=%s method=%s error=%s elapsed_ms=%s",
        payload["sha256"],
        payload["found"],
        payload["method"],
        payload["error"],
        payload["elapsed_ms"],
    )
    return payload


def _save(name: str | None, stego: bytes, restored: bytes | None) -> None:
    # An ordinary sticker never gets here. A stego that could not be restored keeps only stego/.
    try:
        base = layout.base_name(name or "")
    except StegianoError:
        # No usable Telegram name: the content hash still gives one stable file per sticker.
        base = hashlib.sha256(stego).hexdigest()[:12]
    layout.output(base, layout.STEGO, source=layout.BOT).write_bytes(stego)
    if restored is not None:
        layout.output(base, layout.RESTORED, source=layout.BOT).write_bytes(restored)


def _b64(data: bytes | None) -> str | None:
    if data is None:
        return None
    import base64

    return base64.b64encode(data).decode("ascii")
