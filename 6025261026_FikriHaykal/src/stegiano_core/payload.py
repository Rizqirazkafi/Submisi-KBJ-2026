"""128-bit Stegiano header, CRC, and optional AES-GCM.

Preferred entrypoint: ``build_header`` / ``parse_header``. Layout matches
diagram 7: magic ``SG``, then version, method, flags, T, precision, lengths, CRC.
"""

from __future__ import annotations

import hashlib
import hmac
import os
import struct
import zlib
from dataclasses import dataclass

from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from argon2.low_level import Type, hash_secret_raw

from stegiano_core.errors import CryptoError

MAGIC = 0x5347
VERSION = 1
HEADER_BITS = 128
# Smallest prefix that holds 128 expandable header slots wins. 160 is enough
# for a quiet cover. 360 covers a Telegram sticker whose early transforms move.
HEADER_REGIONS = (160, 360)
HEADER_T = 1

METHOD_PEE = 0
METHOD_DE = 1
METHOD_HS = 2
METHOD_NAMES = {METHOD_PEE: "pee", METHOD_DE: "de", METHOD_HS: "hs"}
METHOD_IDS = {name: ident for ident, name in METHOD_NAMES.items()}

FLAG_ENCRYPTED = 0b0000_0001
FLAG_PERMUTED = 0b0000_0010
FLAG_COMPRESSED = 0b0000_0100


@dataclass(frozen=True)
class Header:
    method: int
    flags: int
    threshold: int
    precision: int
    message_length: int
    aux_length: int
    crc32: int

    @property
    def encrypted(self) -> bool:
        return bool(self.flags & FLAG_ENCRYPTED)

    @property
    def permuted(self) -> bool:
        return bool(self.flags & FLAG_PERMUTED)

    @property
    def compressed(self) -> bool:
        return bool(self.flags & FLAG_COMPRESSED)

    @property
    def method_name(self) -> str:
        return METHOD_NAMES.get(self.method, str(self.method))


def _pack(parts: list[tuple[int, int]]) -> bytes:
    # Values are concatenated MSB-first into exactly 128 bits.
    acc = 0
    width = 0
    for value, bits in parts:
        acc = (acc << bits) | (value & ((1 << bits) - 1))
        width += bits
    if width != HEADER_BITS:
        raise ValueError(f"Header {width} bit, harus {HEADER_BITS}")
    return acc.to_bytes(HEADER_BITS // 8, "big")


def build_header(header: Header) -> bytes:
    return _pack(
        [
            (MAGIC, 16),
            (VERSION, 4),
            (header.method, 4),
            (header.flags, 8),
            (header.threshold, 8),
            (header.precision, 8),
            (header.message_length, 24),
            (header.aux_length, 24),
            (header.crc32 & 0xFFFFFFFF, 32),
        ]
    )


def parse_header(raw: bytes) -> Header | None:
    """Return None when the magic is not ``SG`` (ordinary sticker)."""
    if len(raw) < 16:
        return None
    acc = int.from_bytes(raw[:16], "big")
    cursor = 128

    def take(bits: int) -> int:
        nonlocal cursor
        cursor -= bits
        return (acc >> cursor) & ((1 << bits) - 1)

    magic = take(16)
    if magic != MAGIC:
        return None
    version = take(4)
    if version != VERSION:
        return None
    return Header(
        method=take(4),
        flags=take(8),
        threshold=take(8),
        precision=take(8),
        message_length=take(24),
        aux_length=take(24),
        crc32=take(32),
    )


def crc32(data: bytes) -> int:
    return zlib.crc32(data) & 0xFFFFFFFF


def pack_location_map(flags: list[int]) -> bytes:
    # No overflow means an empty map, so AUX can be zero bytes.
    if not flags or not any(flags):
        return b""
    raw = bytearray()
    acc = 0
    count = 0
    for flag in flags:
        acc = (acc << 1) | (1 if flag else 0)
        count += 1
        if count == 8:
            raw.append(acc)
            acc = 0
            count = 0
    if count:
        raw.append(acc << (8 - count))
    return zlib.compress(bytes(raw), 9)


def unpack_location_map(blob: bytes, count: int) -> list[int]:
    if count == 0 or not blob:
        return [0] * count
    raw = zlib.decompress(blob)
    flags: list[int] = []
    for byte in raw:
        for shift in range(7, -1, -1):
            if len(flags) == count:
                return flags
            flags.append((byte >> shift) & 1)
    if len(flags) < count:
        flags.extend([0] * (count - len(flags)))
    return flags


def permutation_key(secret: str) -> bytes:
    return hmac.new(b"stegiano-perm", secret.encode("utf-8"), hashlib.sha256).digest()


def permute(items: list, secret: str) -> list:
    """Fisher–Yates driven by HMAC-SHA256. Same secret, same order."""
    ordered = list(items)
    # The swap index is mixed into the HMAC, so the shuffle does not depend on item values.
    key = permutation_key(secret)
    for index in range(len(ordered) - 1, 0, -1):
        digest = hmac.new(key, index.to_bytes(4, "big"), hashlib.sha256).digest()
        swap = int.from_bytes(digest[:8], "big") % (index + 1)
        ordered[index], ordered[swap] = ordered[swap], ordered[index]
    return ordered


def derive_aes_key(password: str, salt: bytes) -> bytes:
    return hash_secret_raw(
        password.encode("utf-8"),
        salt,
        time_cost=2,
        memory_cost=65536,
        parallelism=1,
        hash_len=32,
        type=Type.ID,
    )


def encrypt_message(password: str, plaintext: bytes) -> tuple[bytes, bytes, bytes, bytes]:
    """Return ``(salt, nonce, ciphertext, tag)``."""
    salt = os.urandom(16)
    nonce = os.urandom(12)
    token = AESGCM(derive_aes_key(password, salt)).encrypt(nonce, plaintext, None)
    return salt, nonce, token[:-16], token[-16:]


def decrypt_message(password: str, salt: bytes, nonce: bytes, ciphertext: bytes, tag: bytes) -> bytes:
    try:
        return AESGCM(derive_aes_key(password, salt)).decrypt(nonce, ciphertext + tag, None)
    except Exception as exc:
        raise CryptoError("Password salah atau tag AEAD tidak cocok") from exc


def bytes_to_bits(data: bytes) -> list[int]:
    bits: list[int] = []
    for byte in data:
        for shift in range(7, -1, -1):
            bits.append((byte >> shift) & 1)
    return bits


def bits_to_bytes(bits: list[int]) -> bytes:
    if len(bits) % 8:
        raise ValueError("Panjang bit bukan kelipatan 8")
    raw = bytearray()
    for offset in range(0, len(bits), 8):
        acc = 0
        for bit in bits[offset : offset + 8]:
            acc = (acc << 1) | bit
        raw.append(acc)
    return bytes(raw)


def pack_hs_aux(peak: int, zero: int, location_map: bytes) -> bytes:
    return struct.pack(">hh", peak, zero) + location_map


def unpack_hs_aux(blob: bytes) -> tuple[int, int, bytes]:
    if len(blob) < 4:
        raise CryptoError("Auxiliary HS terpotong")
    peak, zero = struct.unpack(">hh", blob[:4])
    return peak, zero, blob[4:]
