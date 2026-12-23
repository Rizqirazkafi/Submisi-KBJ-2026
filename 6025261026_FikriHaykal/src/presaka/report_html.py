"""Static HTML pages for ``presaka metrics``, written next to the JSON.

One page per stego and one summary per batch. Each page is a single self-contained
file: inline CSS and JS, no network, so it opens offline. Results are grouped by
method, coordinate first and pixel second, each with its own PSNR and SSIM.
"""

from __future__ import annotations

import html
import math
from collections import Counter
from datetime import datetime
from pathlib import Path

TELEGRAM_LIMIT = 64 * 1024

# Common thresholds in data-hiding papers. Shown on the page as the reference, not as a law.
PSNR_GOOD = 40.0
PSNR_OK = 30.0
SSIM_GOOD = 0.98
SSIM_OK = 0.95
METER_TOP_DB = 60.0
SSIM_FLOOR = 0.90

# Embed settings as ``metrics`` stores them, each under ``embed_<key>``, with the label the pages show.
SETTING_KEYS = ("method", "T", "prec", "profile", "key", "message_bytes", "gzip_level", "at")
_SETTING_LABELS = {
    "method": "Metode",
    "T": "Threshold T",
    "prec": "Presisi",
    "profile": "Profil slot",
    "key": "Kunci permutasi",
    "message_bytes": "Panjang pesan",
    "gzip_level": "Level gzip",
}

BANDS = {
    "good": "Baik",
    "ok": "Cukup",
    "bad": "Kurang",
    "unknown": "Tidak ada data",
}


def _num(value: object) -> float | None:
    if value == "inf":
        return math.inf
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return float(value)
    return None


def _fmt(value: float | None, digits: int = 1, unit: str = "") -> str:
    if value is None:
        return "–"
    if math.isinf(value):
        return "∞"
    text = f"{value:,.{digits}f}".replace(",", "_").replace(".", ",").replace("_", ".")
    return f"{text}{unit}"


def _g(value: float | None) -> str:
    """Enough digits to follow a calculation: whole numbers stay short, small ones keep 4 significant digits."""
    if value is None:
        return "–"
    if math.isinf(value):
        return "∞"
    if value == 0:
        return "0"
    size = abs(value)
    if size >= 1000:
        return _int(value) if value == round(value) else _fmt(value, 1)
    if size >= 1:
        return _fmt(value, 3)
    return _fmt(value, 3 - math.floor(math.log10(size)))


def _calc(title: str, rows: list[tuple[str, str]]) -> str:
    """A titled list of steps: what is computed on the left, the expression with numbers on the right."""
    items = "".join(f"<dt>{html.escape(label)}</dt><dd>{html.escape(expr)}</dd>" for label, expr in rows)
    # Closed by default: the cards carry the result, the steps are there for whoever wants to check it.
    return f'<details class="step"><summary>{html.escape(title)}</summary><dl>{items}</dl></details>'


def _calc_box(*steps: str) -> str:
    return f'<div class="calc"><h4>Perhitungan</h4>{"".join(step for step in steps if step)}</div>'


SSIM_FORMULA = "SSIM = ((2·μx·μy + C1)(2·σxy + C2)) / ((μx² + μy² + C1)(σx² + σy² + C2))"


def _psnr_rows(peak: float, sse: float | None, n: float | None, mse: float | None, psnr: float | None) -> list[tuple[str, str]]:
    """The two lines every PSNR shares: MSE from the squared errors, then the log."""
    rows = []
    if sse is not None and n:
        rows.append(("MSE", f"{_g(sse)} / {_int(n)} = {_g(mse)}"))
    if mse:
        ratio = peak**2 / mse
        rows.append(("PSNR", f"10 · log10({_int(peak**2)} / {_g(mse)}) = 10 · log10({_g(ratio)}) = {_fmt(psnr, 2)} dB"))
    else:
        rows.append(("PSNR", "MSE = 0, jadi PSNR = ∞ (identik)"))
    return rows


def _int(value: float | None) -> str:
    return "–" if value is None else f"{int(value):,}".replace(",", ".")


def _kb(value: float | None) -> str:
    return "–" if value is None else _fmt(value / 1024, 1, " KB")


def _has_pixel(payload: dict) -> bool:
    return (_num(payload.get("pixel_frames")) or 0) > 0


def _band_psnr(psnr: float | None) -> str:
    if psnr is None:
        return "unknown"
    return "good" if psnr >= PSNR_GOOD else "ok" if psnr >= PSNR_OK else "bad"


def _band_ssim(ssim: float | None) -> str:
    if ssim is None:
        return "unknown"
    return "good" if ssim >= SSIM_GOOD else "ok" if ssim >= SSIM_OK else "bad"


def _basis(payload: dict) -> tuple[str, float | None, float | None]:
    """Which method the overall rating uses: coordinate, or the pixel minimum when only pixel was measured."""
    # Coordinate needs no renderer, so it is the same number on every machine; pixel is an rlottie proxy.
    if _num(payload.get("coord_psnr")) is not None:
        return "coordinate", _num(payload.get("coord_psnr")), _num(payload.get("coord_ssim_min"))
    if _has_pixel(payload):
        return "pixel", _num(payload.get("pixel_psnr_min")), _num(payload.get("pixel_ssim_min"))
    return "coordinate", None, None


def verdict(payload: dict) -> str:
    """The worse of the PSNR band and the SSIM band."""
    _mode, psnr, ssim = _basis(payload)
    if psnr is None:
        return "unknown"
    order = ["good", "ok", "bad"]
    bands = [_band_psnr(psnr)] + ([_band_ssim(ssim)] if ssim is not None else [])
    return max(bands, key=order.index)


def _meter(value: float | None, low: float, ok_at: float, good_at: float, high: float, marks: tuple[str, str]) -> str:
    if value is None:
        return ""

    def at(point: float) -> float:
        return max(0.0, min(100.0, (point - low) / (high - low) * 100))

    share = 100.0 if math.isinf(value) else at(value)
    return (
        '<div class="meter">'
        f'<div class="zone bad" style="width:{at(ok_at):.1f}%"></div>'
        f'<div class="zone ok" style="width:{at(good_at) - at(ok_at):.1f}%"></div>'
        f'<div class="zone good" style="width:{100 - at(good_at):.1f}%"></div>'
        f'<div class="marker" style="left:{share:.1f}%"></div></div>'
        f'<div class="scale"><span>{marks[0]}</span><span>{marks[1]}</span></div>'
    )


def _psnr_meter(value: float | None) -> str:
    return _meter(value, 0, PSNR_OK, PSNR_GOOD, METER_TOP_DB, (f"{int(PSNR_OK)} dB", f"{int(PSNR_GOOD)} dB"))


def _ssim_meter(value: float | None) -> str:
    return _meter(value, SSIM_FLOOR, SSIM_OK, SSIM_GOOD, 1.0, (_fmt(SSIM_OK, 2), _fmt(SSIM_GOOD, 2)))


def _pill(band: str) -> str:
    return f'<span class="pill {band}">{BANDS[band]}</span>'


def _card(
    label: str, value: str, note: str = "", extra: str = "", band: str | None = None, tone: str = ""
) -> str:
    """``band`` colors the value green, amber, or red; ``tone`` sets that color directly."""
    tone = band or tone
    return (
        f'<div class="card"><h4>{html.escape(label)}</h4>'
        f'<p class="value {tone}">{html.escape(value)}</p>{extra}'
        + (f'<p class="note">{html.escape(note)}</p>' if note else "")
        + "</div>"
    )


def _pixel_calc(payload: dict, per_frame: list[tuple[float, float, float]]) -> str:
    if not per_frame:
        return ""
    n = _num(payload.get("pixel_values_per_frame"))
    worst = min(range(len(per_frame)), key=lambda index: per_frame[index][0])
    psnr_w, _ssim_w, mse_w = per_frame[worst]
    # Squared 8-bit differences sum to a whole number; MSE × N only misses it by float error.
    sse_w = float(round(mse_w * n)) if n else None
    changed = [psnr for psnr, _ssim, _mse in per_frame if not math.isinf(psnr)]
    identical = len(per_frame) - len(changed)
    psnr_rows = [
        ("Rumus", "MSE = Σ(I − K)² / N,  PSNR = 10 · log10(255² / MSE)"),
        ("I, K", "nilai piksel cover dan stego, 0–255 per kanal RGB"),
        ("N", f"jumlah nilai per frame = lebar × tinggi × 3 = {_int(n)}"),
        ("Frame terendah", f"frame {worst + 1}"),
        ("Σ(I − K)²", _g(sse_w)),
        *_psnr_rows(255, sse_w, n, mse_w, psnr_w),
    ]
    if changed:
        psnr_rows.append((
            "Rata-rata",
            f"Σ PSNR / n = {_g(sum(changed))} / {len(changed)} = {_fmt(sum(changed) / len(changed), 2)} dB"
            + (f"  ({identical} frame identik, PSNR ∞, tidak dihitung)" if identical else ""),
        ))
    lowest = min(range(len(per_frame)), key=lambda index: per_frame[index][1])
    ssims = [ssim for _psnr, ssim, _mse in per_frame]
    ssim_rows = [
        ("Rumus", SSIM_FORMULA),
        ("Konstanta", f"C1 = (0,01 · 255)² = {_g((0.01 * 255) ** 2)},  C2 = (0,03 · 255)² = {_g((0.03 * 255) ** 2)}"),
        ("Cara", "μ rata-rata, σ² varians, σxy kovarians, di setiap jendela 7 × 7 per kanal; hasilnya dirata-rata jadi SSIM frame"),
        ("Frame terendah", f"frame {lowest + 1} = {_fmt(per_frame[lowest][1], 4)}"),
        ("Rata-rata", f"Σ SSIM / {len(ssims)} = {_g(sum(ssims))} / {len(ssims)} = {_fmt(sum(ssims) / len(ssims), 4)}"),
    ]
    return _calc_box(_calc("PSNR", psnr_rows), _calc("SSIM", ssim_rows))


def _coordinate_calc(payload: dict) -> str:
    n = _num(payload.get("coord_slots"))
    if not n:
        return ""
    sse = _num(payload.get("coord_sse"))
    mse = _num(payload.get("coord_mse"))
    psnr = _num(payload.get("coord_psnr"))
    psnr_rows = [
        ("Rumus", "MSE = Σ e² / N,  PSNR = 10 · log10(512² / MSE)"),
        ("e", "nilai slot stego − nilai slot cover"),
        ("N", f"jumlah slot = {_int(n)}"),
        ("Σ e²", _g(sse)),
        *_psnr_rows(512, sse, n, mse, psnr),
    ]
    series = _num(payload.get("coord_series"))
    mean = _num(payload.get("coord_ssim_mean"))
    ssim_rows = [
        ("Rumus", SSIM_FORMULA),
        ("Konstanta", f"C1 = (0,01 · 512)² = {_g((0.01 * 512) ** 2)},  C2 = (0,03 · 512)² = {_g((0.03 * 512) ** 2)}"),
        ("Cara", "per series, sepanjang waktu, jendela 7 slot (lebih pendek jika series pendek); series < 3 slot dilewati"),
        ("Series terendah", f"{payload.get('coord_ssim_min_series') or '–'} = {_fmt(_num(payload.get('coord_ssim_min')), 4)}"),
    ]
    if series and mean is not None:
        ssim_rows.append(("Rata-rata", f"Σ SSIM / {_int(series)} = {_g(mean * series)} / {_int(series)} = {_fmt(mean, 4)}"))
    return _calc_box(_calc("PSNR", psnr_rows), _calc("SSIM", ssim_rows))


def _verdict_calc(payload: dict) -> str:
    _mode, psnr, ssim = _basis(payload)
    if psnr is None:
        return ""

    def rule(value: float, good: float, ok: float, unit: str, digits: int) -> str:
        band = "good" if value >= good else "ok" if value >= ok else "bad"
        sign = f"≥ {_fmt(good, digits)}" if band == "good" else f"≥ {_fmt(ok, digits)}" if band == "ok" else f"< {_fmt(ok, digits)}"
        return f"{_fmt(value, digits)}{unit} {sign}{unit} → {BANDS[band]}"

    rows = [("PSNR", rule(psnr, PSNR_GOOD, PSNR_OK, " dB", 1))]
    if ssim is not None:
        rows.append(("SSIM", rule(ssim, SSIM_GOOD, SSIM_OK, "", 3)))
    rows.append(("Hasil", f"yang terburuk → {BANDS[verdict(payload)]}"))
    items = "".join(f"<dt>{html.escape(label)}</dt><dd>{html.escape(expr)}</dd>" for label, expr in rows)
    return f'<dl class="rule">{items}</dl>'


def _frame_chart(per_frame: list[tuple[float, float, float]]) -> str:
    """One bar per frame, height by PSNR, colored by band. Hover shows the numbers."""
    if not per_frame:
        return ""
    width, height, gap = 10, 120, 2
    scale = height / METER_TOP_DB

    def y(db: float) -> float:
        return height - min(db, METER_TOP_DB) * scale

    bars = []
    for index, (psnr, ssim, _mse) in enumerate(per_frame):
        top = y(psnr)
        label = "identik" if math.isinf(psnr) else _fmt(psnr, 1, " dB")
        bars.append(
            f'<rect class="b {_band_psnr(psnr)}" x="{index * width}" y="{top:.1f}" '
            f'width="{width - gap}" height="{height - top:.1f}">'
            f"<title>Frame {index + 1}: PSNR {label}, SSIM {_fmt(ssim, 3)}</title></rect>"
        )
    lines = "".join(
        f'<line x1="0" x2="{len(per_frame) * width}" y1="{y(db):.1f}" y2="{y(db):.1f}" class="guide"/>'
        for db in (PSNR_OK, PSNR_GOOD)
    )
    counts = {band: 0 for band in ("good", "ok", "bad")}
    for psnr, _ssim, _mse in per_frame:
        counts[_band_psnr(psnr)] += 1
    return (
        '<div class="chart"><div class="head"><h4>PSNR per frame</h4>'
        f'<p class="legend"><span class="key good"></span>≥ 40 dB: {counts["good"]} '
        f'<span class="key ok"></span>30–40 dB: {counts["ok"]} '
        f'<span class="key bad"></span>&lt; 30 dB: {counts["bad"]}</p></div>'
        f'<svg viewBox="0 0 {len(per_frame) * width} {height}" preserveAspectRatio="none" role="img" '
        f'aria-label="PSNR per frame">{lines}{"".join(bars)}</svg>'
        f'<p class="note">Frame 1–{len(per_frame)}. Garis putus-putus: 30 dB dan 40 dB. Arahkan kursor ke batang untuk nilainya.</p></div>'
    )


def _pixel_section(payload: dict, per_frame: list[tuple[float, float, float]]) -> str:
    head = '<section class="group"><div class="ghead"><span class="tag">Metode 2</span><h2>Piksel</h2>'
    if not _has_pixel(payload):
        reason = payload.get("pixel_error") or (
            "0 frame dirender. File ini bukan scene Lottie lengkap." if "pixel_frames" in payload
            else "Tidak dijalankan (--mode coordinate)."
        )
        return head + f'<p>{html.escape(str(reason))}</p></div></section>'
    frames = _num(payload.get("pixel_frames"))
    identical = _num(payload.get("pixel_identical_frames")) or 0
    psnr_min = _num(payload.get("pixel_psnr_min"))
    psnr_mean = _num(payload.get("pixel_psnr_mean"))
    ssim_min = _num(payload.get("pixel_ssim_min"))
    ssim_mean = _num(payload.get("pixel_ssim_mean"))
    cards = (
        _card("PSNR · frame terendah", _fmt(psnr_min, 1, " dB"), "", _psnr_meter(psnr_min), _band_psnr(psnr_min))
        + _card("PSNR · rata-rata", _fmt(psnr_mean, 1, " dB"),
                f"Tanpa {_int(identical)} frame identik." if identical else "", _psnr_meter(psnr_mean), _band_psnr(psnr_mean))
        + _card("SSIM · frame terendah", _fmt(ssim_min, 3), "", _ssim_meter(ssim_min), _band_ssim(ssim_min))
        + _card("SSIM · rata-rata", _fmt(ssim_mean, 3), "", _ssim_meter(ssim_mean), _band_ssim(ssim_mean))
    )
    return (
        head + f"<p>Render rlottie, {_int(frames)} frame, dibandingkan per piksel RGB (peak 255).</p></div>"
        f'<div class="grid">{cards}</div>{_frame_chart(per_frame)}{_pixel_calc(payload, per_frame)}</section>'
    )


def _coordinate_section(payload: dict) -> str:
    head = '<section class="group"><div class="ghead"><span class="tag">Metode 1</span><h2>Koordinat</h2>'
    if "coord_slots" not in payload:
        return head + "<p>Tidak dijalankan (--mode pixel).</p></div></section>"
    psnr = _num(payload.get("coord_psnr"))
    ssim_min = _num(payload.get("coord_ssim_min"))
    ssim_mean = _num(payload.get("coord_ssim_mean"))
    slots = _num(payload.get("coord_slots")) or 0
    changed = _num(payload.get("coord_changed")) or 0
    share = changed / slots * 100 if slots else 0
    cards = (
        _card("PSNR", _fmt(psnr, 1, " dB"), "10·log10(512² / MSE)", _psnr_meter(psnr), _band_psnr(psnr))
        + _card("SSIM · series terendah", _fmt(ssim_min, 4),
                f"Rata-rata {_fmt(ssim_mean, 4)} dari {_int(_num(payload.get('coord_series')))} series.",
                _ssim_meter(ssim_min), _band_ssim(ssim_min))
        + _card("MSE", _fmt(_num(payload.get("coord_mse")), 4), "Atas semua slot, termasuk yang tidak berubah.")
        + _card("Pergeseran maksimum", _fmt(_num(payload.get("coord_max_abs_error")), 2, " px"), "Pada kanvas 512 × 512.")
        + _card("Slot berubah", _fmt(share, 1, "%"), f"{_int(changed)} dari {_int(slots)} slot.",
                f'<div class="bar"><div class="fill" style="width:{share:.1f}%"></div></div>')
    )
    return (
        head + "<p>Tanpa render. Nilai slot di JSON dibandingkan langsung, peak 512.</p></div>"
        f'<div class="grid">{cards}</div>{_coordinate_calc(payload)}</section>'
    )


def _message_section(payload: dict) -> str:
    crc = payload.get("crc_ok") is True
    ber = _num(payload.get("ber"))
    before = _num(payload.get("reference_bytes"))
    after = _num(payload.get("stego_bytes"))
    delta = after - before if after is not None and before is not None else None
    over = after is not None and after > TELEGRAM_LIMIT
    cards = (
        _card("CRC pesan", "Lolos" if crc else "Gagal", "Data pesan utuh." if crc else "Data pesan rusak.",
              tone="good" if crc else "bad")
        + _card("BER", _fmt(ber * 100, 1, "%") if ber is not None else "–",
                "Bit pesan yang salah." if ber is not None else "Isi --message untuk menghitung.",
                tone="" if ber is None else ("good" if ber == 0 else "bad"))
        + _card(
            "Ukuran stego", _kb(after),
            f"{'+' if (delta or 0) >= 0 else '−'}{_kb(abs(delta)) if delta is not None else '–'} dari cover ({_kb(before)}). Batas 64 KB.",
            f'<div class="bar"><div class="fill {"bad" if over else "good"}" '
            f'style="width:{min(100.0, (after or 0) / TELEGRAM_LIMIT * 100):.1f}%"></div></div>',
            tone="bad" if over else "",
        )
    )
    return (
        '<section class="group"><div class="ghead"><h2>Pesan dan file</h2></div>'
        f'<div class="grid">{cards}</div></section>'
    )


def _setting_text(key: str, value: object) -> str:
    if value is None:
        return "–"
    if isinstance(value, bool):
        return "Ya" if value else "Tidak"
    if key == "method":
        return str(value).upper()
    if key == "prec" and value == 0:
        return "0 (digit asli)"
    if key == "message_bytes":
        return f"{value} byte"
    return str(value)


def _settings_cards(rows: list[dict]) -> str:
    # One value when every stego shares it, otherwise each value with its count.
    cards = []
    for key, label in _SETTING_LABELS.items():
        counts = Counter(_setting_text(key, row.get(f"embed_{key}")) for row in rows)
        if len(counts) == 1:
            value, note = next(iter(counts)), ""
        else:
            value = "Campuran"
            note = " · ".join(f"{text} ×{count}" for text, count in counts.most_common())
        cards.append(_card(label, value, note))
    return "".join(cards)


def _settings_section(rows: list[dict], note: str) -> str:
    return (
        '<section class="group"><div class="ghead"><h2>Pengaturan embed</h2>'
        f'<p>{html.escape(note)}</p></div><div class="grid">{_settings_cards(rows)}</div></section>'
    )


def _settings_note(rows: list[dict]) -> str:
    stamps = sorted(str(row["embed_at"]) for row in rows if row.get("embed_at"))
    if not stamps:
        return "Dari header stego. Profil dan gzip tercatat mulai embed berikutnya."
    when = stamps[0] if stamps[0] == stamps[-1] else f"{stamps[0]} s.d. {stamps[-1]}"
    missing = len(rows) - len(stamps)
    return f"Dari stego/embed-settings.json, embed {when}." + (f" {missing} file tanpa catatan." if missing else "")


_NOTES = """
<details><summary>PSNR</summary>
<p>Peak signal-to-noise ratio, dalam dB. Makin tinggi makin mirip dengan cover. ∞ berarti identik.
Patokan: Baik ≥ 40 dB, Cukup 30–40 dB, Kurang &lt; 30 dB.</p></details>
<details><summary>SSIM</summary>
<p>Structural similarity, 0 sampai 1. 1 berarti identik.
Patokan: Baik ≥ 0,98, Cukup 0,95–0,98, Kurang &lt; 0,95.</p></details>
<details><summary>Koordinat</summary>
<p>Tanpa render. Setiap slot (angka keyframe yang bisa disisipi) di cover dan stego dibandingkan langsung.
MSE dihitung atas semua slot. PSNR = 10·log10(512² / MSE). SSIM dihitung 1D sepanjang waktu per series, window maksimal 7.</p></details>
<details><summary>Piksel</summary>
<p>Cover dan stego dirender dengan rlottie, lalu setiap frame dibandingkan per piksel RGB.
Hasil rlottie bisa sedikit berbeda dari klien Telegram.</p></details>
<details><summary>Penilaian</summary>
<p>Memakai PSNR dan SSIM min koordinat. Piksel frame terendah dipakai hanya jika koordinat tidak dihitung (--mode pixel).
Penilaian akhir adalah yang terburuk dari keduanya.</p></details>
"""

_CSS = """
:root{--bg:#f6f6f4;--panel:#fff;--ink:#1b1b19;--muted:#6a6a65;--line:#e4e3de;--accent:#3b5bdb;
--good:#2f8f5b;--good-bg:#e6f3eb;--ok:#a8701a;--ok-bg:#faefd9;--bad:#c2410c;--bad-bg:#fce7dc}
@media (prefers-color-scheme:dark){:root{--bg:#131312;--panel:#1c1c1a;--ink:#ecebe6;--muted:#9a9993;--line:#2d2d2a;
--accent:#8ea2ff;--good:#5cc28a;--good-bg:#163222;--ok:#e0a94a;--ok-bg:#372a12;--bad:#f0855a;--bad-bg:#3a1c11}}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 system-ui,-apple-system,"Segoe UI",Roboto,sans-serif}
main{max-width:1000px;margin:0 auto;padding:36px 16px 56px}
.eyebrow{color:var(--muted);font-size:12px;letter-spacing:.08em;text-transform:uppercase;margin:0}
h1{font-size:clamp(22px,4vw,30px);margin:4px 0 2px;word-break:break-all}
.sub{color:var(--muted);margin:0 0 24px;font-size:14px;word-break:break-all}
.summary{display:flex;flex-wrap:wrap;gap:12px 24px;align-items:center;background:var(--panel);border:1px solid var(--line);
border-radius:14px;padding:16px 20px;margin-bottom:28px}
.summary .big{font-size:20px;font-weight:650;display:flex;align-items:center;gap:10px}
.summary p{margin:0;color:var(--muted)}
.group{margin-bottom:20px;border:1px solid var(--line);border-radius:16px;padding:16px;
background:color-mix(in srgb,var(--panel) 45%,transparent)}
.ghead{display:flex;flex-wrap:wrap;align-items:baseline;gap:4px 12px;margin-bottom:12px;padding-bottom:10px;
border-bottom:1px solid var(--line)}
.ghead h2{margin:0;font-size:18px}.ghead p{margin:0;color:var(--muted);font-size:14px}
.ghead .tag{font-size:11px;font-weight:700;letter-spacing:.06em;text-transform:uppercase;color:var(--accent)}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:12px}
.card,.chart{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.head{display:flex;justify-content:space-between;align-items:center;gap:8px;flex-wrap:wrap}
h4{margin:0;font-size:13px;font-weight:600;color:var(--muted)}
.value{margin:4px 0 8px;font-size:26px;font-weight:650;font-variant-numeric:tabular-nums;white-space:nowrap}
.value.good{color:var(--good)}.value.ok{color:var(--ok)}.value.bad{color:var(--bad)}
.summary .legend{margin-left:auto}
.rule{flex-basis:100%;display:grid;grid-template-columns:max-content 1fr;gap:4px 14px;margin:4px 0 0;
padding-top:10px;border-top:1px solid var(--line);font-size:13px}
.rule dt,.step dt{color:var(--muted)}.rule dd,.step dd{margin:0;font-family:ui-monospace,SFMono-Regular,Menlo,monospace;
overflow-wrap:anywhere}
.calc{margin-top:12px;background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
details.step{background:none;border:0;border-radius:0;padding:10px 0 0;margin:10px 0 0}
details.step+details.step{border-top:1px dashed var(--line)}
details.step summary{font-size:14px}
.step dl{display:grid;grid-template-columns:8.5em 1fr;gap:6px 16px;margin:10px 0 2px;font-size:13px}
@media (max-width:560px){.step dl,.rule{grid-template-columns:1fr;gap:2px}.step dd,.rule dd{margin-bottom:6px}}
.note{margin:8px 0 0;font-size:13px;color:var(--muted)}
.meter{position:relative;display:flex;height:6px;border-radius:99px}
.zone:first-child{border-radius:99px 0 0 99px}.zone:nth-child(3){border-radius:0 99px 99px 0}
.zone.bad{background:var(--bad-bg)}.zone.ok{background:var(--ok-bg)}.zone.good{background:var(--good-bg)}
.marker{position:absolute;top:-4px;width:3px;height:14px;margin-left:-1.5px;border-radius:2px;background:var(--ink)}
.scale{display:flex;justify-content:space-around;font-size:11px;color:var(--muted);margin-top:3px}
.bar{height:6px;border-radius:99px;background:var(--line);overflow:hidden}
.fill{height:100%;background:var(--accent)}.fill.good{background:var(--good)}.fill.bad{background:var(--bad)}
.pill{display:inline-block;padding:1px 9px;border-radius:99px;font-size:12px;font-weight:600;white-space:nowrap}
.pill.good{background:var(--good-bg);color:var(--good)}.pill.ok{background:var(--ok-bg);color:var(--ok)}
.pill.bad{background:var(--bad-bg);color:var(--bad)}.pill.unknown{background:var(--line);color:var(--muted)}
.chart{margin-top:12px}
.chart svg{display:block;width:100%;height:130px;margin:10px 0 0}
.b.good{fill:var(--good)}.b.ok{fill:var(--ok)}.b.bad{fill:var(--bad)}.b:hover{opacity:.55}
.guide{stroke:var(--muted);stroke-dasharray:4 4;stroke-width:1;vector-effect:non-scaling-stroke;opacity:.6}
.legend{margin:0;font-size:12px;color:var(--muted)}
.key{display:inline-block;width:9px;height:9px;border-radius:2px;margin:0 4px 0 10px;vertical-align:-1px}
.key.good{background:var(--good)}.key.ok{background:var(--ok)}.key.bad{background:var(--bad)}
h3.section{font-size:16px;margin:8px 0 10px}
details{background:var(--panel);border:1px solid var(--line);border-radius:10px;padding:10px 14px;margin-bottom:6px}
summary{cursor:pointer;font-weight:600}details p{margin:6px 0 2px;color:var(--muted)}
table{width:100%;border-collapse:collapse;font-size:14px}
th,td{text-align:left;padding:9px 8px;border-bottom:1px solid var(--line);vertical-align:middle}
th{font-size:12px;color:var(--muted);font-weight:600;white-space:nowrap}
th.grp{text-align:center;color:var(--ink);border-bottom:2px solid var(--line)}
th[data-sort]{cursor:pointer;user-select:none}th[data-sort]:hover{color:var(--ink)}
td.num{font-variant-numeric:tabular-nums;white-space:nowrap}
.px{background:color-mix(in srgb,var(--accent) 5%,transparent)}
.tech td:first-child{color:var(--muted);width:40%}.tech td{word-break:break-all}
a{color:var(--accent);text-decoration:none}a:hover{text-decoration:underline}
input[type=search]{width:100%;max-width:320px;padding:9px 12px;border-radius:10px;border:1px solid var(--line);
background:var(--panel);color:var(--ink);font:inherit;margin-bottom:10px}
.tablewrap{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:2px 10px;overflow-x:auto;margin-bottom:28px}
.stats{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px;margin-bottom:24px}
.stat{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:14px 16px}
.stat b{display:block;font-size:26px}.stat span{color:var(--muted);font-size:13px}
.stat.good b{color:var(--good)}.stat.ok b{color:var(--ok)}.stat.bad b{color:var(--bad)}
footer{color:var(--muted);font-size:12px;margin-top:20px}
"""

_SORT_JS = """
document.querySelectorAll('th[data-sort]').forEach(function(th){
  th.addEventListener('click',function(){
    var table=th.closest('table'),body=table.tBodies[0],col=th.cellIndex,asc=th.dataset.dir!=='asc';
    table.querySelectorAll('th[data-sort]').forEach(function(o){o.dataset.dir='';o.querySelector('.arrow').textContent='';});
    th.dataset.dir=asc?'asc':'desc';th.querySelector('.arrow').textContent=asc?' ↑':' ↓';
    var rows=Array.prototype.slice.call(body.rows);
    rows.sort(function(a,b){
      var x=a.cells[col].dataset.v,y=b.cells[col].dataset.v,nx=parseFloat(x),ny=parseFloat(y);
      var c=(!isNaN(nx)&&!isNaN(ny))?nx-ny:String(x).localeCompare(String(y));
      return asc?c:-c;});
    rows.forEach(function(r){body.appendChild(r);});
  });
});
var q=document.getElementById('q');
if(q)q.addEventListener('input',function(){
  var t=q.value.toLowerCase();
  document.querySelectorAll('tbody tr').forEach(function(r){r.hidden=r.cells[0].textContent.toLowerCase().indexOf(t)<0;});
});
"""


def _page(title: str, body: str, script: str = "") -> str:
    stamp = datetime.now().strftime("%d-%m-%Y %H:%M")
    return (
        '<!doctype html><html lang="id"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1">'
        f"<title>{html.escape(title)}</title><style>{_CSS}</style></head><body><main>{body}"
        f"<footer>presaka metrics · {stamp} · data mentah: .json dan .csv di folder yang sama</footer>"
        f"</main>{f'<script>{script}</script>' if script else ''}</body></html>"
    )


def file_page(payload: dict, per_frame: list[tuple[float, float, float]] | None = None) -> str:
    level = verdict(payload)
    mode, psnr, ssim = _basis(payload)
    basis = "koordinat" if mode == "coordinate" else "piksel, frame terendah"
    stego = Path(str(payload.get("stego", ""))).name
    reference = Path(str(payload.get("reference", ""))).name
    rows = "".join(
        f"<tr><td>{html.escape(str(key))}</td><td>{html.escape(str(value))}</td></tr>" for key, value in payload.items()
    )
    body = (
        '<p class="eyebrow">Metrik Stegiano</p>'
        f"<h1>{html.escape(stego)}</h1>"
        f'<p class="sub">Cover: {html.escape(reference)}</p>'
        f'<div class="summary"><div class="big">Penilaian {_pill(level)}</div>'
        f"<p>Dasar: {basis}. PSNR {_fmt(psnr, 1, ' dB')}, SSIM {_fmt(ssim, 3)}.</p>"
        '<p class="legend"><span class="key good"></span>Baik <span class="key ok"></span>Cukup '
        '<span class="key bad"></span>Kurang</p>'
        f"{_verdict_calc(payload)}</div>"
        f"{_coordinate_section(payload)}"
        f"{_pixel_section(payload, per_frame or [])}"
        f"{_message_section(payload)}"
        f"{_settings_section([payload], _settings_note([payload]))}"
        f'<h3 class="section">Keterangan</h3>{_NOTES}'
        f'<details><summary>Semua nilai</summary><table class="tech"><tbody>{rows}</tbody></table></details>'
    )
    return _page(f"Metrik {stego}", body)


def _cell(text: str, value: object, cls: str = "") -> str:
    sort_value = "" if value is None else ("1e9" if value == math.inf else str(value))
    return f'<td class="{cls}" data-v="{html.escape(sort_value)}">{text}</td>'


def summary_page(rows: list[dict], title: str, pages: dict[str, str]) -> str:
    """``pages`` maps each stego path to the file name of its own page, for the row link."""
    counts = {key: 0 for key in BANDS}
    crc_ok = 0
    order = {"good": 0, "ok": 1, "bad": 2, "unknown": 3}
    body_rows = []
    for row in rows:
        level = verdict(row)
        counts[level] += 1
        crc = row.get("crc_ok") is True
        crc_ok += crc
        stego = str(row.get("stego", ""))
        name = Path(stego).name.removesuffix(".stego.tgs")
        link = pages.get(stego)
        name_html = f'<a href="{html.escape(link)}">{html.escape(name)}</a>' if link else html.escape(name)
        pixel = _has_pixel(row)
        p_psnr = _num(row.get("pixel_psnr_min")) if pixel else None
        p_ssim = _num(row.get("pixel_ssim_min")) if pixel else None
        c_psnr = _num(row.get("coord_psnr"))
        c_ssim = _num(row.get("coord_ssim_min"))
        changed = _num(row.get("coord_changed"))
        after = _num(row.get("stego_bytes"))
        before = _num(row.get("reference_bytes"))
        delta = after - before if after is not None and before is not None else None
        body_rows.append(
            "<tr>"
            + _cell(name_html, name)
            + _cell(_pill(level), order[level])
            + _cell(_fmt(p_psnr, 1, " dB"), p_psnr, "num px")
            + _cell(_fmt(p_ssim, 3), p_ssim, "num px")
            + _cell(_fmt(c_psnr, 1, " dB"), c_psnr, "num")
            + _cell(_fmt(c_ssim, 4), c_ssim, "num")
            + _cell(f"{_int(changed)} / {_int(_num(row.get('coord_slots')))}", changed, "num")
            + _cell(("+" if (delta or 0) >= 0 else "−") + _kb(abs(delta)) if delta is not None else "–", delta, "num")
            + _cell(_pill("good" if crc else "bad").replace(BANDS["good"], "Lolos").replace(BANDS["bad"], "Gagal"), int(crc))
            + "</tr>"
        )
    total = len(rows)
    stats = (
        f'<div class="stat"><b>{total}</b><span>stiker</span></div>'
        f'<div class="stat good"><b>{counts["good"]}</b><span>Baik</span></div>'
        f'<div class="stat ok"><b>{counts["ok"]}</b><span>Cukup</span></div>'
        f'<div class="stat bad"><b>{counts["bad"]}</b><span>Kurang</span></div>'
        f'<div class="stat {"good" if crc_ok == total else "bad"}"><b>{crc_ok}/{total}</b><span>CRC lolos</span></div>'
    )
    columns = [
        ("Stiker", ""), ("Penilaian", ""), ("PSNR min", "px"), ("SSIM min", "px"),
        ("PSNR", ""), ("SSIM min", ""), ("Slot berubah", ""), ("Δ ukuran", ""), ("CRC", ""),
    ]
    group_row = (
        '<tr><th></th><th></th><th class="grp px" colspan="2">Piksel</th>'
        '<th class="grp" colspan="3">Koordinat</th><th></th><th></th></tr>'
    )
    sort_row = "<tr>" + "".join(
        f'<th data-sort class="{cls}">{text}<span class="arrow"></span></th>' for text, cls in columns
    ) + "</tr>"
    body = (
        '<p class="eyebrow">Metrik Stegiano · ringkasan</p>'
        f"<h1>{html.escape(title)}</h1>"
        '<p class="sub">Satu baris per stiker. Klik nama untuk detail, klik judul kolom untuk mengurutkan.</p>'
        f'<div class="stats">{stats}</div>'
        '<input id="q" type="search" placeholder="Cari stiker" aria-label="Cari stiker">'
        f'<div class="tablewrap"><table><thead>{group_row}{sort_row}</thead>'
        f'<tbody>{"".join(body_rows)}</tbody></table></div>'
        f"{_settings_section(rows, _settings_note(rows))}"
        f'<h3 class="section">Keterangan</h3>{_NOTES}'
    )
    return _page(f"Ringkasan {title}", body, _SORT_JS)
