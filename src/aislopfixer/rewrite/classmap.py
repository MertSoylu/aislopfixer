"""Rewrite one element's class list onto the derived system.

The constraint on this whole package: **only class lists change.** No tag is
added, removed, wrapped or reordered, so the output always parses and the worst
failure is a page that looks wrong, never a build that does not run. Every
layout change is expressed in classes an existing element can carry — the
asymmetric grid is a column template on the grid itself, the full-width break
is the container letting go of its measure.

Each handler belongs to one axis, so a plan can be limited to the axes a user
asked for and a colour-only pass changes nothing but colours.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..engine.model import Axis
from ..engine.parse.tailwind import SHADOW, decode, split_variants
from ..engine.parse.values import FONT_SIZE
from ..system.derive import System

ACCENT_FAMILIES = frozenset({"blue", "indigo", "violet", "purple", "sky", "fuchsia", "cyan", "teal"})
NEUTRAL_FAMILIES = frozenset({"slate", "gray", "zinc", "neutral", "stone"})

_SURFACE = {"50": "shell", "100": "shell", "200": "sink"}
_RULE = {"100", "200", "300"}
_STRONG = {"800", "900", "950"}
_MUTED = {"500", "600", "700"}
_FAINT = {"300", "400"}
# On a dark ground the ramp runs the other way.
_DARK_TEXT = {"50": "paper", "100": "paper", "200": "sink", "300": "sink", "400": "sink",
              "500": "ink-faint", "600": "ink-faint"}

SIZE_ROLE = {"9xl": "display", "8xl": "display", "7xl": "display", "6xl": "display",
             "5xl": "display", "4xl": "section", "3xl": "section", "2xl": "title", "xl": "title",
             "lg": "lead", "base": "body", "sm": "meta", "xs": "meta"}
_DISPLAY = {"display", "section"}

BAND_FOR_ROLE = {
    "hero": "open", "cta": "open", "gallery": "open", "statement": "open",
    "features": "narrative", "how": "narrative", "testimonials": "narrative",
    "content": "narrative", "list": "narrative", "prose": "narrative",
    "pricing": "dense", "faq": "dense", "stats": "dense", "logos": "dense", "contact": "dense",
    "nav": "close", "footer": "close",
}
MEASURE_FOR_ROLE = {
    "hero": "content", "cta": "content", "features": "content", "pricing": "content",
    "logos": "content", "stats": "content", "gallery": "content", "list": "content",
    "nav": "content", "footer": "content",
    "how": "narrow", "testimonials": "narrow", "content": "narrow", "faq": "narrow",
    "contact": "narrow", "statement": "read", "prose": "read",
}
# Column templates by column count. Each grid on a page takes the next one, so
# two three-card rows do not share a split: repeating one asymmetry is still a
# template.
ASYMMETRIC: dict[str, list[str]] = {
    "2": ["7fr_5fr", "5fr_7fr"],
    "3": ["5fr_4fr_3fr", "3fr_5fr_4fr", "4fr_3fr_5fr"],
    "4": ["5fr_3fr_4fr_3fr", "3fr_4fr_3fr_5fr"],
}
# Roles whose headings may stay centred under a "mixed" alignment doctrine.
_SUMMARY_ROLES = {"cta", "logos", "stats", "testimonials"}

CONTROL_TAGS = frozenset({"a", "button", "input", "select", "textarea", "label"})
HEADING_TAGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})
TYPE_ROLES = frozenset(SIZE_ROLE.values())
COLOR_ROLES = frozenset({"paper", "shell", "sink", "rule", "ink", "ink-muted", "ink-faint", "accent",
                         "accent-soft", "accent-strong", "on-accent", "support", "support-soft"})
_SHADE = re.compile(r"^([a-z]+)-(\d{2,3})$")
_EDGE = ("border-", "ring-", "outline-", "divide-")


@dataclass
class Context:
    """What the rewriter knows about one element, read off the rendered page."""

    tag: str
    role: str = ""              # role of the band this element belongs to
    band: bool = False          # carries the band's vertical padding
    container: bool = False     # carries the band's measure
    grid: int = -1              # >= 0: a symmetric grid, its order on the page
    bleed: bool = False         # the page's one full-width break
    dark: bool = False          # sits on a dark or accent ground
    accent_ground: bool = False  # paints an accent surface under its own text
    heads: bool = False         # a heading, or the block that aligns one


def rewrite(tokens: list[str], ctx: Context, system: System,
            axes: frozenset[Axis] | None = None) -> tuple[list[str], set[Axis]]:
    """The element's new class list and the axes that changed it."""
    touched: set[Axis] = set()
    out: list[str] = []
    installed: set[str] = set()
    for cls in tokens:
        variant, util = split_variants(cls)
        prefix = f"{variant}:" if variant else ""
        result, axis = _map(util, variant, ctx, system, axes)
        if result is None:
            out.append(cls)
            continue
        new = [f"{prefix}{piece}" for piece in result]
        if new != [cls]:
            touched.add(axis)
            installed.update(t for t in new if t != cls)
        out.extend(new)
    for extra, axis in _additions(tokens, ctx, system, axes):
        touched.add(axis)
        installed.add(extra)
        out.append(extra)
    return resolve(_dedupe(out), installed), touched


def _dedupe(tokens: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for t in tokens:
        if t not in seen:
            seen.add(t)
            out.append(t)
    return out


def resolve(tokens: list[str], installed: set[str]) -> list[str]:
    """Drop the two ways a rewritten list can contradict itself.

    * a fight: ``tracking-display`` installed beside the ``tracking-tight`` it
      came to replace — the installed token keeps the property;
    * a variant that overrides nothing: ``text-blue-600 dark:text-blue-400``
      both become the accent, so the ``dark:`` class says nothing.
    """
    keys = {t: keyed(t) for t in tokens}
    base: dict[str, set[str]] = {}
    for t in tokens:
        k = keys[t]
        if k is not None and not k[0]:
            base.setdefault(k[1], set()).add(k[2])
    winners: dict[tuple[str, str], str] = {}
    for t in tokens:
        k = keys[t]
        if k is None:
            continue
        at = (k[0], k[1])
        if at not in winners or (t in installed and winners[at] not in installed):
            winners[at] = t
    out = []
    for t in tokens:
        k = keys[t]
        if k is None:
            out.append(t)
            continue
        variant, prop, value = k
        if winners[(variant, prop)] != t:
            continue
        if variant and value in base.get(prop, ()) and not _stateful(variant):
            continue
        out.append(t)
    return out


def _stateful(variant: str) -> bool:
    # `hover:bg-accent` beside `bg-accent` is a no-op too, but dropping it can
    # hide that the base was meant to change; only breakpoints and dark collapse.
    return any(p in ("hover", "focus", "active", "group-hover", "focus-visible", "disabled")
               for p in variant.split(":"))


def keyed(cls: str) -> tuple[str, str, str] | None:
    """``(variant, prop, value)`` for a class in this system's vocabulary."""
    variant, util = split_variants(cls)
    if util.startswith("text-") and util[5:] in TYPE_ROLES:
        return variant, "font-size", util[5:]
    for pref in _EDGE:
        if util.startswith(pref) and util[len(pref):] in COLOR_ROLES:
            return variant, f"{pref[:-1]}-color", util[len(pref):]
    if util.startswith(("gap-x-", "gap-y-")):
        return variant, util[:5], util[6:]
    d = decode(cls)
    if d is None:
        return None
    prop = d.prop
    if prop == "gap":
        return None            # `gap-8` and `gap-x-[..]` are different properties
    return d.variant, prop, d.value


def _map(util: str, variant: str, ctx: Context, system: System,
         axes: frozenset[Axis] | None) -> tuple[list[str] | None, Axis]:
    for axis, handler in _HANDLERS:
        if axes is not None and axis not in axes:
            # A colour utility must still not fall through to the type handler.
            if axis is Axis.COLOR and _is_color(util):
                return None, axis
            continue
        result = handler(util, variant, ctx, system)
        if result is not None:
            return result, axis
    return None, Axis.COLOR


# ------------------------------------------------------------------- colour
_COLOR_PREFIXES = sorted(("bg-", "text-", "border-", "ring-", "fill-", "stroke-", "divide-", "from-",
                          "via-", "to-", "outline-", "placeholder-", "accent-", "caret-",
                          "border-t-", "border-b-", "border-l-", "border-r-", "border-x-", "border-y-"),
                         key=len, reverse=True)


def _is_color(util: str) -> bool:
    return any(util.startswith(p) and _role_shade(util[len(p):]) for p in _COLOR_PREFIXES)


def _role_shade(value: str) -> bool:
    base = value.partition("/")[0]
    if base in ("white", "black"):
        return True
    m = _SHADE.match(base)
    return bool(m) and (m.group(1) in NEUTRAL_FAMILIES or m.group(1) in ACCENT_FAMILIES)


def _color(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    for pref in _COLOR_PREFIXES:
        if not util.startswith(pref):
            continue
        base, _, alpha = util[len(pref):].partition("/")
        role = _color_role(base, pref, ctx, "dark" in variant.split(":"))
        if role is None:
            return None
        return [f"{pref}{role}" + (f"/{alpha}" if alpha else "")]
    return None


def _color_role(base: str, pref: str, ctx: Context, dark_variant: bool) -> str | None:
    dark = ctx.dark or dark_variant
    text = pref in ("text-", "fill-", "stroke-", "placeholder-", "caret-")
    edge = pref.startswith(_EDGE) or pref.startswith("border")
    if base == "white":
        if pref == "bg-" and not dark_variant:
            return "paper"
        if text and ctx.accent_ground:
            return "on-accent"
        return None
    if base == "black":
        return "ink" if not dark else None
    m = _SHADE.match(base)
    if m is None:
        return None
    family, shade = m.group(1), m.group(2)
    if family in NEUTRAL_FAMILIES:
        if pref in ("bg-", "from-", "via-", "to-"):
            if dark_variant:
                return "ink" if shade in _STRONG else None
            return _SURFACE.get(shade, "ink" if shade in _STRONG else None)
        if edge:
            if dark:
                return None
            return "rule" if shade in _RULE else None
        if text:
            if dark:
                return _DARK_TEXT.get(shade)
            if shade in _STRONG:
                return "ink"
            if shade in _MUTED:
                return "ink-muted"
            if shade in _FAINT:
                return "ink-faint"
        return None
    if family in ACCENT_FAMILIES:
        if shade in ("50", "100"):
            return "accent-soft"
        if shade in ("700", "800", "900", "950"):
            return "accent-strong"
        if dark and text:
            return "accent-soft"
        return "accent"
    return None            # amber for warnings, red for errors: someone meant those


# --------------------------------------------------------------------- type
def _type(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    if util.startswith("text-"):
        value = util[5:]
        if value not in FONT_SIZE:
            return None
        role = SIZE_ROLE[value]
        out = [f"text-{role}"]
        if role in _DISPLAY and ctx.tag in HEADING_TAGS and not variant:
            # The default ramp ships body leading and no tracking; at display
            # size that is the most visible untuned thing on a page.
            out += ["font-display", "leading-display", "tracking-display"]
        return out
    if util in ("font-sans", "font-serif"):
        return ["font-body"]
    return None


# -------------------------------------------------------------------- space
_PAD_Y = re.compile(r"^(py|pt|pb)-(\d+(?:\.\d+)?|px)$")
_MAX_W = re.compile(r"^max-w-(xs|sm|md|lg|xl|[2-7]xl|screen-\w+|prose)$")
_GAP = re.compile(r"^gap-(\d+(?:\.\d+)?)$")


def _space(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    m = _PAD_Y.match(util)
    if m and ctx.band:
        return [f"{m.group(1)}-band-{BAND_FOR_ROLE.get(ctx.role, 'narrative')}"]
    if ctx.container and (_MAX_W.match(util) or util == "container"):
        if ctx.bleed:
            return ["max-w-none"]
        measure = f"max-w-{MEASURE_FOR_ROLE.get(ctx.role, 'content')}"
        return [measure] if util != "container" else [measure, "w-full"]
    if ctx.grid >= 0 and _GAP.match(util):
        gx, gy = system.archetype.gap
        return [f"gap-x-[{gx}]", f"gap-y-[{gy}]"]
    return None


# -------------------------------------------------------------------- shape
_ROUNDED = re.compile(r"^rounded(?:-(tl|tr|br|bl|t|r|b|l|s|e))?(?:-(none|xs|sm|md|lg|xl|2xl|3xl|4xl))?$")


def _shape(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    m = _ROUNDED.match(util)
    if m is None or m.group(2) == "none":
        return None
    role = "control" if ctx.tag in CONTROL_TAGS else "panel"
    if system.radii.get(role, "").strip() in ("0", "0px"):
        return []
    corner = f"-{m.group(1)}" if m.group(1) else ""
    return [f"rounded{corner}-{role}"]


# ----------------------------------------------------------------- material
def _material(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    if not (util == "shadow" or util.startswith("shadow-")):
        return None
    value = util[7:]
    if value not in SHADOW or value in ("none", "inner"):
        return None
    role = "float" if value in ("xl", "2xl") else "lift"
    if system.shadows.get(role, "none").strip() == "none":
        return []
    return [f"shadow-{role}"]


# ------------------------------------------------------------------- motion
_DURATION = re.compile(r"^duration-\d+$")


def _motion(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    if util == "transition-all":
        return ["transition-colors"]
    if _DURATION.match(util):
        return ["duration-[var(--duration-tint)]", "ease-enter"]
    return None


# ------------------------------------------------------------------- layout
_GRID_COLS = re.compile(r"^grid-cols-([234])$")


def _layout(util: str, variant: str, ctx: Context, system: System) -> list[str] | None:
    if util == "text-center" and ctx.heads and ctx.role and ctx.role not in ("nav", "footer"):
        align = system.archetype.align
        if ctx.role == "hero" and align in ("center-hero", "mixed"):
            return None
        if align == "mixed" and ctx.role in _SUMMARY_ROLES:
            return None
        return []
    m = _GRID_COLS.match(util)
    if m and ctx.grid >= 0 and "dark" not in variant:
        patterns = ASYMMETRIC[m.group(1)]
        return [f"grid-cols-[{patterns[ctx.grid % len(patterns)]}]"]
    return None


def _additions(tokens: list[str], ctx: Context, system: System,
               axes: frozenset[Axis] | None) -> list[tuple[str, Axis]]:
    return []


_HANDLERS = ((Axis.COLOR, _color), (Axis.TYPE, _type), (Axis.SPACE, _space), (Axis.SHAPE, _shape),
             (Axis.MATERIAL, _material), (Axis.MOTION, _motion), (Axis.LAYOUT, _layout))
