"""Structural readings shared by the rhythm, layout and vocabulary metrics.

Each function reads the *rendered* bands and returns plain data. They are the
same readings the repetition findings punish the absence of, which is what
keeps the decision axis and the repetition axis symmetric: a varied band rhythm
is credited as a decision exactly where a uniform one is reported as a tell.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..render import Node
from . import Context

_RESPONSIVE = ("sm", "md", "lg", "xl", "2xl", "media")
_HEADINGS = ("h1", "h2", "h3")


def _num(v: str | None) -> str | None:
    return v


def band_padding(node: Node) -> str | None:
    """A band's vertical rhythm, read off the band or the wrapper just inside."""
    level = [node]
    for _ in range(3):
        for n in level:
            v = _vertical(n)
            if v is not None:
                return v
        level = [c for n in level for c in n.children][:6]
    return None


def _vertical(n: Node) -> str | None:
    y = n.value("padding-y")
    if y is not None:
        return y
    top, bottom = n.value("padding-top"), n.value("padding-bottom")
    if top is not None or bottom is not None:
        return f"{top or '0'}/{bottom or '0'}"
    p = n.value("padding")
    if p is not None and p not in ("0",):
        return p
    return None


def band_rhythm(ctx: Context) -> list[tuple[Node, str]]:
    out = []
    for b in ctx.all_bands():
        if b.role in ("nav", "footer"):
            continue
        v = band_padding(b.node)
        if v is not None:
            out.append((b.node, v))
    return out


def containers(ctx: Context) -> list[tuple[Node, str]]:
    out = []
    for b in ctx.all_bands():
        for n in b.node.walk():
            v = n.value("max-width")
            if v is None and n.has("container", "container"):
                v = "container"
            if v is not None and v not in ("none", "full"):
                if n.has("margin-x", "auto") or n.value("margin-x") == "auto" or v == "container":
                    out.append((n, v))
    return out


@dataclass
class Grid:
    node: Node
    count: str
    uneven: bool


_COUNT = re.compile(r"^\d+$")


def grids(ctx: Context) -> list[Grid]:
    out: list[Grid] = []
    seen: set[int] = set()
    for n in ctx.nodes():
        if id(n) in seen:
            continue
        counts = [d.value for d in n.decls if d.prop == "grid-cols"]
        if not counts:
            continue
        seen.add(id(n))
        numeric = [c for c in counts if _COUNT.match(c)]
        count = max(numeric, key=int) if numeric else counts[-1]
        spans = {d.value for c in n.children for d in c.decls
                 if d.prop in ("col-span", "col-start") and d.value not in ("full",)}
        uneven = bool(spans) or not numeric
        if numeric and len(n.children) >= 2 and not uneven:
            # a grid whose cell count does not fill its rows evenly still reads
            # as a symmetric row of equal cards
            uneven = False
        out.append(Grid(n, count, uneven))
    return out


def heading_alignment(ctx: Context) -> tuple[list[Node], list[Node]]:
    """``(centered, all)`` section headings, alignment inherited within a band."""
    centered: list[Node] = []
    every: list[Node] = []
    for b in ctx.all_bands():
        if b.role in ("nav", "footer"):
            continue
        stack: list[tuple[Node, bool, int]] = [(b.node, False, 0)]
        while stack:
            n, center, depth = stack.pop()
            align = n.value("text-align")
            if align is not None:
                center = align == "text-center"
            if n.tag in ("h1", "h2") or (n.tag == "h3" and depth <= 3):
                every.append(n)
                if center:
                    centered.append(n)
                continue
            if depth < 12:
                stack.extend((c, center, depth + 1) for c in n.children)
    return centered, every


def band_breaks(ctx: Context) -> list[Node]:
    """Bands that break the page's column: full-bleed media, screen-wide
    blocks, an escape from the container. Only looked for within reach of the
    band — a break inside a card is not a statement about the page."""
    out = []
    for b in ctx.all_bands():
        if b.role in ("nav", "footer"):
            continue
        if _breaks(b.node):
            out.append(b.node)
    return out


def _breaks(band: Node) -> bool:
    stack = [(band, 0, False)]
    while stack:
        n, depth, contained = stack.pop()
        if depth > 3:
            continue
        if n.has("width", "screen") or n.value("max-width") == "none":
            return True
        mx = n.value("margin-x") or ""
        if mx.startswith("-"):
            return True
        if n.value("left") == "1/2" and any(d.prop == "translate-x" for d in n.decls):
            return True
        if n.tag in ("img", "figure", "video", "picture") and not contained and depth >= 1:
            return True
        here = contained or n.value("max-width") is not None or n.has("container", "container")
        stack.extend((c, depth + 1, here) for c in n.children)
    return False


def variety(values: list[str], enough: int = 3) -> float:
    """How close a set of values comes to a *system* of ``enough`` of them.

    Breadth (enough distinct values?) times spread (is one value *the* value
    and the others footnotes?). Three hundred identical grids and six
    stragglers is not a system of grids.
    """
    from collections import Counter

    if len(values) < 2:
        return 0.0
    breadth = min(1.0, (len(set(values)) - 1) / (enough - 1))
    dominant = max(Counter(values).values()) / len(values)
    spread = min(1.0, (1.0 - dominant) / (1.0 - 1.0 / enough))
    return breadth * spread
