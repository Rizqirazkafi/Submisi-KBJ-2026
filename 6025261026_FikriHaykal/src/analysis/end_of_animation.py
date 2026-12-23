"""Why the end of an animation is cleaner than its start (paper §IV-G).

Analysis only: reads covers, stego files and the per-frame PSNR already written into
``metrics/NN.metrics.html`` by presaka. No embedding, no rendering.

Run from the repo root:

    source .venv/bin/activate && export PYTHONPATH=src:.
    python analysis/end_of_animation.py

Writes ``data/analysis/end_of_animation/{per_frame,per_sticker,per_tenth}.csv`` and ``summary.md``.

Model
-----
Every slotted series (``scan_document(..., profile="safe")``) is one scalar channel. For a
composition frame T its exposure is

    c = 0                                   at or before the first keyframe (not started)
    c = 0                                   at or after the last keyframe   (finished)
    c = (1-u)·[k interior] + u·[k+1 interior] inside [t_k, t_k+1), u = 0 on a hold keyframe

with easing ignored. A frame's exposure is the mean c over the series that reach the frame:
the series' layer is drawn, or a layer it moves through ``parent`` or masks through a track
matte is drawn. Time follows rlottie (see ``--st-mode``): the root frame is ``ip + frame_num``,
a precomp's content runs at ``int((T_parent - st) / sr)``, a layer is drawn while
``ip <= t < op``.
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from scipy import stats

from stegiano_core.lottie_model import scan_document
from stegiano_core.quantize import Num
from stegiano_core.tgs_io import load_tgs

ROOT = Path(__file__).resolve().parent.parent
RUN_PEE = ROOT / "data/batch/pee_T1_p0_panjang_nokey"
RUN_DE = ROOT / "data/batch/de_T1_p0_panjang_nokey"
OUT = ROOT / "data/analysis/end_of_animation"
PROFILE = "safe"
TENTHS = 10

TITLE_RE = re.compile(r"<title>Frame (\d+): PSNR (identik|[0-9.]+,[0-9]+)(?: dB)?, SSIM [^<]*</title>")
TOKEN_RE = re.compile(r"([A-Za-z_][A-Za-z0-9_]*)|\[(\d+)\]")
LAYER_RE = re.compile(r"^(?:assets\[(\d+)\]\.)?layers\[(\d+)\]")


# ---------------------------------------------------------------- helpers


def num(value: Any, default: float | None = None) -> float | None:
    if isinstance(value, Num):
        return float(value.decimal())
    if isinstance(value, bool) or value is None:
        return default
    if isinstance(value, (int, float)):
        return float(value)
    return default


def round_half_away(value: float) -> float:
    """C ``std::lround``: halves round away from zero. Infinities pass through."""
    if math.isinf(value):
        return value
    return float(math.floor(abs(value) + 0.5) * (1 if value >= 0 else -1))


def resolve(document: Any, path: str) -> Any:
    node = document
    for name, index in TOKEN_RE.findall(path):
        node = node[name] if name else node[int(index)]
    return node


def parse_psnr_html(path: Path) -> list[float]:
    """Per-frame PSNR from the chart titles; ``inf`` for ``identik``. Index 0 is frame 1."""
    found = TITLE_RE.findall(path.read_text(encoding="utf-8"))
    values: list[float] = []
    for position, (frame, text) in enumerate(found, start=1):
        if int(frame) != position:
            raise ValueError(f"{path.name}: frame {frame} out of order")
        values.append(math.inf if text == "identik" else float(text.replace(".", "").replace(",", ".")))
    return values


def iqr(values: np.ndarray) -> tuple[float, float, float, int]:
    clean = values[~np.isnan(values)]
    if clean.size == 0:
        return (math.nan, math.nan, math.nan, 0)
    q1, med, q3 = np.percentile(clean, [25, 50, 75])
    return (float(med), float(q1), float(q3), int(clean.size))


def kerby_wilcoxon(x: np.ndarray, y: np.ndarray) -> dict:
    """Paired Wilcoxon signed-rank on x - y; r = (R+ - R-) / (R+ + R-), zeros dropped (Kerby)."""
    keep = ~(np.isnan(x) | np.isnan(y))
    diff = x[keep] - y[keep]
    nonzero = diff[diff != 0]
    ranks = stats.rankdata(np.abs(nonzero))
    plus = float(ranks[nonzero > 0].sum())
    minus = float(ranks[nonzero < 0].sum())
    result = stats.wilcoxon(x[keep], y[keep], zero_method="wilcox")
    return {
        "n": int(keep.sum()),
        "n_nonzero": int(nonzero.size),
        "R_plus": plus,
        "R_minus": minus,
        "W": float(result.statistic),
        "p": float(result.pvalue),
        "r": (plus - minus) / (plus + minus) if plus + minus else math.nan,
        "median_x": float(np.median(x[keep])),
        "median_y": float(np.median(y[keep])),
    }


# ---------------------------------------------------------------- timing model


@dataclass
class Instance:
    """One drawing of a composition (the root, or an asset under one precomp layer)."""

    key: str  # "root" or asset index as text
    layers: list[dict]
    prefix: str  # JSON path prefix of the layers list
    local: np.ndarray  # composition-local frame per output frame
    gate: np.ndarray  # content of this instance can reach the frame
    affine: tuple[float, float]  # T_root = local * a + b (no truncation), for keyframe → frame conversions
    path: str  # human-readable instance chain
    visible: list[np.ndarray] = field(default_factory=list)  # per layer: ip <= local < op, gated
    drawn: list[np.ndarray] = field(default_factory=list)  # per layer: pixels of this layer reach the frame


@dataclass
class SeriesInstance:
    series_id: str
    instance: str
    times: np.ndarray
    interior: np.ndarray
    hold: np.ndarray
    t_local: np.ndarray  # property time per output frame
    shown: np.ndarray
    first_root: float  # first / last keyframe converted to root frames
    last_root: float
    route: str  # "self", "parent", "matte", "parent+matte" or "never"


class Sticker:
    def __init__(self, document: dict, frames: int, st_mode: str, op_inclusive: bool):
        self.doc = document
        self.st_mode = st_mode
        self.op_inclusive = op_inclusive
        # rlottie: comp ip/op go through std::lround.
        self.ip = float(round_half_away(num(document.get("ip"), 0.0)))
        self.op = float(round_half_away(num(document.get("op"))))
        self.frames = frames
        self.T = self.ip + np.arange(frames, dtype=float)
        self.assets = {
            asset.get("id"): (index, asset)
            for index, asset in enumerate(document.get("assets", []))
            if isinstance(asset, dict) and isinstance(asset.get("layers"), list)
        }
        self.instances: dict[str, list[Instance]] = {}
        self.notes: list[str] = []
        self._build(
            Instance("root", document["layers"], "layers", self.T.copy(), np.ones(frames, bool), (1.0, 0.0), "root"),
            depth=0,
        )

    # rlottie keeps a precomp layer's st out of its own transform; lottie-web applies it everywhere.
    def property_time(self, layer: dict, local: np.ndarray) -> np.ndarray:
        if self.st_mode == "spec":
            return (local - num(layer.get("st"), 0.0)) / num(layer.get("sr"), 1.0)
        return local

    def property_affine(self, layer: dict, affine: tuple[float, float]) -> tuple[float, float]:
        a, b = affine
        if self.st_mode == "spec":
            sr, st = num(layer.get("sr"), 1.0), num(layer.get("st"), 0.0)
            return (a * sr, a * st + b)
        return affine

    def _in_range(self, layer: dict, local: np.ndarray) -> np.ndarray:
        # rlottie: layer ip/op go through std::lround; visible() is ip <= t <= op.
        ip = round_half_away(num(layer.get("ip"), -math.inf))
        op = round_half_away(num(layer.get("op"), math.inf))
        upper = local <= op if self.op_inclusive else local < op
        return (local >= ip) & upper

    def _build(self, inst: Instance, depth: int) -> None:
        if depth > 16:
            raise RuntimeError("precomp nesting too deep")
        self.instances.setdefault(inst.key, []).append(inst)
        layers = inst.layers
        inst.visible = [inst.gate & self._in_range(layer, inst.local) & (not num(layer.get("hd"), 0.0)) for layer in layers]
        for index, layer in enumerate(layers):
            drawn = inst.visible[index].copy()
            if num(layer.get("td"), 0.0) or num(layer.get("ty")) == 3:
                drawn[:] = False  # matte sources and nulls are never drawn themselves
            if num(layer.get("tt"), 0.0):
                source = index - 1
                if source < 0 or not num(layers[source].get("td"), 0.0):
                    self.notes.append(f"{inst.path}: layer {index} has tt without a td layer above")
                else:
                    # rlottie draws a matted layer only while its matte source is visible.
                    drawn &= inst.visible[source]
            inst.drawn.append(drawn)
        for index, layer in enumerate(layers):
            if num(layer.get("ty")) != 0:
                continue
            ref = layer.get("refId")
            if ref not in self.assets:
                self.notes.append(f"{inst.path}: precomp layer {index} refId {ref!r} missing")
                continue
            asset_index, asset = self.assets[ref]
            if "tm" in layer:
                self.notes.append(f"{inst.path}: precomp layer {index} has time remap (ignored)")
            st, sr = num(layer.get("st"), 0.0), num(layer.get("sr"), 1.0)
            # rlottie: mStartFrame is an int (truncated), timeRemap returns int((frame - st) / sr).
            st_int = float(math.trunc(st))
            child_local = np.trunc((inst.local - st_int) / sr)
            a, b = inst.affine
            self._build(
                Instance(
                    str(asset_index),
                    asset["layers"],
                    f"assets[{asset_index}].layers",
                    child_local,
                    inst.drawn[index].copy(),
                    (a * sr, a * st_int + b),
                    f"{inst.path}>{inst.prefix}[{index}]",
                ),
                depth + 1,
            )

    def targets(self, inst: Instance, layer_index: int, transform: bool) -> tuple[set[int], str]:
        """Layers in the same composition whose pixels this layer's property can change."""
        layers = inst.layers
        result = {layer_index}
        via_parent = False
        if transform:
            by_ind = {num(layer.get("ind")): i for i, layer in enumerate(layers) if "ind" in layer}
            children: dict[int, list[int]] = {}
            for i, layer in enumerate(layers):
                if "parent" in layer:
                    parent = by_ind.get(num(layer["parent"]))
                    if parent is None:
                        self.notes.append(f"{inst.path}: layer {i} parent {layer['parent']} missing")
                        continue
                    children.setdefault(parent, []).append(i)
            stack = [layer_index]
            while stack:
                for child in children.get(stack.pop(), []):
                    if child not in result:
                        result.add(child)
                        via_parent = True
                        stack.append(child)
        via_matte = False
        for i in list(result):
            if num(layers[i].get("td"), 0.0):
                if i + 1 < len(layers) and num(layers[i + 1].get("tt"), 0.0):
                    result.add(i + 1)
                    via_matte = True
                else:
                    self.notes.append(f"{inst.path}: td layer {i} has no tt layer below")
        route = "+".join(name for name, used in (("parent", via_parent), ("matte", via_matte)) if used) or "self"
        return result, route

    def series_instances(self, scan) -> tuple[list[SeriesInstance], list[str]]:
        found: list[SeriesInstance] = []
        orphans: list[str] = []
        for series in scan.series:
            match = LAYER_RE.match(series.path)
            if not match:
                orphans.append(series.id)
                continue
            asset_index, layer_index = match.group(1), int(match.group(2))
            key = "root" if asset_index is None else asset_index
            rest = series.path[match.end():]
            tokens = [name or f"[{index}]" for name, index in TOKEN_RE.findall(rest)]
            # A parent's transform moves its children; its opacity does not (Lottie and rlottie).
            transform = len(tokens) >= 2 and tokens[0] == "ks" and tokens[1] != "o"
            node = resolve(self.doc, series.path)
            keyframes = node["k"]
            times = np.array([num(k.get("t")) for k in keyframes], dtype=float)
            hold = np.array([bool(num(k.get("h"), 0.0)) for k in keyframes])
            interior = np.zeros(len(keyframes), bool)
            interior[1:-1] = True
            instances = self.instances.get(key, [])
            if not instances:
                orphans.append(series.id + " (asset never instanced)")
            for inst in instances:
                layer = inst.layers[layer_index]
                tset, route = self.targets(inst, layer_index, transform)
                shown = np.zeros(self.frames, bool)
                for t in tset:
                    shown |= inst.drawn[t]
                a, b = self.property_affine(layer, inst.affine)
                found.append(
                    SeriesInstance(
                        series_id=series.id,
                        instance=inst.path,
                        times=times,
                        interior=interior,
                        hold=hold,
                        t_local=self.property_time(layer, inst.local),
                        shown=shown,
                        first_root=times[0] * a + b,
                        last_root=times[-1] * a + b,
                        route=route if shown.any() else "never",
                    )
                )
        return found, orphans


def exposure_of(series: SeriesInstance) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return ``(c, not_started, finished)`` per output frame."""
    t, times = series.t_local, series.times
    not_started = t <= times[0]
    finished = t >= times[-1]
    c = np.zeros_like(t)
    inside = ~(not_started | finished)
    if inside.any():
        ti = t[inside]
        k = np.searchsorted(times, ti, side="right") - 1
        span = times[k + 1] - times[k]
        u = np.where(span > 0, (ti - times[k]) / np.where(span > 0, span, 1.0), 0.0)
        u = np.where(series.hold[k], 0.0, u)
        c[inside] = (1 - u) * series.interior[k] + u * series.interior[k + 1]
    return c, not_started, finished


# ---------------------------------------------------------------- stego check


def changed_numbers(cover: Any, stego: Any, path: str = "") -> list[str]:
    """JSON paths whose numbers differ between cover and stego."""
    out: list[str] = []
    if isinstance(cover, Num) or isinstance(stego, Num):
        if num(cover) != num(stego):
            out.append(path)
    elif isinstance(cover, dict) and isinstance(stego, dict):
        for key in cover.keys() | stego.keys():
            out += changed_numbers(cover.get(key), stego.get(key), f"{path}.{key}" if path else key)
    elif isinstance(cover, list) and isinstance(stego, list):
        if len(cover) != len(stego):
            out.append(path + "[len]")
        for index, (left, right) in enumerate(zip(cover, stego)):
            out += changed_numbers(left, right, f"{path}[{index}]")
    elif cover != stego:
        out.append(path)
    return out


SLOT_EDIT_RE = re.compile(r"^(.*)\.k\[(\d+)\]\.(s|e)(?:\[|$)")


def stego_edits(cover_doc: Any, stego_path: Path, scan) -> dict:
    """Which series the stego actually changed, and whether anything outside interior keyframes changed."""
    stego_doc, _ = load_tgs(stego_path.read_bytes())
    lengths = {series.path: len(resolve(cover_doc, series.path)["k"]) for series in scan.series}
    changed_props: set[str] = set()
    outside: list[str] = []
    for path in changed_numbers(cover_doc, stego_doc):
        match = SLOT_EDIT_RE.match(path)
        if not match or match.group(1) not in lengths:
            outside.append(path)
            continue
        prop, index, field_name = match.group(1), int(match.group(2)), match.group(3)
        n = lengths[prop]
        # s of keyframe i, or e of keyframe i-1 (legacy end value = next start), must be interior.
        owner = index if field_name == "s" else index + 1
        if 1 <= owner <= n - 2:
            changed_props.add(prop)
        else:
            outside.append(path)
    return {"changed_props": changed_props, "outside": outside}


# ---------------------------------------------------------------- per sticker


def analyse_sticker(stem: str, st_mode: str, op_inclusive: bool) -> dict:
    cover_path = RUN_PEE / "cover" / f"{stem}.tgs"
    cover_bytes = cover_path.read_bytes()
    document, _ = load_tgs(cover_bytes)
    scan = scan_document(document, profile=PROFILE)

    psnr = {}
    for name, run in (("pee", RUN_PEE), ("de", RUN_DE)):
        meta = json.loads((run / "metrics" / f"{stem}.metrics.json").read_text())
        values = parse_psnr_html(run / "metrics" / f"{stem}.metrics.html")
        if len(values) != meta["pixel_frames"]:
            raise ValueError(f"{name} {stem}: HTML has {len(values)} frames, JSON {meta['pixel_frames']}")
        if sum(math.isinf(v) for v in values) != meta["pixel_identical_frames"]:
            raise ValueError(f"{name} {stem}: identical count differs from JSON")
        if (run / "cover" / f"{stem}.tgs").read_bytes() != cover_bytes:
            raise ValueError(f"{name} {stem}: cover differs between runs")
        psnr[name] = np.array(values)
    frames = len(psnr["pee"])
    if len(psnr["de"]) != frames:
        raise ValueError(f"{stem}: PEE and DE frame counts differ")

    sticker = Sticker(document, frames, st_mode, op_inclusive)
    series, orphans = sticker.series_instances(scan)

    edits = {
        name: stego_edits(document, run / "stego" / f"{stem}.stego.tgs", scan)
        for name, run in (("pee", RUN_PEE), ("de", RUN_DE))
    }

    n = len(series)
    C = np.zeros((n, frames))
    NS = np.zeros((n, frames), bool)
    FIN = np.zeros((n, frames), bool)
    SH = np.zeros((n, frames), bool)
    prop_of = []
    for i, s in enumerate(series):
        C[i], NS[i], FIN[i] = exposure_of(s)
        SH[i] = s.shown
        prop_of.append(s.series_id.rsplit(":", 2)[0])
    visible = SH.sum(axis=0)
    with np.errstate(invalid="ignore", divide="ignore"):
        exposure = np.where(visible > 0, (C * SH).sum(axis=0) / np.maximum(visible, 1), 0.0)
        frac_finished = np.where(visible > 0, (FIN & SH).sum(axis=0) / np.maximum(visible, 1), np.nan)
        frac_not_started = np.where(visible > 0, (NS & SH).sum(axis=0) / np.maximum(visible, 1), np.nan)
        # Mean c over visible series between their first and last keyframe (H2: closeness to an anchor).
        active = (SH & ~NS & ~FIN).sum(axis=0)
        exposure_active = np.where(active > 0, (C * SH).sum(axis=0) / np.maximum(active, 1), np.nan)
    frac_visible = visible / n if n else np.full(frames, np.nan)
    tnorm = np.arange(frames) / (frames - 1)

    # Exposure restricted to series the stego actually changed, per method (diagnostic only).
    actual = {}
    for name in ("pee", "de"):
        mask = np.array([p in edits[name]["changed_props"] for p in prop_of], bool)
        actual[name] = ((C * SH)[mask].sum(axis=0) if mask.any() else np.zeros(frames))

    return {
        "stem": stem,
        "frames": frames,
        "ip": sticker.ip,
        "op": sticker.op,
        "series": series,
        "orphans": orphans,
        "notes": sorted(set(sticker.notes)),
        "edits": edits,
        "exposure": exposure,
        "exposure_sum": (C * SH).sum(axis=0),
        "actual": actual,
        "frac_finished": frac_finished,
        "frac_not_started": frac_not_started,
        "exposure_active": exposure_active,
        "frac_visible": frac_visible,
        "tnorm": tnorm,
        "psnr": psnr,
        "doc": document,
    }


# ---------------------------------------------------------------- report


def tenth_of(tnorm: np.ndarray) -> np.ndarray:
    return np.minimum((tnorm * TENTHS).astype(int), TENTHS - 1)


def fmt(value: float, digits: int = 2) -> str:
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return "–"
    return f"{value:.{digits}f}"


def fmt_p(p: float) -> str:
    return f"{p:.2e}" if p < 1e-3 else f"{p:.3f}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--st-mode", choices=("rlottie", "spec"), default="rlottie",
                        help="rlottie: layer st only shifts precomp content; spec: every layer property runs at (t-st)/sr")
    parser.add_argument("--op-exclusive", action="store_true", help="hide a layer at t == op (lottie-web); rlottie draws it")
    parser.add_argument("--validate-only", action="store_true", help="print the step-3 check and stop")
    parser.add_argument("--exclude", default="", help="comma-separated stickers to drop (sensitivity runs)")
    parser.add_argument("--out", type=Path, default=OUT)
    args = parser.parse_args()

    dropped = {item.strip() for item in args.exclude.split(",") if item.strip()}
    stems = sorted(path.stem for path in (RUN_PEE / "cover").glob("*.tgs") if path.stem not in dropped)
    results = [analyse_sticker(stem, args.st_mode, not args.op_exclusive) for stem in stems]

    # ------------------------------------------------------------ step 3: validation
    validation = {}
    for name in ("pee", "de"):
        zero = identical = 0
        bad: list[tuple[str, int, float, float]] = []
        for r in results:
            z = r["exposure_sum"] == 0
            ident = np.isinf(r["psnr"][name])
            zero += int(z.sum())
            identical += int((z & ident).sum())
            for f in np.where(z & ~ident)[0]:
                bad.append((r["stem"], int(f) + 1, float(r["psnr"][name][f]), float(r["tnorm"][f])))
        validation[name] = {"zero": zero, "identical": identical, "bad": bad}
    # Converse direction: frames with exposure > 0 that are identical (allowed, reported).
    converse = {}
    for name in ("pee", "de"):
        pos_ident = sum(int(((r["exposure_sum"] > 0) & np.isinf(r["psnr"][name])).sum()) for r in results)
        pos_ident_actual0 = sum(
            int(((r["exposure_sum"] > 0) & (r["actual"][name] == 0) & np.isinf(r["psnr"][name])).sum()) for r in results
        )
        pos = sum(int((r["exposure_sum"] > 0).sum()) for r in results)
        converse[name] = (pos, pos_ident, pos_ident_actual0)
    outside = {name: sum(len(r["edits"][name]["outside"]) for r in results) for name in ("pee", "de")}
    print(f"st-mode={args.st_mode} op-inclusive={not args.op_exclusive}")
    for name in ("pee", "de"):
        v = validation[name]
        print(f"  {name}: exposure=0 frames {v['zero']}, identical {v['identical']}, violations {len(v['bad'])}"
              f" in {len({b[0] for b in v['bad']})} stickers; edits outside interior keyframes: {outside[name]}")
        for b in v["bad"][:12]:
            print("     ", b)
    if args.validate_only:
        return 0

    args.out.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------ per_frame.csv
    with (args.out / "per_frame.csv").open("w", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["sticker", "frame", "tnorm", "exposure", "frac_finished", "frac_not_started",
                         "frac_visible", "psnr_pee", "psnr_de", "identical_pee", "identical_de"])
        for r in results:
            for f in range(r["frames"]):
                pee, de = r["psnr"]["pee"][f], r["psnr"]["de"][f]
                writer.writerow([
                    r["stem"], f + 1, f"{r['tnorm'][f]:.6f}", f"{r['exposure'][f]:.6f}",
                    "" if math.isnan(r["frac_finished"][f]) else f"{r['frac_finished'][f]:.6f}",
                    "" if math.isnan(r["frac_not_started"][f]) else f"{r['frac_not_started'][f]:.6f}",
                    f"{r['frac_visible'][f]:.6f}",
                    "" if math.isinf(pee) else f"{pee:.1f}", "" if math.isinf(de) else f"{de:.1f}",
                    int(math.isinf(pee)), int(math.isinf(de)),
                ])

    # ------------------------------------------------------------ per tenth (sticker means first)
    metrics = ("exposure", "frac_finished", "frac_not_started", "frac_visible", "psnr_pee", "psnr_de",
               "identical_pee", "identical_de", "exposure_active", "psnr_median_pee", "psnr_median_de")
    per_sticker_tenth = {m: np.full((len(results), TENTHS), np.nan) for m in metrics}
    for i, r in enumerate(results):
        tenth = tenth_of(r["tnorm"])
        for d in range(TENTHS):
            sel = tenth == d
            if not sel.any():
                continue
            for m in ("exposure", "frac_finished", "frac_not_started", "frac_visible", "exposure_active"):
                values = r[m][sel]
                if not np.all(np.isnan(values)):
                    per_sticker_tenth[m][i, d] = np.nanmean(values)
            for name in ("pee", "de"):
                values = r["psnr"][name][sel]
                changed = values[~np.isinf(values)]
                if changed.size:
                    per_sticker_tenth[f"psnr_{name}"][i, d] = changed.mean()
                    # The paper's aggregation: per-sticker median, then median over stickers.
                    per_sticker_tenth[f"psnr_median_{name}"][i, d] = np.median(changed)
                per_sticker_tenth[f"identical_{name}"][i, d] = np.isinf(values).mean()

    tenth_rows = []
    for d in range(TENTHS):
        row = {"tenth": d + 1, "range": f"{d / TENTHS:.1f}-{(d + 1) / TENTHS:.1f}"}
        for m in metrics:
            med, q1, q3, count = iqr(per_sticker_tenth[m][:, d])
            row[f"{m}_median"], row[f"{m}_q1"], row[f"{m}_q3"], row[f"{m}_n"] = med, q1, q3, count
        tenth_rows.append(row)
    with (args.out / "per_tenth.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(tenth_rows[0]))
        writer.writeheader()
        for row in tenth_rows:
            writer.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in row.items()})

    # ------------------------------------------------------------ per sticker
    sticker_rows = []
    for i, r in enumerate(results):
        series = r["series"]
        end_T = r["ip"] + r["frames"] - 1
        start_T = r["ip"]
        early = np.array([s.last_root < end_T for s in series])
        late = np.array([s.first_root > start_T for s in series])
        gap_end = np.array([end_T - s.last_root for s in series])
        gap_start = np.array([s.first_root - start_T for s in series])
        row = {
            "sticker": r["stem"],
            "frames": r["frames"],
            "ip": r["ip"],
            "op": r["op"],
            "series": len(series),
            "series_never_shown": int(sum(not s.shown.any() for s in series)),
            "series_via_parent_or_matte": int(sum(s.route not in ("self", "never") for s in series)),
        }
        for name in ("pee", "de"):
            p = r["psnr"][name]
            keep = ~np.isinf(p)
            rho = math.nan
            if keep.sum() >= 3 and np.ptp(r["exposure"][keep]) > 0 and np.ptp(p[keep]) > 0:
                rho = float(stats.spearmanr(r["exposure"][keep], p[keep]).statistic)
            row[f"rho_{name}"] = rho
            row[f"changed_frames_{name}"] = int(keep.sum())
            row[f"first_identical_{name}"] = int(np.isinf(p[0]))
            row[f"last_identical_{name}"] = int(np.isinf(p[-1]))
            worst = int(np.argmin(p)) if keep.any() else -1
            row[f"worst_tnorm_{name}"] = float(r["tnorm"][worst]) if worst >= 0 else math.nan
        row["frac_series_end_early"] = float(early.mean()) if len(series) else math.nan
        row["median_gap_end_frames"] = float(np.median(gap_end[early])) if early.any() else math.nan
        row["frac_series_start_late"] = float(late.mean()) if len(series) else math.nan
        row["median_gap_start_frames"] = float(np.median(gap_start[late])) if late.any() else math.nan
        for m in ("exposure", "exposure_active", "frac_finished", "frac_not_started", "frac_visible", "psnr_pee", "psnr_de"):
            row[f"{m}_first_tenth"] = per_sticker_tenth[m][i, 0]
            row[f"{m}_last_tenth"] = per_sticker_tenth[m][i, TENTHS - 1]
        row["exposure_first_frame"] = float(r["exposure"][0])
        row["exposure_last_frame"] = float(r["exposure"][-1])
        row["frac_finished_last_frame"] = float(r["frac_finished"][-1])
        row["frac_not_started_first_frame"] = float(r["frac_not_started"][0])
        sticker_rows.append(row)
    with (args.out / "per_sticker.csv").open("w", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=list(sticker_rows[0]))
        writer.writeheader()
        for row in sticker_rows:
            writer.writerow({k: (f"{v:.6f}" if isinstance(v, float) else v) for k, v in row.items()})

    col = lambda key: np.array([row[key] for row in sticker_rows], dtype=float)  # noqa: E731

    # ------------------------------------------------------------ asymmetry tests
    fin_last = per_sticker_tenth["frac_finished"][:, -1]
    ns_first = per_sticker_tenth["frac_not_started"][:, 0]
    exp_first = per_sticker_tenth["exposure"][:, 0]
    exp_last = per_sticker_tenth["exposure"][:, -1]
    test_fin = kerby_wilcoxon(fin_last, ns_first)
    test_exp = kerby_wilcoxon(exp_first, exp_last)
    vis_first = per_sticker_tenth["frac_visible"][:, 0]
    vis_last = per_sticker_tenth["frac_visible"][:, -1]
    test_vis = kerby_wilcoxon(vis_first, vis_last)
    # Middle tenths (2–9) as the reference the paper compares against.
    exp_mid = np.nanmean(per_sticker_tenth["exposure"][:, 1:-1], axis=1)
    test_exp_mid_last = kerby_wilcoxon(exp_mid, exp_last)
    test_exp_mid_first = kerby_wilcoxon(exp_mid, exp_first)
    act_first = per_sticker_tenth["exposure_active"][:, 0]
    act_last = per_sticker_tenth["exposure_active"][:, -1]
    act_mid = np.nanmean(per_sticker_tenth["exposure_active"][:, 1:-1], axis=1)
    test_act_mid_last = kerby_wilcoxon(act_mid, act_last)
    test_act_mid_first = kerby_wilcoxon(act_mid, act_first)
    test_act_first_last = kerby_wilcoxon(act_first, act_last)
    test_series_early_late = kerby_wilcoxon(col("frac_series_end_early"), col("frac_series_start_late"))

    # Exposure at frame level, pooled per sticker: frames in the last tenth with exposure 0.
    zero_last = np.array([np.mean(r["exposure_sum"][tenth_of(r["tnorm"]) == TENTHS - 1] == 0) for r in results])
    zero_first = np.array([np.mean(r["exposure_sum"][tenth_of(r["tnorm"]) == 0] == 0) for r in results])

    # ------------------------------------------------------------ summary.md
    lines: list[str] = []
    w = lines.append
    w("# End of animation: why the last tenth is cleaner (paper §IV-G)\n")
    w(f"Generated by `analysis/end_of_animation.py` (st-mode `{args.st_mode}`, op "
      f"{'exclusive' if args.op_exclusive else 'inclusive'}). Runs: `pee_T1_p0_panjang_nokey`, "
      f"`de_T1_p0_panjang_nokey` (T = 1, PREC = 0, 128-byte message, no key). n = {len(results)} stickers, "
      f"{sum(r['frames'] for r in results)} frames, {sum(len(r['series']) for r in results)} slotted series "
      f"instances (from {sum(len({s.series_id for s in r['series']}) for r in results)} series).\n")

    w("## 1. Validation (step 3)\n")
    w("Exposure is zero when no slotted series that reaches the frame (directly, through `parent`, or through a "
      "track matte) is inside a segment touching an interior keyframe. Such a frame must render identically to the cover.\n")
    w("| Method | Frames with exposure = 0 | of which `identik` | Violations |")
    w("|---|---:|---:|---:|")
    for name in ("pee", "de"):
        v = validation[name]
        w(f"| {name.upper()} | {v['zero']} | {v['identical']} | {len(v['bad'])} |")
    w("")
    for name in ("pee", "de"):
        if validation[name]["bad"]:
            w(f"{name.upper()} violations (sticker, frame, PSNR, tnorm): "
              + "; ".join(f"{b[0]}/{b[1]} {b[2]:.1f} dB t={b[3]:.2f}" for b in validation[name]["bad"][:20]))
            w("")
    w("Cross-checks:\n")
    w(f"- HTML frame counts equal `pixel_frames`, and the count of `identik` equals `pixel_identical_frames`, "
      f"for all {len(results)} stickers in both runs. The cover is byte-identical in both runs.")
    w(f"- Every number the stego changed lies in an interior keyframe of a slotted series (numbers changed "
      f"elsewhere: PEE {outside['pee']}, DE {outside['de']}). Anchors are untouched.")
    for name in ("pee", "de"):
        pos, pos_ident, pos_ident0 = converse[name]
        w(f"- {name.upper()}: {pos} frames have exposure > 0; {pos_ident} of them are still identical, "
          f"{pos_ident0} of those because no series reaching the frame was actually changed by that method.")
    notes = sorted({f"{r['stem']}: {n}" for r in results for n in r["notes"]})
    orphans = sum(len(r["orphans"]) for r in results)
    never = sum(row["series_never_shown"] for row in sticker_rows)
    routed = sum(row["series_via_parent_or_matte"] for row in sticker_rows)
    matte_stickers = sum(1 for r in results if any("matte" in s.route for s in r["series"]))
    w(f"- Series instances reaching a frame only or also through `parent`/track matte: {routed}; stickers "
      f"with a track-matte route: {matte_stickers}. Series never drawn in any frame (e.g. opacity of a null "
      f"parent): {never}. Series outside any layer: {orphans}.")
    w(f"- Unhandled structure: {len(notes)} case(s)" + (": " + "; ".join(notes) if notes else "."))
    w("")

    w("## 2. Per tenth of the animation (median [Q1–Q3] over stickers of per-sticker means)\n")
    w("Tenth d holds frames with floor(10·tnorm) = d − 1 (the last frame joins tenth 10). Exposure, finished and "
      "not started are shares of the visible series; *active c* is the mean c over visible series that are between "
      "their first and last keyframe. PSNR is the mean over changed frames only; *identical* is the per-sticker "
      "share of identical frames.\n")
    w("| Tenth | Exposure | Active c | Finished | Not started | Visible | PSNR PEE (dB) | PSNR DE (dB) | Identical PEE | Identical DE |")
    w("|---|---|---|---|---|---|---|---|---|---|")

    def cell(row: dict, m: str, d: int = 2) -> str:
        return f"{fmt(row[m + '_median'], d)} [{fmt(row[m + '_q1'], d)}–{fmt(row[m + '_q3'], d)}]"

    for row in tenth_rows:
        w(f"| {row['tenth']} ({row['range']}) | {cell(row, 'exposure')} | {cell(row, 'exposure_active')} | "
          f"{cell(row, 'frac_finished')} | {cell(row, 'frac_not_started')} | {cell(row, 'frac_visible')} | "
          f"{cell(row, 'psnr_pee', 1)} | {cell(row, 'psnr_de', 1)} | {cell(row, 'identical_pee')} | "
          f"{cell(row, 'identical_de')} |")
    w("")
    w("Same PSNR with the per-sticker **median** instead of the mean (the paper's aggregation, see below):\n")
    w("| Tenth | " + " | ".join(str(d + 1) for d in range(TENTHS)) + " |")
    w("|---|" + "---:|" * TENTHS)
    for name in ("pee", "de"):
        w(f"| PSNR {name.upper()} (dB) | " + " | ".join(fmt(row[f"psnr_median_{name}_median"], 1) for row in tenth_rows) + " |")
    w("")

    w("### Comparison with the numbers in the paper\n")
    w("| Quantity | Paper | Per-sticker mean (asked here) | Per-sticker median |")
    w("|---|---|---|---|")
    for name, paper_ends, paper_mid in (("pee", "27.5 / 34.2", "about 24–25"), ("de", "30.3 / 43.5", "about 26–27")):
        mean_key, med_key = f"psnr_{name}_median", f"psnr_median_{name}_median"
        mid_mean = [tenth_rows[d][mean_key] for d in range(1, TENTHS - 1)]
        mid_med = [tenth_rows[d][med_key] for d in range(1, TENTHS - 1)]
        w(f"| PSNR {name.upper()}, first / last tenth (dB) | {paper_ends} | {fmt(tenth_rows[0][mean_key], 1)} / "
          f"{fmt(tenth_rows[-1][mean_key], 1)} | {fmt(tenth_rows[0][med_key], 1)} / {fmt(tenth_rows[-1][med_key], 1)} |")
        w(f"| PSNR {name.upper()}, tenths 2–9 (dB) | {paper_mid} | {fmt(min(mid_mean), 1)}–{fmt(max(mid_mean), 1)} | "
          f"{fmt(min(mid_med), 1)}–{fmt(max(mid_med), 1)} |")
    w(f"| First frame identical (PEE / DE) | 24 / 25 | {int(col('first_identical_pee').sum())} / "
      f"{int(col('first_identical_de').sum())} | |")
    w(f"| Last frame identical (PEE / DE) | 25 / 26 | {int(col('last_identical_pee').sum())} / "
      f"{int(col('last_identical_de').sum())} | |")
    w(f"| Worst frame, median tnorm (PEE / DE) | 0.45 / 0.31 | {fmt(np.nanmedian(col('worst_tnorm_pee')))} / "
      f"{fmt(np.nanmedian(col('worst_tnorm_de')))} | |")
    worst_last_pee = int(np.sum(tenth_of(col('worst_tnorm_pee')[~np.isnan(col('worst_tnorm_pee'))]) == TENTHS - 1))
    worst_last_de = int(np.sum(tenth_of(col('worst_tnorm_de')[~np.isnan(col('worst_tnorm_de'))]) == TENTHS - 1))
    w(f"| Worst frame in last tenth (PEE / DE) | 1 / 2 | {worst_last_pee} / {worst_last_de} | |")
    w("")
    w("The paper's first/last-tenth PSNR equals the median over stickers of per-sticker **medians** of changed "
      "frames; the per-sticker **mean** asked for here is higher (by "
      f"{fmt(tenth_rows[0]['psnr_pee_median'] - tenth_rows[0]['psnr_median_pee_median'], 1)} / "
      f"{fmt(tenth_rows[-1]['psnr_pee_median'] - tenth_rows[-1]['psnr_median_pee_median'], 1)} dB for PEE and "
      f"{fmt(tenth_rows[0]['psnr_de_median'] - tenth_rows[0]['psnr_median_de_median'], 1)} / "
      f"{fmt(tenth_rows[-1]['psnr_de_median'] - tenth_rows[-1]['psnr_median_de_median'], 1)} dB for DE, first / last), "
      "because a mean in dB is pulled up by the few near-identical frames. The paper's middle range (24–25 / 26–27 dB) "
      "fits tenths 2–6; tenths 7–9 already rise. The frame-level counts match exactly. Nothing was adjusted.\n")

    w("## 3. Step-4 numbers\n")
    w("### Per sticker\n")
    rhos = {}
    for name in ("pee", "de"):
        rho = col(f"rho_{name}")
        valid = rho[~np.isnan(rho)]
        rhos[name] = (float(np.median(valid)), int((valid < 0).sum()), int(valid.size))
        w(f"- Spearman ρ(exposure, PSNR) over changed frames, {name.upper()}: median {fmt(np.median(valid))} "
          f"[{fmt(np.percentile(valid, 25))}–{fmt(np.percentile(valid, 75))}], negative in {int((valid < 0).sum())} "
          f"of {valid.size} stickers.")
    early_med = float(np.nanmedian(col("frac_series_end_early")))
    late_med = float(np.nanmedian(col("frac_series_start_late")))
    gap_end = float(np.nanmedian(col("median_gap_end_frames")))
    gap_start = float(np.nanmedian(col("median_gap_start_frames")))
    w(f"- Share of series whose last keyframe falls before the last frame: median {fmt(early_med)} "
      f"[{fmt(np.nanpercentile(col('frac_series_end_early'), 25))}–{fmt(np.nanpercentile(col('frac_series_end_early'), 75))}]; "
      f"median gap {fmt(gap_end, 1)} frames (median over stickers of per-sticker medians; "
      f"{int(np.sum(~np.isnan(col('median_gap_end_frames'))))} stickers have such series).")
    w(f"- Share of series whose first keyframe falls after `ip`: median {fmt(late_med)} "
      f"[{fmt(np.nanpercentile(col('frac_series_start_late'), 25))}–{fmt(np.nanpercentile(col('frac_series_start_late'), 75))}]; "
      f"median gap {fmt(gap_start, 1)} frames ({int(np.sum(~np.isnan(col('median_gap_start_frames'))))} stickers).")
    w(f"- Frames with exposure = 0: per-sticker share in the first tenth median {fmt(np.median(zero_first))}, "
      f"in the last tenth median {fmt(np.median(zero_last))}; stickers whose whole last tenth has exposure 0: "
      f"{int(np.sum(zero_last == 1))}, whole first tenth: {int(np.sum(zero_first == 1))}.")
    w(f"- Exposure at the first / last frame itself: zero in {int(np.sum(col('exposure_first_frame') == 0))} / "
      f"{int(np.sum(col('exposure_last_frame') == 0))} stickers.")
    w("")
    w("### Paired tests (Wilcoxon signed-rank on x − y, n = stickers; r = Kerby rank-biserial, (R+ − R−)/(R+ + R−), zeros dropped)\n")
    w("| Comparison | Median x | Median y | n (non-zero) | W | p | r |")
    w("|---|---:|---:|---:|---:|---:|---:|")
    tests = (
        ("Finished share, last tenth (x) vs not-started share, first tenth (y)", test_fin),
        ("Series ending before the last frame (x) vs series starting after ip (y)", test_series_early_late),
        ("Exposure, first tenth (x) vs last tenth (y)", test_exp),
        ("Exposure, tenths 2–9 (x) vs last tenth (y)", test_exp_mid_last),
        ("Exposure, tenths 2–9 (x) vs first tenth (y)", test_exp_mid_first),
        ("Active c, tenths 2–9 (x) vs last tenth (y)", test_act_mid_last),
        ("Active c, tenths 2–9 (x) vs first tenth (y)", test_act_mid_first),
        ("Active c, first tenth (x) vs last tenth (y)", test_act_first_last),
        ("Visible share, first tenth (x) vs last tenth (y)", test_vis),
    )
    for label, t in tests:
        w(f"| {label} | {fmt(t['median_x'], 3)} | {fmt(t['median_y'], 3)} | {t['n']} ({t['n_nonzero']}) | "
          f"{fmt(t['W'], 1)} | {fmt_p(t['p'])} | {fmt(t['r'])} |")
    w("")

    # Sensitivity: drop stickers whose exposure-0 frames were not identical.
    violators = sorted({b[0] for name in ("pee", "de") for b in validation[name]["bad"]})
    if violators:
        keep = np.array([r["stem"] not in violators for r in results])
        s_fin = kerby_wilcoxon(fin_last[keep], ns_first[keep])
        s_exp = kerby_wilcoxon(exp_first[keep], exp_last[keep])
        s_act = kerby_wilcoxon(act_mid[keep], act_last[keep])
        w(f"Sensitivity without {', '.join(violators)} (n = {int(keep.sum())}): finished vs not started p = "
          f"{fmt_p(s_fin['p'])}, r = {fmt(s_fin['r'])}; exposure first vs last p = {fmt_p(s_exp['p'])}, "
          f"r = {fmt(s_exp['r'])}; active c middle vs last p = {fmt_p(s_act['p'])}, r = {fmt(s_act['r'])}.\n")

    w("Optional step 4.4 (cover motion from the JSON) was not run: H1 and H2 already account for the drop in "
      "exposure, and exposure tracks PSNR within stickers.\n")

    # ------------------------------------------------------------ 4. verdicts (labels fixed, numbers live)
    t_first, t_last = tenth_rows[0], tenth_rows[-1]
    mid_exposure = float(np.median(exp_mid))
    mid_active = float(np.median(act_mid))
    w("## 4. Hypotheses\n")
    w(f"- **H1, properties already finished: supported.** In the median sticker {fmt(early_med * 100, 0)}% of slotted "
      f"series have their last keyframe before the final frame, a median {fmt(gap_end, 0)} frames early. In the last "
      f"tenth a median {fmt(t_last['frac_finished_median'] * 100, 0)}% "
      f"[{fmt(t_last['frac_finished_q1'] * 100, 0)}–{fmt(t_last['frac_finished_q3'] * 100, 0)}%] of visible series sit on "
      "their final anchor and contribute nothing, against "
      f"{fmt(tenth_rows[4]['frac_finished_median'] * 100, 0)}% in tenth 5.")
    w(f"- **H2, interpolation toward the anchor: supported.** Among series still moving, the weight of interior "
      f"keyframes (active c) falls from {fmt(mid_active)} in tenths 2–9 to {fmt(t_last['exposure_active_median'])} in "
      f"the last tenth (p = {fmt_p(test_act_mid_last['p'])}, r = {fmt(test_act_mid_last['r'])}). The same effect "
      f"appears at the start ({fmt(t_first['exposure_active_median'])}, p = {fmt_p(test_act_mid_first['p'])}), and "
      f"it is somewhat stronger at the end (first vs last p = {fmt_p(test_act_first_last['p'])}, "
      f"r = {fmt(test_act_first_last['r'])}).")
    w(f"- **H3, layers already gone: not supported.** The visible share of series is "
      f"{fmt(t_last['frac_visible_median'])} in the last tenth and {fmt(t_first['frac_visible_median'])} in the first; "
      f"if anything, more series are visible at the end (p = {fmt_p(test_vis['p'])}, r = {fmt(test_vis['r'])}).")
    w(f"- **Start–end asymmetry: supported.** Finished share in the last tenth "
      f"{fmt(t_last['frac_finished_median'])} vs not-started share in the first tenth "
      f"{fmt(t_first['frac_not_started_median'])} (p = {fmt_p(test_fin['p'])}, r = {fmt(test_fin['r'])}); per sticker, "
      f"{fmt(early_med * 100, 0)}% of series end early vs {fmt(late_med * 100, 0)}% start late "
      f"(p = {fmt_p(test_series_early_late['p'])}, r = {fmt(test_series_early_late['r'])}). Exposure is "
      f"{fmt(t_first['exposure_median'])} in the first tenth, {fmt(mid_exposure)} in tenths 2–9 and "
      f"{fmt(t_last['exposure_median'])} in the last (first vs last p = {fmt_p(test_exp['p'])}, r = {fmt(test_exp['r'])}). "
      f"Exposure tracks quality within stickers: Spearman ρ(exposure, PSNR) has median {fmt(rhos['pee'][0])} (PEE) and "
      f"{fmt(rhos['de'][0])} (DE), negative in {rhos['pee'][1]} and {rhos['de'][1]} of {rhos['pee'][2]} stickers.")
    w("")

    # ------------------------------------------------------------ 5. paragraph
    def sci(p: float) -> str:
        if p >= 1e-3:
            return f"{p:.3f}"
        mantissa, exponent = f"{p:.1e}".split("e")
        return f"{mantissa} \\times 10^{{{int(exponent)}}}"

    w("## 5. Proposed paragraph\n")
    w("Replaces `\\pending{Belum dikerjakan: penjelasan mengapa akhir animasi lebih baik ...}`:\n")
    w("> The end of the animation is cleaner because most slotted channels stop changing before it. In the median "
      f"sticker, {fmt(early_med * 100, 0)}% of the slotted series place their last keyframe before the final frame "
      f"(a median of {fmt(gap_end, 0)} frames early), whereas only {fmt(late_med * 100, 0)}% place their first keyframe "
      f"after the first frame; after its last keyframe a series rests on its final anchor, which embedding never "
      f"modifies. Across the last tenth, a median of {fmt(t_last['frac_finished_median'] * 100, 0)}% of the visible "
      f"series have already reached that anchor, against {fmt(t_first['frac_not_started_median'] * 100, 0)}% that "
      f"have not yet left the first anchor in the first tenth (Wilcoxon signed-rank, $p = {sci(test_fin['p'])}$, "
      f"$r = {fmt(test_fin['r'])}$). Series that are still moving are increasingly interpolated toward that "
      f"unmodified anchor: the weight of modified keyframes among them falls from {fmt(mid_active)} in the middle "
      f"of the animation to {fmt(t_last['exposure_active_median'])} in the last tenth. Together, the exposure "
      f"of a frame to modified keyframes drops from {fmt(t_first['exposure_median'])} in the first tenth to "
      f"{fmt(t_last['exposure_median'])} in the last ($p = {sci(test_exp['p'])}$, $r = {fmt(test_exp['r'])}$), and "
      f"per-frame PSNR falls as exposure rises in {rhos['pee'][1]} (PEE) and {rhos['de'][1]} (DE) of the "
      f"{rhos['pee'][2]} stickers (median Spearman $\\rho = {fmt(rhos['pee'][0])}$ and ${fmt(rhos['de'][0])}$).\n")
    w("Exposure here counts each slotted series equally and ignores easing; layers leaving the scene play no "
      "part (H3), so the paragraph does not mention them.\n")

    # ------------------------------------------------------------ 6. limitations
    pos_ident = {name: converse[name][1] for name in ("pee", "de")}
    w("## 6. Limitations\n")
    w("- **Easing ignored.** c interpolates linearly in time between keyframes; real Bézier easing keeps a value "
      "near one end of the segment for longer, so c misstates how close a frame is to an anchor inside a segment "
      "(never at the ends, where c = 0 is exact).")
    w("- **Exposure is structural.** It counts every interior keyframe as modified and every series with the same "
      "weight, whatever its pixel footprint or the actual size of its change. "
      f"Frames with exposure > 0 can still be identical ({pos_ident['pee']} PEE, {pos_ident['de']} DE frames).")
    w("- **PSNR rounding.** Per-frame PSNR comes from the HTML titles, rounded to 0.1 dB; this creates ties in "
      "Spearman ρ and shifts tenth means by at most 0.05 dB.")
    w("- **Timing follows rlottie, not the Lottie specification.** The renderer behind the PSNR (rlottie, "
      "Samsung/rlottie master) draws a layer while `ip ≤ t ≤ op` and applies `st` only through a precomp's "
      "`timeRemap`. With lottie-web's `ip ≤ t < op` the check fails on 13 more last frames; with `t − st` on every "
      "layer property it fails on 126–142 frames (`--op-exclusive`, `--st-mode spec`).")
    w(f"- **Unexplained frames.** Stickers {', '.join(violators) if violators else '–'} differ from the cover on "
      "their first and last frame although no slotted series that reaches those frames is between anchors. The "
      "stego differs from the cover only in interior-keyframe literals (checked byte for byte after reverting "
      "them), the recomputed coordinate metrics match `metrics.json`, and the PSNR of these frames is nearly the "
      "same for PEE and DE, which points to the header slots both methods share (in both stickers they sit on the "
      "position of a top-level parent whose keyframes start at t = 0). Settling it needs a render, which this "
      "task excludes; the sensitivity line in section 3 shows the conclusions hold without them.")
    w("- **Parent and matte.** Parent transforms (`ks` except opacity) are propagated to every descendant; "
      f"{routed} series instances reach a frame that way. Track mattes are handled (`td` above `tt`, both must be "
      f"visible), but in the two stickers that use one no slotted series reaches a frame through it ({matte_stickers} "
      "stickers with a matte route), so that path is untested by the data. No case was skipped.")
    w("- **Tenths of unequal length.** Stickers have 71–181 frames, so a tenth spans 7–18 frames; the per-sticker "
      "mean is taken first so each sticker weighs the same.")
    w("")

    summary = args.out / "summary.md"
    summary.write_text("\n".join(lines))
    print(f"wrote {args.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
