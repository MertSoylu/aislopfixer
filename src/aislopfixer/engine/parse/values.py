"""Shipped values, and the CSS property → axis map.

Both dialects meet here. ``padding: 5rem 0`` and ``py-20`` must land on the same
``(padding-y, 20, DEFAULT)``, or a project scores a decision per value merely
for writing CSS instead of utilities. Only *exact* matches convert:
``max-width: 1200px`` is not ``7xl`` (1280px) and stays authored.

``STOCK_HEX`` is deliberately partial: a miss under-credits the framework, a
wrong entry would accuse a project of using a value it never used.
"""

from __future__ import annotations

import re

from ..model import Axis

FONT_SIZE = frozenset("xs sm base lg xl 2xl 3xl 4xl 5xl 6xl 7xl 8xl 9xl".split())

STOCK_HEX: dict[str, str] = {}


def _ramp(family: str, shades: str) -> None:
    for pair in shades.split():
        shade, hexval = pair.split("=")
        STOCK_HEX[hexval] = f"{family}-{shade}"


_ramp("slate", "50=#f8fafc 100=#f1f5f9 200=#e2e8f0 300=#cbd5e1 400=#94a3b8 500=#64748b "
      "600=#475569 700=#334155 800=#1e293b 900=#0f172a 950=#020617")
_ramp("gray", "50=#f9fafb 100=#f3f4f6 200=#e5e7eb 300=#d1d5db 400=#9ca3af 500=#6b7280 "
      "600=#4b5563 700=#374151 800=#1f2937 900=#111827 950=#030712")
_ramp("zinc", "50=#fafafa 100=#f4f4f5 200=#e4e4e7 300=#d4d4d8 400=#a1a1aa 500=#71717a "
      "600=#52525b 700=#3f3f46 800=#27272a 900=#18181b 950=#09090b")
_ramp("neutral", "100=#f5f5f5 200=#e5e5e5 300=#d4d4d4 400=#a3a3a3 500=#737373 "
      "600=#525252 700=#404040 800=#262626 900=#171717 950=#0a0a0a")
_ramp("stone", "50=#fafaf9 100=#f5f5f4 200=#e7e5e4 300=#d6d3d1 400=#a8a29e 500=#78716c "
      "600=#57534e 700=#44403c 800=#292524 900=#1c1917 950=#0c0a09")
_ramp("blue", "50=#eff6ff 100=#dbeafe 200=#bfdbfe 300=#93c5fd 400=#60a5fa 500=#3b82f6 "
      "600=#2563eb 700=#1d4ed8 800=#1e40af 900=#1e3a8a")
_ramp("indigo", "50=#eef2ff 100=#e0e7ff 200=#c7d2fe 300=#a5b4fc 400=#818cf8 500=#6366f1 "
      "600=#4f46e5 700=#4338ca 800=#3730a3 900=#312e81")
_ramp("violet", "400=#a78bfa 500=#8b5cf6 600=#7c3aed 700=#6d28d9")
_ramp("purple", "400=#c084fc 500=#a855f7 600=#9333ea 700=#7e22ce")
_ramp("sky", "400=#38bdf8 500=#0ea5e9 600=#0284c7")
_ramp("cyan", "500=#06b6d4 600=#0891b2")
_ramp("teal", "500=#14b8a6 600=#0d9488")
_ramp("emerald", "500=#10b981 600=#059669")
_ramp("green", "500=#22c55e 600=#16a34a")
_ramp("lime", "500=#84cc16")
_ramp("yellow", "400=#facc15 500=#eab308")
_ramp("amber", "400=#fbbf24 500=#f59e0b 600=#d97706")
_ramp("orange", "500=#f97316 600=#ea580c")
_ramp("red", "50=#fef2f2 100=#fee2e2 400=#f87171 500=#ef4444 600=#dc2626 700=#b91c1c")
_ramp("pink", "500=#ec4899 600=#db2777")
_ramp("rose", "500=#f43f5e 600=#e11d48")
_ramp("fuchsia", "500=#d946ef")
STOCK_HEX.update({"#ffffff": "white", "#fff": "white", "#000000": "black", "#000": "black"})
# Tailwind 1.x shipped a different gray, and starter configs still paste it in.
for _shade, _hex in zip(("100", "200", "300", "400", "500", "600", "700", "800", "900"),
                        ("#f7fafc", "#edf2f7", "#e2e8f0", "#cbd5e0", "#a0aec0", "#718096",
                         "#4a5568", "#2d3748", "#1a202c")):
    STOCK_HEX.setdefault(_hex, f"gray-{_shade}")


def stock_hex(value: str) -> bool:
    """A colour the framework itself ships, under whatever name."""
    v = value.strip().lower()
    if re.fullmatch(r"#[0-9a-f]{3}", v):
        v = "#" + "".join(c * 2 for c in v[1:])
    return v in STOCK_HEX

# CSS property → (axis, normalized prop).
PROPS: dict[str, tuple[Axis, str]] = {
    "padding-top": (Axis.SPACE, "padding-top"), "padding-right": (Axis.SPACE, "padding-right"),
    "padding-bottom": (Axis.SPACE, "padding-bottom"), "padding-left": (Axis.SPACE, "padding-left"),
    "padding-block": (Axis.SPACE, "padding-y"), "padding-inline": (Axis.SPACE, "padding-x"),
    "margin-top": (Axis.SPACE, "margin-top"), "margin-right": (Axis.SPACE, "margin-right"),
    "margin-bottom": (Axis.SPACE, "margin-bottom"), "margin-left": (Axis.SPACE, "margin-left"),
    "margin-block": (Axis.SPACE, "margin-y"), "margin-inline": (Axis.SPACE, "margin-x"),
    "gap": (Axis.SPACE, "gap"), "row-gap": (Axis.SPACE, "gap-y"), "column-gap": (Axis.SPACE, "gap-x"),
    "font-size": (Axis.TYPE, "font-size"), "font-weight": (Axis.TYPE, "font-weight"),
    "font-family": (Axis.TYPE, "font-family"), "line-height": (Axis.TYPE, "line-height"),
    "letter-spacing": (Axis.TYPE, "letter-spacing"), "text-transform": (Axis.TYPE, "text-transform"),
    "font-variant-numeric": (Axis.TYPE, "font-variant-numeric"),
    "font-feature-settings": (Axis.TYPE, "font-features"), "text-wrap": (Axis.TYPE, "text-wrap"),
    "font-style": (Axis.TYPE, "font-style"),
    "color": (Axis.COLOR, "color"), "background-color": (Axis.COLOR, "background"),
    "border-color": (Axis.COLOR, "border-color"), "outline-color": (Axis.COLOR, "outline-color"),
    "fill": (Axis.COLOR, "fill"), "stroke": (Axis.COLOR, "stroke"),
    "accent-color": (Axis.COLOR, "accent-color"), "caret-color": (Axis.COLOR, "caret-color"),
    "text-decoration-color": (Axis.COLOR, "decoration-color"),
    "border-radius": (Axis.SHAPE, "radius"), "border-width": (Axis.SHAPE, "border"),
    "border-style": (Axis.SHAPE, "border-style"), "border-top": (Axis.SHAPE, "border-t"),
    "border-bottom": (Axis.SHAPE, "border-b"), "border-left": (Axis.SHAPE, "border-l"),
    "border-right": (Axis.SHAPE, "border-r"), "border-block": (Axis.SHAPE, "border-y"),
    "border-inline": (Axis.SHAPE, "border-x"), "outline-width": (Axis.SHAPE, "outline-width"),
    "outline-offset": (Axis.SHAPE, "outline-offset"),
    "box-shadow": (Axis.MATERIAL, "shadow"), "opacity": (Axis.MATERIAL, "opacity"),
    "filter": (Axis.MATERIAL, "filter"), "backdrop-filter": (Axis.MATERIAL, "backdrop-filter"),
    "mix-blend-mode": (Axis.MATERIAL, "mix-blend"), "background-image": (Axis.MATERIAL, "background-image"),
    "display": (Axis.LAYOUT, "display"), "position": (Axis.LAYOUT, "position"),
    "grid-template-columns": (Axis.LAYOUT, "grid-cols"), "grid-template-rows": (Axis.LAYOUT, "grid-rows"),
    "grid-column": (Axis.LAYOUT, "col-span"), "flex-direction": (Axis.LAYOUT, "flex-direction"),
    "flex-wrap": (Axis.LAYOUT, "flex-wrap"), "align-items": (Axis.LAYOUT, "align-items"),
    "justify-content": (Axis.LAYOUT, "justify-content"), "align-self": (Axis.LAYOUT, "align-self"),
    "place-items": (Axis.LAYOUT, "place"), "text-align": (Axis.LAYOUT, "text-align"),
    "width": (Axis.LAYOUT, "width"), "max-width": (Axis.LAYOUT, "max-width"),
    "min-width": (Axis.LAYOUT, "min-width"), "height": (Axis.LAYOUT, "height"),
    "min-height": (Axis.LAYOUT, "min-height"), "aspect-ratio": (Axis.LAYOUT, "aspect"),
    "z-index": (Axis.LAYOUT, "z-index"), "overflow": (Axis.LAYOUT, "overflow"),
    "columns": (Axis.LAYOUT, "columns"),
    "transition": (Axis.MOTION, "transition"), "transition-property": (Axis.MOTION, "transition"),
    "transition-duration": (Axis.MOTION, "duration"),
    "transition-timing-function": (Axis.MOTION, "easing"), "transition-delay": (Axis.MOTION, "delay"),
    "animation": (Axis.MOTION, "animation"), "animation-duration": (Axis.MOTION, "duration"),
    "animation-timing-function": (Axis.MOTION, "easing"),
    "transform": (Axis.MOTION, "transform"), "will-change": (Axis.MOTION, "will-change"),
}

_LEN = re.compile(r"^(-?\d*\.?\d+)(px|rem|em|%|ms|s)?$")
_FONT_SIZE_PX = {12: "xs", 14: "sm", 16: "base", 18: "lg", 20: "xl", 24: "2xl", 30: "3xl",
                 36: "4xl", 48: "5xl", 60: "6xl", 72: "7xl", 96: "8xl", 128: "9xl"}
_RADIUS_PX = {0: "none", 2: "xs", 4: "sm", 6: "md", 8: "lg", 12: "xl", 16: "2xl", 24: "3xl"}
_BORDER_PX = {0: "0", 1: "", 2: "2", 4: "4", 8: "8"}
_MAX_WIDTH_PX = {320: "xs", 384: "sm", 448: "md", 512: "lg", 576: "xl", 672: "2xl", 768: "3xl",
                 896: "4xl", 1024: "5xl", 1152: "6xl", 1280: "7xl"}
_WEIGHT = {"100": "thin", "200": "extralight", "300": "light", "400": "normal", "500": "medium",
           "600": "semibold", "700": "bold", "800": "extrabold", "900": "black",
           "normal": "normal", "bold": "bold"}
_LEADING = {"1": "none", "1.25": "tight", "1.375": "snug", "1.5": "normal", "1.625": "relaxed",
            "2": "loose"}
_TRACKING = {"-0.05em": "tighter", "-0.025em": "tight", "0": "normal", "0em": "normal",
             "0.025em": "wide", "0.05em": "wider", "0.1em": "widest"}
_DURATIONS = frozenset({0, 75, 100, 150, 200, 300, 500, 700, 1000})
_SPACING_KEYS = frozenset("0 0.5 1 1.5 2 2.5 3 3.5 4 5 6 7 8 9 10 11 12 14 16 20 24 28 32 36 "
                          "40 44 48 52 56 60 64 72 80 96".split())
SPACING_PROPS = frozenset(
    "padding padding-x padding-y padding-top padding-right padding-bottom padding-left "
    "margin margin-x margin-y margin-top margin-right margin-bottom margin-left gap gap-x gap-y "
    "space-x space-y".split())
_ALIGN = {"left": "text-left", "center": "text-center", "right": "text-right",
          "justify": "text-justify", "start": "text-start", "end": "text-end"}
_SIZE_WORD = {"100vw": "screen", "100vh": "screen", "100%": "full", "auto": "auto",
              "fit-content": "fit", "min-content": "min", "max-content": "max"}
_TRACKS = re.compile(r"^repeat\(\s*(\d{1,2})\s*,\s*(?:minmax\([^)]*\)|[^,)]+)\)$")
_KEYWORD_PROPS = frozenset(
    "display position flex-direction flex-wrap justify-content align-items align-self "
    "text-transform font-style overflow border-style transition easing will-change "
    "place".split())
_KEYWORD = re.compile(r"^[a-z]+(?:-[a-z]+)*$")
_EASE = {"ease": "ease", "linear": "linear", "ease-in": "in", "ease-out": "out", "ease-in-out": "in-out",
         "cubic-bezier(0.4,0,0.2,1)": "in-out", "cubic-bezier(0.4,0,1,1)": "in",
         "cubic-bezier(0,0,0.2,1)": "out"}


def px(value: str) -> float | None:
    m = _LEN.match(value.strip())
    if m is None:
        return None
    n, unit = float(m.group(1)), m.group(2) or ""
    if unit in ("px", ""):
        return n
    if unit in ("rem", "em"):
        return n * 16.0
    return None


def ms(value: str) -> float | None:
    m = _LEN.match(value.strip())
    if m is None:
        return None
    n, unit = float(m.group(1)), m.group(2) or ""
    return n if unit == "ms" else n * 1000.0 if unit == "s" else None


def _spacing_key(p: float) -> str | None:
    if p == 1:
        return "px"
    step = p / 4.0
    if abs(step - round(step, 1)) > 1e-6:
        return None
    key = f"{step:g}"
    return key if key in _SPACING_KEYS else None


def _int_key(table: dict, value: str) -> str | None:
    p = px(value)
    if p is None or p != int(p):
        return None
    return table.get(int(p))


def stock_key(axis: Axis, prop: str, value: str) -> str | None:
    """The Tailwind key a raw CSS value equals exactly, or ``None``."""
    low = value.strip().lower()
    if prop in SPACING_PROPS:
        if low == "auto":
            return "auto"
        p = px(low)
        return None if p is None or p < 0 else _spacing_key(p)
    if prop == "font-size":
        return _int_key(_FONT_SIZE_PX, low)
    if prop == "font-weight":
        return _WEIGHT.get(low)
    if prop == "line-height":
        return _LEADING.get(low)
    if prop == "letter-spacing":
        return _TRACKING.get(low)
    if prop.startswith("radius"):
        if low in ("9999px", "50%", "calc(infinity * 1px)"):
            return "full"
        return _int_key(_RADIUS_PX, low)
    if prop.startswith("border") and prop not in ("border-style", "border-color"):
        first = low.split()[0] if low.split() else low
        return _int_key(_BORDER_PX, first)
    if prop == "max-width":
        return _int_key(_MAX_WIDTH_PX, low)
    if prop in ("duration", "delay"):
        m = ms(low)
        return f"{int(m)}" if m is not None and m in _DURATIONS else None
    if prop == "easing":
        return _EASE.get(low.replace(" ", ""))
    if prop in ("width", "height", "min-height", "max-height", "min-width"):
        return _SIZE_WORD.get(low)
    if prop == "text-align":
        return _ALIGN.get(low)
    if prop in _KEYWORD_PROPS and _KEYWORD.match(low):
        return low
    if axis is Axis.COLOR:
        return STOCK_HEX.get(low)
    if prop == "grid-cols":
        m = _TRACKS.match(low)
        if m is not None:
            return m.group(1)
        tracks = low.split()
        if 1 < len(tracks) <= 12 and len(set(tracks)) == 1:
            return str(len(tracks))
    return None
