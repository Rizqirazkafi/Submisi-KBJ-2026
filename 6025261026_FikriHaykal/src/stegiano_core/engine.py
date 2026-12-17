"""Embed and extract a Stegiano payload.

Preferred entrypoint: ``embed`` / ``extract``. Header slots use a public
threshold and anchor prediction. Body slots use the method named in the header.
The receiver recomputes the same structural slot list from the stego file.
"""

from __future__ import annotations

import copy
import zlib
from dataclasses import dataclass, field
from typing import Any

from stegiano_core import de_baseline, hs_baseline, pee
from stegiano_core.errors import CapacityError, CryptoError, NotStegoError, ValidationError
from stegiano_core.limits import MAX_BYTES, validate_document
from stegiano_core.lottie_model import Scan, Slot, scan_document, sync_end_values, write_back
from stegiano_core.payload import (
    FLAG_COMPRESSED,
    FLAG_ENCRYPTED,
    FLAG_PERMUTED,
    HEADER_REGIONS,
    HEADER_T,
    METHOD_DE,
    METHOD_HS,
    METHOD_IDS,
    METHOD_NAMES,
    METHOD_PEE,
    Header,
    bits_to_bytes,
    build_header,
    bytes_to_bits,
    crc32,
    decrypt_message,
    encrypt_message,
    pack_hs_aux,
    pack_location_map,
    parse_header,
    permute,
    unpack_hs_aux,
    unpack_location_map,
)
from stegiano_core.tgs_io import dump_json, load_tgs, pack_tgs

_HINT_CAPACITY = "Perpendek pesan, turunkan T, atau pilih cover dengan lebih banyak keyframe."
# Distortion-only embed variants; see ``embed``.
ABLATIONS = (None, "no_padding", "header_only", "header_aux")


@dataclass
class EmbedResult:
    tgs: bytes
    json_text: str
    method: str
    threshold: int
    bits: int
    slots: int
    header_slots: int
    data_slots: int
    transform_slots: int
    path_slots: int
    capacity_bits: int


@dataclass
class ExtractResult:
    found: bool
    message: bytes | None = None
    method: str | None = None
    threshold: int | None = None
    bits: int = 0
    crc_ok: bool = False
    error: str | None = None
    restored_tgs: bytes | None = None
    restored_json: str | None = None
    precision: int | None = None


@dataclass
class CapacityReport:
    slots: int
    header_expandable: int
    data_slots: int
    capacity_bits: int
    transform_slots: int
    path_slots: int
    header_ok: bool
    note: str = ""


@dataclass
class _Regions:
    scan: Scan
    header: list[Slot]
    rest: list[Slot]


def _split(scan: Scan, header_len: int) -> _Regions:
    # Slots before the cut are the public header. Everything after them is body.
    cut = min(header_len, len(scan.slots))
    return _Regions(scan, scan.slots[:cut], scan.slots[cut:])


def _choose_header(slots: list[Slot]) -> tuple[int | None, int]:
    """Smallest ladder window with 128 expandable slots, else ``(None, largest count)``."""
    best = 0
    seen = -1
    for size in HEADER_REGIONS:
        window = slots[:size]
        if len(window) == seen:
            continue
        seen = len(window)
        count = _header_expandable(window)
        best = count
        if count >= 128:
            return len(window), count
    return None, best


def _blocked(slots: list[Slot]) -> dict[int, set[int]]:
    """Series object id -> frame indices that body prediction must skip."""
    blocked: dict[int, set[int]] = {}
    for slot in slots:
        blocked.setdefault(id(slot.series), set()).add(slot.frame_index)
    return blocked


def _refresh(slot: Slot) -> None:
    slot.series.values[slot.frame_index] = slot.series.nums[slot.frame_index].to_int()


def _apply_precision(slots: list[Slot], precision: int) -> None:
    # Caller passes body slots only. The header stays on the file's original scale.
    if precision <= 0:
        return
    for slot in slots:
        slot.series.nums[slot.frame_index].force_digits(precision)
        _refresh(slot)


def _snapshot(scan: Scan) -> dict[int, list[int]]:
    return {id(series): series.values[:] for series in scan.series}


def _restore(scan: Scan, saved: dict[int, list[int]]) -> None:
    for series in scan.series:
        series.values[:] = saved[id(series)]


def _header_expandable(slots: list[Slot]) -> int:
    # Dry run: count slots that can expand, then put every sample back.
    count = 0
    saved = [(slot, slot.series.values[slot.frame_index]) for slot in slots]
    try:
        for slot in slots:
            values = slot.series.values[:]
            stored, overflow = pee.anchor_embed(values, slot.frame_index, 0, HEADER_T, slot.series.bounds)
            if stored and not overflow:
                count += 1
    finally:
        for slot, value in saved:
            slot.series.values[slot.frame_index] = value
    return count


def _embed_header(slots: list[Slot], raw: bytes) -> None:
    # Public threshold and anchor prediction, so extract can read the method
    # before it chooses a body decoder. Only expandable slots consume a bit.
    bits = bytes_to_bits(raw)
    if len(bits) != 128:
        raise CapacityError("Header internal bukan 128 bit")
    cursor = 0
    expandable = 0
    for slot in slots:
        stored, overflow = pee.anchor_embed(
            slot.series.values,
            slot.frame_index,
            bits[cursor] if cursor < len(bits) else 0,
            HEADER_T,
            slot.series.bounds,
        )
        if overflow:
            raise CapacityError("Slot header overflow", _HINT_CAPACITY)
        if stored:
            expandable += 1
            cursor += 1
    if expandable < 128:
        raise CapacityError(
            f"Header butuh 128 slot yang bisa diekspansi pada T={HEADER_T}, ketemu {expandable}",
            _HINT_CAPACITY,
        )


def _extract_header(slots: list[Slot]) -> bytes | None:
    """Inverse every header slot. Only the first 128 stored bits are the header."""
    bits: list[int] = []
    for slot in slots:
        bit = pee.anchor_extract(slot.series.values, slot.frame_index, HEADER_T)
        if bit is not None:
            bits.append(bit)
    if len(bits) < 128:
        return None
    return bits_to_bytes(bits[:128])


def _embed_carriers(slots: list[Slot], raw: bytes) -> None:
    # AUX uses the slots just after the header, with the same public anchor codec.
    bits = bytes_to_bits(raw)
    if len(slots) != len(bits):
        raise CapacityError("Jumlah slot auxiliary tidak sama dengan panjang AUX")
    for slot, bit in zip(slots, bits):
        stored, overflow = pee.anchor_embed(
            slot.series.values, slot.frame_index, bit, HEADER_T, slot.series.bounds
        )
        if overflow or not stored:
            raise CapacityError("Slot auxiliary tidak bisa menyimpan bit", _HINT_CAPACITY)


def _extract_carriers(slots: list[Slot]) -> bytes:
    bits: list[int] = []
    for slot in slots:
        bit = pee.anchor_extract(slot.series.values, slot.frame_index, HEADER_T)
        if bit is None:
            raise NotStegoError("Auxiliary rusak")
        bits.append(bit)
    return bits_to_bytes(bits)


class _Bits:
    def __init__(self, bits: list[int]) -> None:
        self.bits = bits
        self.index = 0

    def pull(self) -> tuple[int, bool]:
        # Past the payload, later visits still run so the location map stays aligned.
        # Those visits must not rewind: pull did not consume a payload bit.
        if self.index >= len(self.bits):
            return 0, False
        bit = self.bits[self.index]
        self.index += 1
        return bit, True

    def unpull(self, took: bool) -> None:
        if took:
            self.index -= 1

    @property
    def remaining(self) -> int:
        return max(0, len(self.bits) - self.index)


def _slot_key(slot: Slot) -> tuple[str, int]:
    return (slot.series.id, slot.frame_index)


def _pee_order(slots: list[Slot], extract: bool) -> list[Slot]:
    # Embed odd frames first so even neighbors are still original. Extract walks evens first.
    odds = [slot for slot in slots if slot.frame_index % 2 == 1]
    evens = [slot for slot in slots if slot.frame_index % 2 == 0]
    if extract:
        return evens + odds
    return odds + evens


def _de_pairs(slots: list[Slot], secret: str | None = None) -> list[tuple[Slot, Slot]]:
    # Consecutive slots of one series. A leftover slot is unused.
    # A secret permutes pair order, not the two samples inside a pair.
    grouped: dict[str, list[Slot]] = {}
    for slot in slots:
        grouped.setdefault(slot.series.id, []).append(slot)
    pairs: list[tuple[Slot, Slot]] = []
    for group in grouped.values():
        group.sort(key=lambda slot: slot.frame_index)
        for index in range(0, len(group) - 1, 2):
            pairs.append((group[index], group[index + 1]))
    if secret:
        return permute(pairs, secret)
    return pairs


def _run_pee(
    slots: list[Slot],
    blocked: dict[int, set[int]],
    bits: _Bits | None,
    threshold: int,
    skips: list[int] | None,
    extract: bool,
    stop_when_done: bool = False,
) -> list[int]:
    """Embed or extract. ``skips`` is overflow flags aligned with visit order.

    ``stop_when_done`` (embed only, distortion ablation) leaves every slot after the last payload bit untouched.
    """
    embed_order = _pee_order(slots, extract=False)
    extract_even = [slot for slot in slots if slot.frame_index % 2 == 0]
    extract_odd = [slot for slot in slots if slot.frame_index % 2 == 1]
    order = embed_order if not extract else extract_even + extract_odd
    skip_by_pos = {}
    if skips is not None and not extract:
        skip_by_pos = {index: flag for index, flag in enumerate(skips)}
    skip_keys: set[tuple[str, int]] = set()
    if skips is not None and extract:
        for slot, flag in zip(embed_order, skips):
            if flag:
                skip_keys.add(_slot_key(slot))
    collected_even: list[int] = []
    collected_odd: list[int] = []
    produced_skips: list[int] = []
    for position, slot in enumerate(order):
        if stop_when_done and not extract and bits is not None and bits.remaining == 0:
            break
        if not extract and skip_by_pos.get(position):
            produced_skips.append(1)
            continue
        if extract and _slot_key(slot) in skip_keys:
            continue
        block = blocked.get(id(slot.series), set())
        if extract:
            bit = pee.extract_slot(slot.series.values, slot.frame_index, block, threshold)
            if bit is not None:
                bucket = collected_even if slot.frame_index % 2 == 0 else collected_odd
                bucket.append(bit)
        else:
            assert bits is not None
            # Overflow or a non-expandable error leaves the sample and does not consume the bit.
            bit, took = bits.pull()
            stored, overflow = pee.embed_slot(
                slot.series.values,
                slot.frame_index,
                block,
                bit,
                threshold,
                slot.series.bounds,
            )
            if overflow:
                produced_skips.append(1)
                bits.unpull(took)
            else:
                produced_skips.append(0)
                if not stored:
                    bits.unpull(took)
    if extract:
        return collected_odd + collected_even
    return produced_skips


def _run_de(
    slots: list[Slot],
    bits: _Bits | None,
    threshold: int,
    skips: list[int] | None,
    extract: bool,
    secret: str | None = None,
    stop_when_done: bool = False,
) -> list[int]:
    pairs = _de_pairs(slots, secret)
    collected: list[int] = []
    produced: list[int] = []
    for position, (left, right) in enumerate(pairs):
        # Embed only, distortion ablation: pairs after the last payload bit stay untouched.
        if stop_when_done and not extract and bits is not None and bits.remaining == 0:
            break
        if skips is not None and position < len(skips) and skips[position]:
            # A flagged pair was left untouched on embed, so it is not a payload bit.
            produced.append(1)
            continue
        if extract:
            bit = de_baseline.extract_pair(
                left.series.values, left.frame_index, right.frame_index, threshold
            )
            if bit is not None:
                collected.append(bit)
        else:
            assert bits is not None
            bit, took = bits.pull()
            stored, overflow = de_baseline.embed_pair(
                left.series.values,
                left.frame_index,
                right.frame_index,
                bit,
                threshold,
                left.series.bounds,
            )
            if overflow:
                produced.append(1)
                bits.unpull(took)
            else:
                produced.append(0)
                if not stored:
                    bits.unpull(took)
    return collected if extract else produced


def _run_hs(
    slots: list[Slot],
    bits: _Bits | None,
    peak: int,
    zero: int,
    skips: list[int] | None,
    extract: bool,
) -> list[int]:
    collected: list[int] = []
    produced: list[int] = []
    for position, slot in enumerate(slots):
        if skips is not None and position < len(skips) and skips[position]:
            produced.append(1)
            continue
        if extract:
            bit = hs_baseline.apply_extract(slot.series.values, slot.frame_index, peak, zero)
            if bit is not None:
                collected.append(bit)
        else:
            assert bits is not None
            bit, took = bits.pull()
            stored, overflow = hs_baseline.apply_embed(
                slot.series.values,
                slot.frame_index,
                bit,
                peak,
                zero,
                slot.series.bounds,
            )
            if overflow:
                produced.append(1)
                bits.unpull(took)
            else:
                produced.append(0)
                if not stored:
                    bits.unpull(took)
    return collected if extract else produced


def _hs_bins(slots: list[Slot]) -> tuple[int, int]:
    # Peak and zero come from the cover, before any shift, so the aux block matches embed.
    errors: list[int] = []
    for slot in slots:
        errors.extend(hs_baseline.errors_from_anchors(slot.series.values, [slot.frame_index]))
    return hs_baseline.choose_bins(errors)


def _visit_count(method: int, slots: list[Slot]) -> int:
    if method == METHOD_DE:
        return len(_de_pairs(slots))
    return len(slots)


def _order_slots(slots: list[Slot], secret: str | None) -> list[Slot]:
    if not secret:
        return list(slots)
    return permute(list(slots), secret)


def capacity(
    document: Any, method: str = "pee", threshold: int = 1, profile: str = "safe", precision: int = 0
) -> CapacityReport:
    """How many payload bits fit, ignoring encryption overhead.

    ``precision`` counts on body slots with forced digits, as embed would. The caller's
    document is left untouched, because forcing digits rewrites its numbers.
    """
    if precision > 0:
        document = copy.deepcopy(document)
    scan = scan_document(document, profile=profile)
    header_len, header_ok_count = _choose_header(scan.slots)
    regions = _split(scan, header_len if header_len is not None else HEADER_REGIONS[-1])
    if header_len is not None:
        _apply_precision(regions.rest, precision)
    method_id = METHOD_IDS[method]
    data = regions.rest
    transform = sum(1 for slot in regions.scan.slots if slot.kind == "transform")
    path = sum(1 for slot in regions.scan.slots if slot.kind == "path")
    bits = _count_expandable(method_id, data, threshold, _blocked(regions.header))
    note = ""
    if header_len is None:
        bits = 0
        note = f"Header hanya {header_ok_count}/128 slot ekspansi pada T={HEADER_T}"
    return CapacityReport(
        slots=len(regions.scan.slots),
        header_expandable=header_ok_count,
        data_slots=len(data),
        capacity_bits=bits,
        transform_slots=transform,
        path_slots=path,
        header_ok=header_ok_count >= 128,
        note=note,
    )


def _count_expandable(method: int, slots: list[Slot], threshold: int, blocked: dict[int, set[int]]) -> int:
    # Trial-embed a zero bit, then restore. The count is visits that would store a bit.
    saved = _snapshot_slots(slots)
    try:
        if method == METHOD_HS:
            if not slots:
                return 0
            peak, zero = _hs_bins(slots)
            count = 0
            for slot in slots:
                stored, overflow = hs_baseline.apply_embed(
                    slot.series.values, slot.frame_index, 0, peak, zero, slot.series.bounds
                )
                if stored and not overflow:
                    count += 1
            return count
        if method == METHOD_DE:
            count = 0
            for left, right in _de_pairs(slots):
                before = left.series.values[left.frame_index]
                stored, overflow = de_baseline.embed_pair(
                    left.series.values, left.frame_index, right.frame_index, 0, threshold, left.series.bounds
                )
                if stored and not overflow:
                    count += 1
                else:
                    left.series.values[left.frame_index] = before
            return count
        count = 0
        for slot in _pee_order(slots, extract=False):
            block = blocked.get(id(slot.series), set())
            stored, overflow = pee.embed_slot(
                slot.series.values, slot.frame_index, block, 0, threshold, slot.series.bounds
            )
            if stored and not overflow:
                count += 1
        return count
    finally:
        _restore_slots(saved)


def _snapshot_slots(slots: list[Slot]) -> list[tuple[Slot, int]]:
    return [(slot, slot.series.values[slot.frame_index]) for slot in slots]


def _restore_slots(saved: list[tuple[Slot, int]]) -> None:
    for slot, value in saved:
        slot.series.values[slot.frame_index] = value


def _prepare_message(message: bytes, password: str | None, compress: bool) -> tuple[int, bytes, bytes]:
    """Return ``(flags, message_field, crypto_prefix_and_tag_wrapped_body_without_aux)``."""
    flags = 0
    payload = message
    if compress and payload:
        payload = zlib.compress(payload)
        flags |= FLAG_COMPRESSED
    if password:
        salt, nonce, ciphertext, tag = encrypt_message(password, payload)
        flags |= FLAG_ENCRYPTED
        # The header length is the ciphertext. Salt, nonce, and tag ride in the secret blob.
        return flags, ciphertext, salt + nonce + ciphertext + tag
    return flags, payload, payload


def _body_without_aux(flags: int, message_field: bytes, secret_blob: bytes) -> bytes:
    return secret_blob


def embed(
    tgs: bytes,
    message: bytes,
    method: str = "pee",
    threshold: int = 1,
    precision: int = 0,
    password: str | None = None,
    permute_key: str | None = None,
    profile: str = "safe",
    compress: bool = False,
    gzip_level: int = 9,
    touch_easing: bool = False,
    *,
    ablation: str | None = None,
) -> EmbedResult:
    """Build a stego ``.tgs``. ``touch_easing`` is accepted and ignored in v1.

    ``ablation`` is for distortion measurements only; its stego cannot be extracted.
    ``"no_padding"`` stops right after the last payload bit, ``"header_only"`` embeds only the
    header, ``"header_aux"`` embeds the header and the AUX block. Header, AUX and CRC are computed
    exactly as in the full embed, so they match it bit for bit. Needs ``precision == 0``.
    """
    del touch_easing
    if ablation not in ABLATIONS:
        raise ValidationError(f"Ablasi tidak dikenal: {ablation}")
    if ablation is not None and precision != 0:
        # PREC rewrites body literals even where values stay, so untouched would not mean unchanged.
        raise ValidationError("Ablasi hanya untuk PREC 0")
    if ablation == "no_padding" and method == "hs":
        raise ValidationError("Ablasi no_padding hanya untuk pee dan de")
    if method not in METHOD_IDS:
        raise CapacityError(f"Metode tidak dikenal: {method}")
    if not 0 <= threshold <= 255:
        raise CapacityError("T harus 0..255")
    if not 0 <= precision <= 255:
        raise CapacityError("PREC harus 0..255")
    document, _ = load_tgs(tgs)
    problems = validate_document(document, len(tgs))
    if problems:
        raise ValidationError("; ".join(problems))
    return _embed_at(
        document,
        message,
        METHOD_IDS[method],
        threshold,
        precision,
        password,
        permute_key,
        profile,
        compress,
        gzip_level,
        ablation,
    )


def _embed_at(
    document: Any,
    message: bytes,
    method: int,
    threshold: int,
    precision: int,
    password: str | None,
    permute_key: str | None,
    profile: str,
    compress: bool,
    gzip_level: int,
    ablation: str | None = None,
) -> EmbedResult:
    scan = scan_document(document, profile=profile)
    header_len, expandable = _choose_header(scan.slots)
    if header_len is None:
        raise CapacityError(
            f"Header butuh 128 slot yang bisa diekspansi pada T={HEADER_T}, ketemu {expandable}",
            _HINT_CAPACITY,
        )
    regions = _split(scan, header_len)
    flags, message_field, secret_blob = _prepare_message(message, password, compress)
    secret = None
    if permute_key:
        flags |= FLAG_PERMUTED
        secret = permute_key

    # Precision applies only outside the header, which stays on the original scale.
    _apply_precision(regions.rest, precision)

    aux, skips, data_slots, carrier_slots = _fit_aux(
        regions, method, threshold, secret if flags & FLAG_PERMUTED else None, secret_blob
    )
    body = aux + secret_blob
    header = Header(
        method=method,
        flags=flags,
        threshold=threshold,
        precision=precision,
        message_length=len(message_field),
        aux_length=len(aux),
        crc32=crc32(body),
    )
    _embed_header(regions.header, build_header(header))
    if carrier_slots and ablation != "header_only":
        _embed_carriers(carrier_slots, aux)
    if ablation not in ("header_only", "header_aux"):
        _embed_data(
            data_slots,
            _blocked(regions.header + carrier_slots),
            method,
            threshold,
            secret if flags & FLAG_PERMUTED else None,
            bytes_to_bits(secret_blob),
            skips,
            aux,
            stop_when_done=ablation == "no_padding",
        )
    transform_slots = sum(1 for slot in regions.scan.slots if slot.kind == "transform")
    path_slots = sum(1 for slot in regions.scan.slots if slot.kind == "path")
    write_back(regions.scan)
    sync_end_values(document)
    packed, text = pack_tgs(document, gzip_level)
    if len(packed) > MAX_BYTES:
        raise CapacityError(
            f"Stego {len(packed)} byte melebihi {MAX_BYTES}. Turunkan T atau perpendek pesan.",
            _HINT_CAPACITY,
        )
    return EmbedResult(
        tgs=packed,
        json_text=text,
        method=header.method_name,
        threshold=threshold,
        bits=len(message) * 8,
        slots=len(regions.scan.slots),
        header_slots=len(regions.header),
        data_slots=len(data_slots),
        transform_slots=transform_slots,
        path_slots=path_slots,
        capacity_bits=len(secret_blob) * 8,
    )


def _fit_aux(
    regions: _Regions,
    method: int,
    threshold: int,
    secret: str | None,
    secret_blob: bytes,
) -> tuple[bytes, list[int], list[Slot], list[Slot]]:
    """Choose auxiliary bytes and the overflow map. Values are restored."""
    saved = _snapshot(regions.scan)
    aux = b""
    skips: list[int] = []
    data_slots: list[Slot] = []
    carrier_slots: list[Slot] = []
    for _ in range(4):
        # AUX length decides how many leading body slots are carriers, which changes the overflow map.
        _restore(regions.scan, saved)
        carrier_count = len(aux) * 8
        if carrier_count > len(regions.rest):
            raise CapacityError("AUX tidak muat di slot auxiliary", _HINT_CAPACITY)
        carrier_slots = regions.rest[:carrier_count]
        data_slots = _order_slots(regions.rest[carrier_count:], secret)
        blocked = _blocked(regions.header + carrier_slots)
        bins = _hs_bins(data_slots) if method == METHOD_HS and data_slots else (0, 1)
        skips = _simulate(method, data_slots, blocked, threshold, secret_blob, aux, secret)
        new_aux = _encode_aux(method, data_slots, skips, bins)
        if new_aux == aux:
            _restore(regions.scan, saved)
            return aux, skips, data_slots, carrier_slots
        aux = new_aux
    raise CapacityError("Location map tidak konvergen", _HINT_CAPACITY)


def _encode_aux(method: int, data_slots: list[Slot], skips: list[int], bins: tuple[int, int]) -> bytes:
    location = pack_location_map(skips)
    if method == METHOD_HS:
        return pack_hs_aux(bins[0], bins[1], location)
    return location


def _simulate(
    method: int,
    data_slots: list[Slot],
    blocked: dict[int, set[int]],
    threshold: int,
    secret_blob: bytes,
    aux: bytes,
    secret: str | None,
) -> list[int]:
    """Return overflow flags. Caller restores series values."""
    del aux
    bits = _Bits(bytes_to_bits(secret_blob))
    if method == METHOD_PEE:
        return _run_pee(data_slots, blocked, bits, threshold, None, extract=False)
    if method == METHOD_DE:
        return _run_de(data_slots, bits, threshold, None, extract=False, secret=secret)
    peak, zero = _hs_bins(data_slots) if data_slots else (0, 1)
    return _run_hs(data_slots, bits, peak, zero, None, extract=False)


def _embed_data(
    data_slots: list[Slot],
    blocked: dict[int, set[int]],
    method: int,
    threshold: int,
    secret: str | None,
    payload_bits: list[int],
    skips: list[int],
    aux: bytes,
    stop_when_done: bool = False,
) -> None:
    bits = _Bits(payload_bits)
    if method == METHOD_PEE:
        _run_pee(data_slots, blocked, bits, threshold, skips, extract=False, stop_when_done=stop_when_done)
    elif method == METHOD_DE:
        _run_de(data_slots, bits, threshold, skips, extract=False, secret=secret, stop_when_done=stop_when_done)
    else:
        peak, zero, _map = unpack_hs_aux(aux) if len(aux) >= 4 else (0, 1, b"")
        _run_hs(data_slots, bits, peak, zero, skips, extract=False)
    if bits.remaining:
        raise CapacityError(
            f"Pesan tidak muat: sisa {bits.remaining} bit",
            _HINT_CAPACITY,
        )


def extract(
    tgs: bytes,
    password: str | None = None,
    permute_key: str | None = None,
    profile: str = "safe",
    restore: bool = False,
    gzip_level: int = 9,
) -> ExtractResult:
    """Blind extract. A normal sticker returns ``found=False`` and writes nothing."""
    document, original_json = load_tgs(tgs)
    scan = scan_document(document, profile=profile)
    if len(scan.slots) < 16:
        return ExtractResult(found=False, error="not_stego")
    saved = _snapshot(scan)
    regions: _Regions | None = None
    header: Header | None = None
    seen: set[int] = set()
    for size in HEADER_REGIONS:
        cut = min(size, len(scan.slots))
        if cut in seen:
            continue
        seen.add(cut)
        _restore(scan, saved)
        candidate = _split(scan, size)
        raw_header = _extract_header(candidate.header)
        if raw_header is None:
            continue
        parsed = parse_header(raw_header)
        if parsed is None:
            continue
        # Magic matched. A later CRC failure stays on this rung.
        regions = candidate
        header = parsed
        break
    if regions is None or header is None:
        _restore(scan, saved)
        return ExtractResult(found=False, error="not_stego")
    perm_secret = permute_key if header.permuted else None
    if header.permuted and not permute_key:
        # The header is public. Slot order is not, so the body stays unread without the key.
        return ExtractResult(
            found=True,
            method=header.method_name,
            threshold=header.threshold,
            error="password_required",
            precision=header.precision,
        )
    if header.encrypted and not password:
        return ExtractResult(
            found=True,
            method=header.method_name,
            threshold=header.threshold,
            error="password_required",
            precision=header.precision,
        )
    _apply_precision(regions.rest, header.precision)
    carrier_count = header.aux_length * 8
    if carrier_count > len(regions.rest):
        return ExtractResult(found=True, method=header.method_name, error="crc", crc_ok=False)
    carrier_slots = regions.rest[:carrier_count]
    data_slots = _order_slots(regions.rest[carrier_count:], perm_secret)
    try:
        aux = _extract_carriers(carrier_slots) if carrier_slots else b""
    except NotStegoError:
        return ExtractResult(found=False, error="not_stego")
    peak = zero = 0
    location_blob = aux
    if header.method == METHOD_HS:
        try:
            peak, zero, location_blob = unpack_hs_aux(aux)
        except CryptoError:
            return ExtractResult(found=True, method=header.method_name, error="crc", crc_ok=False)
    visit = _visit_count(header.method, data_slots)
    skips = unpack_location_map(location_blob, visit)
    # Skips mark visits embed left untouched. They are not payload bits.
    blocked = _blocked(regions.header + carrier_slots)
    if header.method == METHOD_PEE:
        collected = _run_pee(data_slots, blocked, None, header.threshold, skips, extract=True)
    elif header.method == METHOD_DE:
        collected = _run_de(data_slots, None, header.threshold, skips, extract=True, secret=perm_secret)
    else:
        collected = _run_hs(data_slots, None, peak, zero, skips, extract=True)
    needed_bits = _secret_bit_length(header)
    if len(collected) < needed_bits:
        return ExtractResult(
            found=True,
            method=header.method_name,
            threshold=header.threshold,
            error="crc",
            crc_ok=False,
        )
    secret_blob = bits_to_bytes(collected[:needed_bits])
    body = aux + secret_blob
    crc_ok = crc32(body) == header.crc32
    if not crc_ok:
        return ExtractResult(
            found=True,
            method=header.method_name,
            threshold=header.threshold,
            bits=header.message_length * 8,
            crc_ok=False,
            error="crc",
        )
    try:
        message = _decode_message(header, secret_blob, password)
    except CryptoError:
        return ExtractResult(
            found=True,
            method=header.method_name,
            threshold=header.threshold,
            bits=header.message_length * 8,
            crc_ok=True,
            error="password_wrong",
        )
    restored_tgs = None
    restored_json = None
    if restore:
        write_back(regions.scan)
        sync_end_values(document)
        restored_tgs, restored_json = pack_tgs(document, gzip_level)
    return ExtractResult(
        found=True,
        message=message,
        method=header.method_name,
        threshold=header.threshold,
        bits=len(message) * 8,
        crc_ok=True,
        restored_tgs=restored_tgs,
        restored_json=restored_json or (dump_json(document) if restore else None),
        precision=header.precision,
    )


def _secret_bit_length(header: Header) -> int:
    length = header.message_length
    if header.encrypted:
        length += 16 + 12 + 16  # salt + nonce + tag
    return length * 8


def _decode_message(header: Header, secret_blob: bytes, password: str | None) -> bytes:
    if header.encrypted:
        assert password is not None
        # Same layout as encrypt_message: 16-byte salt, 12-byte nonce, ciphertext, 16-byte tag.
        salt = secret_blob[:16]
        nonce = secret_blob[16:28]
        tag = secret_blob[-16:]
        ciphertext = secret_blob[28:-16]
        if len(ciphertext) != header.message_length:
            raise CryptoError("Panjang ciphertext tidak sesuai header")
        payload = decrypt_message(password, salt, nonce, ciphertext, tag)
    else:
        payload = secret_blob[: header.message_length]
    if header.compressed:
        payload = zlib.decompress(payload)
    return payload


def extract_or_raise(tgs: bytes, **kwargs: Any) -> ExtractResult:
    """CLI wrapper: not-stego and CRC failures become exceptions."""
    result = extract(tgs, **kwargs)
    if not result.found:
        raise NotStegoError()
    if result.error == "password_required":
        raise CryptoError("Pesan terenkripsi. Berikan --password atau /key.")
    if result.error == "password_wrong":
        raise CryptoError("Password salah atau tag AEAD tidak cocok")
    if result.error == "crc" or not result.crc_ok:
        raise NotStegoError("CRC gagal: data rusak atau bukan stiker Stegiano")
    return result


def json_of(tgs: bytes) -> str:
    _document, text = load_tgs(tgs)
    return text
