"""Tailwind utility class → :class:`Decl`.

The question this module answers is "did anyone choose this value?". ``py-20``
and ``py-[4.5rem]`` set the same property; only the second needed someone to
look at the screen. A key in Tailwind's shipped scale is ``DEFAULT``; an escape
hatch is ``ARBITRARY`` unless it lands exactly on a shipped step (``py-[5rem]``
*is* ``py-20``); a name the framework does not ship is a project ``TOKEN``.

Unknown utilities decode to ``None``. A wrong axis moves a score for a reason
nobody can verify; a missing one only under-reports.
"""

from __future__ import annotations

import re
from dataclasses import replace
from functools import lru_cache

from ..model import Axis, Decl, Origin
from .theme import Theme
from .values import FONT_SIZE, STOCK_HEX, stock_key  # noqa: F401  (re-exported)

SPACING = frozenset(
    "0 px 0.5 1 1.5 2 2.5 3 3.5 4 5 6 7 8 9 10 11 12 14 16 20 24 28 32 36 40 "
    "44 48 52 56 60 64 72 80 96 auto".split())
SIZE_WORDS = frozenset("auto full screen min max fit svh lvh dvh svw lvw dvw px prose none".split())
FRACTION = re.compile(r"^\d{1,2}/\d{1,2}$")
FONT_WEIGHT = frozenset("thin extralight light normal medium semibold bold extrabold black".split())
FONT_FAMILY = frozenset("sans serif mono".split())
LEADING = frozenset("none tight snug normal relaxed loose 3 4 5 6 7 8 9 10".split())
TRACKING = frozenset("tighter tight normal wide wider widest".split())
RADIUS = frozenset(["", "none", "xs", "sm", "md", "lg", "xl", "2xl", "3xl", "4xl", "full"])
SHADOW = frozenset(["", "2xs", "xs", "sm", "md", "lg", "xl", "2xl", "inner", "none"])
BLUR = frozenset(["", "none", "xs", "sm", "md", "lg", "xl", "2xl", "3xl"])
BORDER_WIDTH = frozenset(["", "0", "2", "4", "8"])
MAX_WIDTH = frozenset(
    "0 none 3xs 2xs xs sm md lg xl 2xl 3xl 4xl 5xl 6xl 7xl full min max fit prose "
    "screen screen-sm screen-md screen-lg screen-xl screen-2xl".split())
DURATION = frozenset("0 75 100 150 200 300 500 700 1000".split())
EASING = frozenset("linear in out in-out initial".split())
OPACITY = frozenset(str(v) for v in range(0, 101, 5))
GRID_COUNT = frozenset([str(v) for v in range(1, 13)] + ["none", "subgrid"])
Z_INDEX = frozenset("0 10 20 30 40 50 auto".split())
ANIMATION = frozenset("none spin ping pulse bounce".split())
SCALE_PCT = frozenset("0 50 75 90 95 100 105 110 125 150".split())
ROTATE = frozenset("0 1 2 3 6 12 45 90 180".split())
COLOR_FAMILIES = frozenset(
    "slate gray zinc neutral stone red orange amber yellow lime green emerald teal "
    "cyan sky blue indigo violet purple fuchsia pink rose".split())
COLOR_WORDS = frozenset("white black transparent current inherit".split())
_SHADE = re.compile(r"^(?:50|950|[1-9]00)$")
_ARB = re.compile(r"^\[(.*)\]$", re.S)
_VAR = re.compile(r"^\((?:[a-z-]+:)?--[\w-]+\)$")
_LENGTH = re.compile(r"^-?\d*\.?\d+(?:px|rem|em|%|vh|vw|ch|ex|pt|svh|dvh|lvh)?$")
_ANY = None     # "no scale: shipped keywords are defaults, anything else authored"

# Utilities whose whole name is the value.
STATIC: dict[str, tuple[Axis, str, str]] = {}


def _static(axis: Axis, prop: str, names: str) -> None:
    for name in names.split():
        STATIC[name] = (axis, prop, name)


_static(Axis.LAYOUT, "display", "block inline-block inline flex inline-flex grid inline-grid "
        "table inline-table flow-root contents hidden list-item")
_static(Axis.LAYOUT, "position", "static fixed absolute relative sticky")
_static(Axis.LAYOUT, "text-align", "text-left text-center text-right text-justify text-start text-end")
_static(Axis.LAYOUT, "float", "float-right float-left float-none clear-both")
_static(Axis.LAYOUT, "container", "container")
_static(Axis.LAYOUT, "isolation", "isolate")
_static(Axis.LAYOUT, "border-collapse", "border-collapse border-separate")
_static(Axis.LAYOUT, "flex-direction", "flex-row flex-row-reverse flex-col flex-col-reverse")
_static(Axis.LAYOUT, "flex-wrap", "flex-wrap flex-wrap-reverse flex-nowrap")
_static(Axis.LAYOUT, "grid-flow", "grid-flow-row grid-flow-col grid-flow-dense")
_static(Axis.TYPE, "font-style", "italic not-italic")
_static(Axis.TYPE, "text-transform", "uppercase lowercase capitalize normal-case")
_static(Axis.TYPE, "text-decoration", "underline overline line-through no-underline")
_static(Axis.TYPE, "text-overflow", "truncate text-ellipsis text-clip")
_static(Axis.TYPE, "text-wrap", "text-wrap text-nowrap text-balance text-pretty")
_static(Axis.TYPE, "font-smoothing", "antialiased subpixel-antialiased")
_static(Axis.TYPE, "font-variant-numeric", "ordinal slashed-zero lining-nums oldstyle-nums "
        "proportional-nums tabular-nums diagonal-fractions stacked-fractions")
_static(Axis.MATERIAL, "background-clip", "bg-clip-text bg-clip-border bg-clip-padding bg-clip-content")
_static(Axis.MATERIAL, "background-size", "bg-cover bg-contain bg-auto")
_static(Axis.MATERIAL, "background-repeat", "bg-repeat bg-no-repeat bg-repeat-x bg-repeat-y")
_static(Axis.MATERIAL, "background-attachment", "bg-fixed bg-local bg-scroll")
_static(Axis.SHAPE, "border-style", "border-solid border-dashed border-dotted border-double "
        "border-hidden border-none")
_static(Axis.SHAPE, "outline-style", "outline-none outline-dashed outline-dotted outline-double")
_static(Axis.MOTION, "transform", "transform transform-gpu transform-none")
_static(Axis.MOTION, "transition", "transition transition-all transition-none transition-colors "
        "transition-opacity transition-shadow transition-transform")

# (prefix, axis, prop, scale) — the longest matching prefix wins.
_PREFIXES: list[tuple[str, Axis, str, frozenset | None]] = [
    ("p-", Axis.SPACE, "padding", SPACING), ("px-", Axis.SPACE, "padding-x", SPACING),
    ("py-", Axis.SPACE, "padding-y", SPACING), ("pt-", Axis.SPACE, "padding-top", SPACING),
    ("pr-", Axis.SPACE, "padding-right", SPACING), ("pb-", Axis.SPACE, "padding-bottom", SPACING),
    ("pl-", Axis.SPACE, "padding-left", SPACING), ("ps-", Axis.SPACE, "padding-start", SPACING),
    ("pe-", Axis.SPACE, "padding-end", SPACING), ("m-", Axis.SPACE, "margin", SPACING),
    ("mx-", Axis.SPACE, "margin-x", SPACING), ("my-", Axis.SPACE, "margin-y", SPACING),
    ("mt-", Axis.SPACE, "margin-top", SPACING), ("mr-", Axis.SPACE, "margin-right", SPACING),
    ("mb-", Axis.SPACE, "margin-bottom", SPACING), ("ml-", Axis.SPACE, "margin-left", SPACING),
    ("gap-x-", Axis.SPACE, "gap-x", SPACING), ("gap-y-", Axis.SPACE, "gap-y", SPACING),
    ("gap-", Axis.SPACE, "gap", SPACING), ("space-x-", Axis.SPACE, "space-x", SPACING),
    ("space-y-", Axis.SPACE, "space-y", SPACING),
    ("leading-", Axis.TYPE, "line-height", LEADING),
    ("tracking-", Axis.TYPE, "letter-spacing", TRACKING),
    ("line-clamp-", Axis.TYPE, "line-clamp", _ANY), ("indent-", Axis.TYPE, "text-indent", SPACING),
    ("underline-offset-", Axis.TYPE, "underline-offset", _ANY),
    ("rounded-", Axis.SHAPE, "radius", RADIUS), ("border-", Axis.SHAPE, "border", BORDER_WIDTH),
    ("divide-x-", Axis.SHAPE, "divide-x", BORDER_WIDTH),
    ("divide-y-", Axis.SHAPE, "divide-y", BORDER_WIDTH),
    ("outline-offset-", Axis.SHAPE, "outline-offset", _ANY),
    ("outline-", Axis.SHAPE, "outline-width", BORDER_WIDTH),
    ("ring-offset-", Axis.SHAPE, "ring-offset", _ANY), ("ring-", Axis.SHAPE, "ring", BORDER_WIDTH),
    ("shadow-", Axis.MATERIAL, "shadow", SHADOW), ("drop-shadow-", Axis.MATERIAL, "drop-shadow", SHADOW),
    ("opacity-", Axis.MATERIAL, "opacity", OPACITY),
    ("backdrop-blur-", Axis.MATERIAL, "backdrop-blur", BLUR),
    ("blur-", Axis.MATERIAL, "blur", BLUR),
    ("mix-blend-", Axis.MATERIAL, "mix-blend", _ANY),
    ("bg-gradient-", Axis.MATERIAL, "gradient", _ANY), ("bg-linear-", Axis.MATERIAL, "gradient", _ANY),
    ("bg-radial", Axis.MATERIAL, "gradient", _ANY), ("bg-conic", Axis.MATERIAL, "gradient", _ANY),
    ("duration-", Axis.MOTION, "duration", DURATION), ("delay-", Axis.MOTION, "delay", DURATION),
    ("ease-", Axis.MOTION, "easing", EASING), ("animate-", Axis.MOTION, "animation", ANIMATION),
    ("scale-", Axis.MOTION, "scale", SCALE_PCT), ("rotate-", Axis.MOTION, "rotate", ROTATE),
    ("translate-x-", Axis.MOTION, "translate-x", SPACING),
    ("translate-y-", Axis.MOTION, "translate-y", SPACING),
    ("grid-cols-", Axis.LAYOUT, "grid-cols", GRID_COUNT),
    ("grid-rows-", Axis.LAYOUT, "grid-rows", GRID_COUNT),
    ("col-span-", Axis.LAYOUT, "col-span", GRID_COUNT),
    ("row-span-", Axis.LAYOUT, "row-span", GRID_COUNT),
    ("col-start-", Axis.LAYOUT, "col-start", GRID_COUNT),
    ("col-end-", Axis.LAYOUT, "col-end", GRID_COUNT),
    ("items-", Axis.LAYOUT, "align-items", _ANY), ("justify-items-", Axis.LAYOUT, "justify-items", _ANY),
    ("justify-self-", Axis.LAYOUT, "justify-self", _ANY),
    ("justify-", Axis.LAYOUT, "justify-content", _ANY), ("content-", Axis.LAYOUT, "align-content", _ANY),
    ("self-", Axis.LAYOUT, "align-self", _ANY), ("place-", Axis.LAYOUT, "place", _ANY),
    ("order-", Axis.LAYOUT, "order", _ANY), ("basis-", Axis.LAYOUT, "flex-basis", SPACING),
    ("grow-", Axis.LAYOUT, "flex-grow", frozenset(["0", "1"])),
    ("shrink-", Axis.LAYOUT, "flex-shrink", frozenset(["0", "1"])),
    ("flex-", Axis.LAYOUT, "flex", _ANY),
    ("max-w-", Axis.LAYOUT, "max-width", MAX_WIDTH),
    ("max-h-", Axis.LAYOUT, "max-height", SPACING | SIZE_WORDS),
    ("min-w-", Axis.LAYOUT, "min-width", SPACING | SIZE_WORDS),
    ("min-h-", Axis.LAYOUT, "min-height", SPACING | SIZE_WORDS),
    ("w-", Axis.LAYOUT, "width", SPACING | SIZE_WORDS), ("h-", Axis.LAYOUT, "height", SPACING | SIZE_WORDS),
    ("size-", Axis.LAYOUT, "size", SPACING | SIZE_WORDS),
    ("aspect-", Axis.LAYOUT, "aspect", _ANY), ("columns-", Axis.LAYOUT, "columns", _ANY),
    ("overflow-", Axis.LAYOUT, "overflow", _ANY), ("object-", Axis.LAYOUT, "object", _ANY),
    ("inset-", Axis.LAYOUT, "inset", SPACING), ("top-", Axis.LAYOUT, "top", SPACING),
    ("right-", Axis.LAYOUT, "right", SPACING), ("bottom-", Axis.LAYOUT, "bottom", SPACING),
    ("left-", Axis.LAYOUT, "left", SPACING), ("z-", Axis.LAYOUT, "z-index", Z_INDEX),
]
# Side and corner selectors are part of the utility *name*: `rounded-t-lg` has
# the value `lg`, and `border-b` is a bare width — never the value "b", which no
# table knows and which would be credited as a project token.
for _c in "t r b l s e tl tr br bl ss se ee es".split():
    _PREFIXES.append((f"rounded-{_c}-", Axis.SHAPE, f"radius-{_c}", RADIUS))
for _s in "t r b l x y s e".split():
    _PREFIXES.append((f"border-{_s}-", Axis.SHAPE, f"border-{_s}", BORDER_WIDTH))
_PREFIXES.sort(key=lambda t: -len(t[0]))

# Prefixes whose value decides the axis: `border-2` is shape, `border-gray-200`
# is colour.
_COLOR_PREFIXES = sorted({
    "bg-": "background", "text-": "color", "border-": "border-color",
    "border-t-": "border-color", "border-r-": "border-color", "border-b-": "border-color",
    "border-l-": "border-color", "border-x-": "border-color", "border-y-": "border-color",
    "divide-": "divide-color", "ring-": "ring-color", "ring-offset-": "ring-offset-color",
    "outline-": "outline-color", "shadow-": "shadow-color", "from-": "gradient-from",
    "via-": "gradient-via", "to-": "gradient-to", "fill-": "fill", "stroke-": "stroke",
    "accent-": "accent-color", "caret-": "caret-color", "placeholder-": "placeholder-color",
    "decoration-": "decoration-color",
}.items(), key=lambda kv: -len(kv[0]))
_NAMED_COLOR_OK = frozenset({"border-", "border-t-", "border-r-", "border-b-", "border-l-",
                             "border-x-", "border-y-", "ring-", "ring-offset-", "divide-",
                             "outline-"})
_COLOR_ONLY = frozenset({"bg-", "text-", "from-", "via-", "to-", "fill-", "stroke-",
                         "accent-", "caret-", "placeholder-", "decoration-"})

BARE: dict[str, tuple[Axis, str]] = {
    "rounded": (Axis.SHAPE, "radius"), "border": (Axis.SHAPE, "border"),
    "divide-x": (Axis.SHAPE, "divide-x"), "divide-y": (Axis.SHAPE, "divide-y"),
    "outline": (Axis.SHAPE, "outline-width"), "ring": (Axis.SHAPE, "ring"),
    "shadow": (Axis.MATERIAL, "shadow"), "drop-shadow": (Axis.MATERIAL, "drop-shadow"),
    "blur": (Axis.MATERIAL, "blur"), "backdrop-blur": (Axis.MATERIAL, "backdrop-blur"),
    "grayscale": (Axis.MATERIAL, "grayscale"), "invert": (Axis.MATERIAL, "invert"),
    "grow": (Axis.LAYOUT, "flex-grow"), "shrink": (Axis.LAYOUT, "flex-shrink"),
}
for _s in "t r b l x y s e".split():
    BARE[f"border-{_s}"] = (Axis.SHAPE, f"border-{_s}")
for _c in "t r b l s e tl tr br bl ss se ee es".split():
    BARE[f"rounded-{_c}"] = (Axis.SHAPE, f"radius-{_c}")


def split_variants(cls: str) -> tuple[str, str]:
    """``md:hover:px-4`` → ``("md:hover", "px-4")``; brackets protect colons."""
    depth = 0
    last = -1
    for i, ch in enumerate(cls):
        if ch in "[(":
            depth += 1
        elif ch in "])":
            depth -= 1
        elif ch == ":" and depth == 0:
            last = i
    if last < 0:
        return "", cls
    return cls[:last], cls[last + 1:]


def is_color(value: str) -> bool:
    base = value.split("/", 1)[0]
    if base in COLOR_WORDS:
        return True
    m = _ARB.match(base)
    if m is not None:
        inner = m.group(1).lower()
        return inner.startswith(("#", "rgb", "hsl", "oklch", "oklab", "lab(", "lch(",
                                 "color(", "var(--color", "color-mix")) or inner in COLOR_WORDS
    family, _, shade = base.rpartition("-")
    return bool(family) and bool(_SHADE.match(shade))


def stock_color(value: str) -> bool:
    """True for a colour Tailwind ships: ``gray-500``, ``white``, ``indigo-600/50``."""
    base = value.split("/", 1)[0]
    if base in COLOR_WORDS:
        return True
    family, _, shade = base.rpartition("-")
    return family in COLOR_FAMILIES and bool(_SHADE.match(shade))


def _origin(value: str, scale: frozenset | None) -> Origin:
    if _ARB.match(value) or _VAR.match(value):
        return Origin.ARBITRARY
    base = value.split("/", 1)[0]
    if scale is None:
        return Origin.DEFAULT if base.replace("-", "").isalpha() else Origin.ARBITRARY
    if base in scale or FRACTION.match(base):
        return Origin.DEFAULT
    return Origin.TOKEN


def _color_origin(value: str) -> Origin:
    if _ARB.match(value) or _VAR.match(value):
        inner = value[1:-1]
        return Origin.TOKEN if "var(" in inner or inner.startswith("--") else Origin.ARBITRARY
    return Origin.DEFAULT if stock_color(value) else Origin.TOKEN


@lru_cache(maxsize=32768)
def _decode(cls: str) -> Decl | None:
    if not cls or cls.startswith(("--", "@", "[")) or len(cls) > 160:
        return None
    variant, util = split_variants(cls)
    util = util.lstrip("!").rstrip("!")
    negative = util.startswith("-")
    if negative:
        util = util[1:]
    if not util:
        return None

    hit = STATIC.get(util)
    if hit is not None:
        return Decl(hit[0], hit[1], hit[2], Origin.DEFAULT, variant, cls)
    bare = BARE.get(util)
    if bare is not None:
        return Decl(bare[0], bare[1], "", Origin.DEFAULT, variant, cls)

    if util.startswith("text-"):
        value = util[5:]
        if value.startswith(("[var(--text", "(--text", "[var(--font-size")):
            return Decl(Axis.TYPE, "font-size", value, Origin.TOKEN, variant, cls)
        if value in FONT_SIZE or (_ARB.match(value) and _LENGTH.match(value[1:-1].split("/")[0])):
            return Decl(Axis.TYPE, "font-size", value, _origin(value, FONT_SIZE), variant, cls)
        if value.split("/")[0] in FONT_SIZE:          # text-lg/7: size with leading
            return Decl(Axis.TYPE, "font-size", value.split("/")[0], Origin.DEFAULT, variant, cls)
        # `text-display` is ambiguous between a colour and a size token; in
        # real themes it is far more often a colour. The theme can say otherwise.
        return Decl(Axis.COLOR, "color", value, _color_origin(value), variant, cls)

    if util.startswith("font-"):
        value = util[5:]
        if value in FONT_WEIGHT:
            return Decl(Axis.TYPE, "font-weight", value, Origin.DEFAULT, variant, cls)
        if value in FONT_FAMILY:
            return Decl(Axis.TYPE, "font-family", value, Origin.DEFAULT, variant, cls)
        m = _ARB.match(value)
        if m and re.fullmatch(r"\d{3}", m.group(1)):
            return Decl(Axis.TYPE, "font-weight", value, Origin.ARBITRARY, variant, cls)
        return Decl(Axis.TYPE, "font-family", value,
                    Origin.ARBITRARY if m or _VAR.match(value) else Origin.TOKEN, variant, cls)

    scale_hit = next((p for p in _PREFIXES if util.startswith(p[0])), None)
    color_hit = next((p for p in _COLOR_PREFIXES
                      if util.startswith(p[0]) and len(util) > len(p[0])), None)
    if scale_hit and color_hit:
        if len(color_hit[0]) > len(scale_hit[0]):
            scale_hit = None
        elif len(scale_hit[0]) > len(color_hit[0]):
            color_hit = None

    if color_hit is not None:
        pref, prop = color_hit
        value = util[len(pref):]
        if is_color(value) or (_VAR.match(value) and pref in _COLOR_ONLY):
            return Decl(Axis.COLOR, prop, value, _color_origin(value), variant, cls)
        if scale_hit is None and pref in _COLOR_ONLY and not _ARB.match(value):
            # A bare custom name on a colour-only prefix is a theme colour.
            if pref == "bg-" and value in ("none",):
                return None
            return Decl(Axis.COLOR, prop, value, Origin.TOKEN, variant, cls)
        if scale_hit is None and _VAR.match(value):
            return Decl(Axis.COLOR, prop, value, Origin.TOKEN, variant, cls)
        if (scale_hit is not None and pref in _NAMED_COLOR_OK and scale_hit[3] is not None
                and not _ARB.match(value) and value.split("/")[0] not in scale_hit[3]
                and not value[0].isdigit()):
            # `border-rule`, `ring-accent`, `shadow-brand`: a custom name on a
            # shared prefix is a colour token, not an unknown width.
            return Decl(Axis.COLOR, prop, value, Origin.TOKEN, variant, cls)

    if scale_hit is not None:
        pref, axis, prop, scale = scale_hit
        value = util[len(pref):]
        if not value:
            return Decl(axis, prop, "", Origin.DEFAULT, variant, cls)
        return Decl(axis, prop, ("-" if negative else "") + value, _origin(value, scale), variant, cls)

    if util.startswith("bg-"):
        value = util[3:]
        if _ARB.match(value) and "url(" in value:
            return Decl(Axis.MATERIAL, "background-image", value, Origin.ARBITRARY, variant, cls)
        return None
    return None


def _shipped(d: Decl | None) -> Decl | None:
    """``py-[2.5rem]`` is ``py-10``: an escape hatch that lands on a shipped step
    is the same default the stylesheet path already calls it."""
    if d is None or d.origin is not Origin.ARBITRARY:
        return d
    m = _ARB.match(d.value)
    if m is None:
        return d
    key = stock_key(d.axis, d.prop, m.group(1).replace("_", " "))
    if key is None:
        return d
    return replace(d, value=key, origin=Origin.DEFAULT)


@lru_cache(maxsize=65536)
def decode(cls: str, theme: Theme | None = None) -> Decl | None:
    """One class → one declaration, or ``None`` when it is not a design utility.

    ``theme`` is the project's own config: a shipped key the project redefined
    (its own ``fontSize.lg``) is a step in its scale, not a default. Only the
    redefined key moves, so the credit is exactly as wide as the config.
    """
    d = _shipped(_decode(cls))
    if d is not None and d.axis is Axis.SPACE and d.origin is Origin.TOKEN:
        key = d.value.lstrip("-")
        if re.fullmatch(r"\d+(\.\d+)?", key):
            # v4 spacing is a multiplier: `p-13` is the framework's step 13.
            return replace(d, origin=Origin.DEFAULT)
        # `my-custom-thing` is far more often a hand-written class name that
        # happens to start like a utility than a spacing key; only the
        # project's own config can make it one.
        if theme is None or not theme.defines(d.prop, key):
            return None
    if d is None or theme is None:
        return d
    if d.axis is Axis.COLOR and d.origin is Origin.TOKEN and d.value.split("/")[0] in theme.stock_alias:
        return replace(d, origin=Origin.DEFAULT)
    if d.axis is Axis.COLOR and d.prop == "color" and d.origin is Origin.TOKEN:
        if theme.defines("font-size", d.value):
            return Decl(Axis.TYPE, "font-size", d.value, Origin.TOKEN, d.variant, d.raw)
        if theme.defines("letter-spacing", d.value):
            return None
        return d
    if d.origin is Origin.DEFAULT and theme.defines(d.prop, d.value.split("/")[0]):
        return replace(d, origin=Origin.TOKEN)
    return d


def decode_all(classes: list[str], theme: Theme | None = None) -> list[Decl]:
    out = []
    for c in classes:
        d = decode(c, theme)
        if d is not None:
            out.append(d)
    return out
