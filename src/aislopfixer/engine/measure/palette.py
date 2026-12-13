"""Colour: the shipped palette, the accent every model reaches for, contrast.

Provenance is not repetition: using the shipped ramp already costs a project on
decision density, so it is not counted again here. Repetition on the colour
axis means *hue collapse* — one hue doing every job.

Contrast is checked only where both colours are known exactly — stock shades
through their published values, authored hexes as written — and only when a
background is declared somewhere above the text. An unverifiable
accessibility claim is worse than none.
"""

from __future__ import annotations

import colorsys
import re
from collections import Counter

from ..model import Axis, Finding, Origin
from ..parse.tailwind import COLOR_FAMILIES, stock_color
from ..parse.values import STOCK_HEX
from ..render import Node
from . import Context, Result, sample

NEUTRALS = frozenset({"slate", "gray", "zinc", "neutral", "stone"})
MODEL_ACCENTS = frozenset({"blue", "indigo", "violet", "purple"})
_HEX_OF = {v: k for k, v in STOCK_HEX.items() if len(k) == 7}
_HEX = re.compile(r"#[0-9a-fA-F]{6}\b|#[0-9a-fA-F]{3}\b")
_COLOR_PROPS = frozenset({"color", "background", "border-color", "gradient-from", "gradient-to",
                          "gradient-via", "ring-color", "fill", "stroke", "divide-color"})
_IGNORE = frozenset({"transparent", "current", "inherit", "currentcolor", "none", "initial"})


def family(value: str) -> str:
    base = value.split("/", 1)[0]
    if base in ("white", "black"):
        return base
    fam, _, shade = base.rpartition("-")
    return fam if fam in COLOR_FAMILIES else ""


def hex_of(value: str) -> str | None:
    base = value.split("/", 1)[0]
    if "/" in value:
        return None                   # translucent: depends on what is behind it
    if base in _HEX_OF:
        return _HEX_OF[base]
    m = _HEX.fullmatch(base.strip("[]"))
    if m:
        h = m.group().lower()
        return "#" + "".join(c * 2 for c in h[1:]) if len(h) == 4 else h
    return None


def luminance(hexval: str) -> float:
    rgb = [int(hexval[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    lin = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in rgb]
    return 0.2126 * lin[0] + 0.7152 * lin[1] + 0.0722 * lin[2]


def contrast(a: str, b: str) -> float:
    la, lb = luminance(a), luminance(b)
    hi, lo = max(la, lb), min(la, lb)
    return (hi + 0.05) / (lo + 0.05)


def hue_of(hexval: str) -> tuple[float, float, float]:
    r, g, b = (int(hexval[i:i + 2], 16) / 255 for i in (1, 3, 5))
    h, lightness, s = colorsys.rgb_to_hls(r, g, b)
    return h * 360, s, lightness


def authored_palette(ctx: Context) -> list[str]:
    seen: Counter = Counter()
    for d in ctx.decls:
        if d.axis is not Axis.COLOR or d.origin is Origin.DEFAULT:
            continue
        for m in _HEX.finditer(d.value):
            seen[hex_of(m.group()) or m.group().lower()] += 1
    for name, value in ctx.project.custom_props.items():
        for m in _HEX.finditer(value):
            seen[hex_of(m.group()) or m.group().lower()] += 1
    if ctx.project.theme:
        for value in ctx.project.theme.values.get("colors", {}).values():
            for m in _HEX.finditer(value):
                seen[hex_of(m.group()) or m.group().lower()] += 1
    # The tool's own token file is not the project's colour.
    own = {hex_of(v) or v for v in ctx.project.system_values}
    return [h for h, _ in seen.most_common(24) if h not in own]


def measure(ctx: Context) -> Result:
    res = Result()
    colors = [d for d in ctx.decls if d.axis is Axis.COLOR and d.prop in _COLOR_PROPS
              and d.value.split("/")[0].lower() not in _IGNORE]
    if not colors:
        return res
    stock = [d for d in colors if d.origin is Origin.DEFAULT and stock_color(d.value)]
    share = len(stock) / len(colors)
    if len(colors) >= 8 and share >= 0.7:
        fams = Counter(family(d.value) for d in stock if family(d.value))
        res.findings.append(Finding(
            id="color.stock_palette", axis=Axis.COLOR, severity=round(share, 3),
            stat=f"{share * 100:.0f}%",
            params={"share": f"{share * 100:.0f}", "families": ", ".join(f for f, _ in fams.most_common(4)),
                    "count": len(stock), "total": len(colors)},
            evidence=sample((n for n in ctx.nodes() if any(
                d.axis is Axis.COLOR and d.origin is Origin.DEFAULT for d in n.decls)),
                extra=lambda n: " ".join(d.raw for d in n.decls if d.axis is Axis.COLOR)[:90]),
            fixable=True))

    # Hue collapse is about what the page *shows*, so it counts rendered uses:
    # a styled `Button` written once and rendered six times is six indigo areas.
    used = [d for n in ctx.nodes() for d in n.decls
            if d.axis is Axis.COLOR and d.prop in _COLOR_PROPS] or colors
    chroma = Counter(family(d.value) for d in used if d.origin is Origin.DEFAULT
                     and family(d.value) not in NEUTRALS | {"white", "black", ""})
    for d in used:
        if d.origin is Origin.DEFAULT:
            continue
        h = hex_of(d.value)
        if h:
            hue, sat, light = hue_of(h)
            if sat > 0.25 and 0.15 < light < 0.85:
                chroma[f"hue{int(hue // 30)}"] += 1
    if chroma:
        top, count = chroma.most_common(1)[0]
        total = sum(chroma.values())
        top_share = count / total
        res.repetition[Axis.COLOR] = 100.0 * top_share * min(1.0, total / 4.0)
        if top in MODEL_ACCENTS and top_share >= 0.5 and count >= 3:
            res.findings.append(Finding(
                id="color.default_accent", axis=Axis.COLOR, severity=round(min(1.0, 0.4 + top_share * 0.5), 3),
                stat=f"{top} ×{count}", params={"family": top, "count": count,
                                                "share": f"{top_share * 100:.0f}"},
                evidence=sample((n for n in ctx.nodes() if any(family(d.value) == top for d in n.decls
                                                                if d.axis is Axis.COLOR)),
                                extra=lambda n: " ".join(d.raw for d in n.decls if family(d.value) == top)[:90]),
                fixable=True))
    else:
        res.repetition[Axis.COLOR] = 0.0

    low = _low_contrast(ctx)
    if len(low) >= 2:
        worst = min(r for _, r in low)
        res.findings.append(Finding(
            id="color.low_contrast", axis=Axis.COLOR, severity=0.6,
            stat=f"{len(low)}× · {worst:.1f}:1", params={"count": len(low), "worst": f"{worst:.2f}"},
            evidence=sample((n for n, _ in low), extra=lambda n: " ".join(
                d.raw for d in n.decls if d.prop == "color")[:90])))
    return res


def _low_contrast(ctx: Context) -> list[tuple[Node, float]]:
    out: list[tuple[Node, float]] = []
    seen: set[tuple[str, int]] = set()
    for page in ctx.pages:
        stack: list[tuple[Node, str | None]] = [(r, None) for r in page.roots]
        while stack:
            n, bg = stack.pop()
            for d in n.decls:
                if d.prop == "background" and not d.variant:
                    bg = hex_of(d.value) if (d.origin is Origin.DEFAULT or d.value.startswith("[#")) else None
            fg = next((hex_of(d.value) for d in n.decls if d.prop == "color" and not d.variant), None)
            if fg and bg and n.text and len(n.text.strip()) >= 3:
                size = n.value("font-size") or ""
                large = size in ("xl", "2xl", "3xl", "4xl", "5xl", "6xl", "7xl", "8xl", "9xl")
                ratio = contrast(fg, bg)
                key = (n.doc.path if n.doc else "", n.idx)
                if ratio < (3.0 if large else 4.5) and key not in seen:
                    seen.add(key)
                    out.append((n, ratio))
            stack.extend((c, bg) for c in n.children)
    return out
