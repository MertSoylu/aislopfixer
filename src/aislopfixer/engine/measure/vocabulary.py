"""Decision density: what share of the project's own vocabulary was *chosen*.

Scored per axis as ``weighted decisions / (VOCAB_TARGET × distinct entries)``.
The ratio means the same at forty elements and at ten thousand, which is the
point: using more of the framework never helps (250 stock spacing values are
250 entries at 0.25 each, the same score as 12), and a page is not graded
designed simply for being large.

* Origin weighs each distinct value: default 0.25, literal/arbitrary 1.0,
  token 1.5.
* A variant (``md:``, ``hover:``) is derived from a base decision and counts
  half, on both sides of the ratio.
* A redefined scale is **one** decision worth ``TOKEN + log(n)``: ten shades of
  ``--color-brand-*`` are a ramp, not ten choices; both sides fold.
* Structure is credited as a capped *share of the axis goal*: band rhythm
  variety, container variety, split gaps, grid variety, asymmetric grids,
  container breaks, varied (or deliberately uniform-left) heading alignment.
"""

from __future__ import annotations

import math
import re
from collections import Counter

from ..model import Axis, AxisResult, Decl, Finding, Origin, VISUAL_AXES
from . import Context, Result, sample
from . import structure as st

VOCAB_TARGET = 1.25
VARIANT_WEIGHT = 0.5
FLOOR = {Axis.TYPE: 7.0, Axis.COLOR: 6.0, Axis.SPACE: 7.0, Axis.SHAPE: 3.0, Axis.LAYOUT: 7.0,
         Axis.MATERIAL: 3.0, Axis.MOTION: 3.0}
STRUCTURE = {"band_variety": 0.40, "container_variety": 0.25, "split_gap": 0.13,
             "grid_variety": 0.31, "asymmetry": 0.31, "container_break": 0.25,
             "alignment_variety": 0.20, "alignment_consistent": 0.13}
STRUCTURE_CAP = 0.45
BREAK_PER_BANDS = 4
NO_DECISIONS_BELOW = 40.0

_STEPS = frozenset("3xs 2xs xs sm md base lg xl 2xl 3xl 4xl 5xl 6xl 7xl 8xl 9xl".split())
_NUMERIC = re.compile(r"^\d+(?:\.\d+)?$")
_VAR_IN = re.compile(r"var\(\s*(--[\w-]+)")


def _strip_step(name: str) -> str:
    head, sep, tail = name.rpartition("-")
    if sep and head and (_NUMERIC.match(tail) or tail in _STEPS):
        return head
    return name


def group_of(d: Decl, ctx: Context) -> str | None:
    """The scale a token is a step of, or ``None`` when it stands alone."""
    if d.origin is not Origin.TOKEN:
        return None
    ref = _VAR_IN.search(d.value)
    if ref is not None:
        stem = _strip_step(ref.group(1))
        return f"ramp:{stem}" if stem != ref.group(1) else None
    base = d.value.split("/", 1)[0]
    theme = ctx.project.theme
    if theme and theme.defines(d.prop, base):
        section = theme.section_of(d.prop)
        if section == "colors":
            return f"ramp:color:{_strip_step(base)}"
        if section:
            return f"scale:{section}"
    if d.axis is Axis.COLOR:
        stem = _strip_step(base)
        return f"ramp:color:{stem}" if stem != base else None
    return None


def structure_share(ctx: Context) -> dict[Axis, float]:
    out = {Axis.SPACE: 0.0, Axis.LAYOUT: 0.0}
    out[Axis.SPACE] += st.variety([v for _, v in st.band_rhythm(ctx)]) * STRUCTURE["band_variety"]
    out[Axis.SPACE] += st.variety([v for _, v in st.containers(ctx)]) * STRUCTURE["container_variety"]
    if any(d.prop in ("gap-x", "gap-y") for d in ctx.decls):
        out[Axis.SPACE] += STRUCTURE["split_gap"]
    grids = st.grids(ctx)
    out[Axis.LAYOUT] += st.variety([g.count for g in grids]) * STRUCTURE["grid_variety"]
    if grids:
        out[Axis.LAYOUT] += sum(g.uneven for g in grids) / len(grids) * STRUCTURE["asymmetry"]
    bands = [b for b in ctx.all_bands() if b.role not in ("nav", "footer")]
    if bands:
        reached = min(1.0, len(st.band_breaks(ctx)) * BREAK_PER_BANDS / len(bands))
        out[Axis.LAYOUT] += reached * STRUCTURE["container_break"]
    centered, headings = st.heading_alignment(ctx)
    if len(headings) >= 2:
        share = len(centered) / len(headings)
        if 0.1 <= share <= 0.9:
            out[Axis.LAYOUT] += STRUCTURE["alignment_variety"]
        elif share < 0.1:
            out[Axis.LAYOUT] += STRUCTURE["alignment_consistent"]
    return {a: min(STRUCTURE_CAP, v) for a, v in out.items()}


def score_axes(ctx: Context) -> dict[Axis, AxisResult]:
    structure = structure_share(ctx)
    by_axis: dict[Axis, list[Decl]] = {a: [] for a in VISUAL_AXES}
    for d in ctx.decls:
        if d.axis in by_axis:
            by_axis[d.axis].append(d)
    out: dict[Axis, AxisResult] = {}
    for axis in VISUAL_AXES:
        group = by_axis[axis]
        distinct: dict[tuple[str, str, str], Decl] = {}
        for d in group:
            key = (d.prop, d.value, d.variant)
            prev = distinct.get(key)
            if prev is None or d.origin.weight > prev.origin.weight:
                distinct[key] = d
        weight = size = 0.0
        ramps: Counter = Counter()
        for (prop, value, variant), d in distinct.items():
            g = group_of(d, ctx)
            if g is not None:
                ramps[g] += 1
                continue
            step = VARIANT_WEIGHT if variant else 1.0
            weight += d.origin.weight * step
            size += step
        for members in ramps.values():
            weight += Origin.TOKEN.weight + math.log(members)
            size += 1.0
        goal = max(FLOOR[axis], VOCAB_TARGET * size)
        share = structure.get(axis, 0.0)
        decisions = weight + share * goal
        defaults = sum(1 for d in group if d.origin is Origin.DEFAULT)
        top = Counter(d.key for d in group if not d.variant).most_common(8)
        out[axis] = AxisResult(
            axis=axis, decisions=round(100.0 * min(1.0, decisions / goal), 1),
            weight=round(decisions, 2), goal=round(goal, 2), entries=round(size, 1),
            uses=len(group), default_share=round(defaults / len(group), 3) if group else 0.0,
            structure=round(share, 3), top=top)
    return out


def measure(ctx: Context, axes: dict[Axis, AxisResult]) -> Result:
    res = Result()
    for axis, a in axes.items():
        if not a.measured or a.decisions >= NO_DECISIONS_BELOW or not a.top:
            continue
        nodes = []
        for n in ctx.nodes():
            hits = [d for d in n.decls if d.axis is axis and not d.variant]
            if hits and all(d.origin is Origin.DEFAULT for d in hits):
                nodes.append(n)
            if len(nodes) > 40:
                break
        if not nodes:
            # Every use carries some authored value; show where the axis lives.
            nodes = [n for n in ctx.nodes()
                     if any(d.axis is axis for d in n.decls)][:40]
        res.findings.append(Finding(
            id=f"{axis.value}.no_decisions", axis=axis,
            severity=round(1.0 - a.decisions / 100.0, 3),
            stat=f"{a.decisions:.0f}/100",
            params={"entries": f"{a.entries:.0f}", "weight": f"{a.weight:.1f}",
                    "goal": f"{a.goal:.1f}", "defaults": f"{a.default_share * 100:.0f}",
                    "top": ", ".join(f"{k} ×{v}" for k, v in a.top[:5])},
            evidence=sample(nodes, extra=lambda n: " ".join(
                d.raw for d in n.decls if d.axis is axis and not d.variant)[:90]),
        ))
    return res
