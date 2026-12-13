"""Type, shape, material and motion: one value doing every job.

Each axis gets a *dominance* reading — the share of its uses taken by its most
common value — which is the axis's repetition, and a finding when that value is
a framework default doing nearly everything.
"""

from __future__ import annotations

from ..model import Axis, Finding, Origin
from . import Context, Result, dominant, sample

_DISPLAY = ("4xl", "5xl", "6xl", "7xl", "8xl", "9xl")


def measure(ctx: Context) -> Result:
    res = Result()
    _display(ctx, res)
    _mono(ctx, res, Axis.SHAPE, ("radius",), "shape.mono_radius", 0.8, 5)
    _mono(ctx, res, Axis.MATERIAL, ("shadow",), "material.mono_shadow", 0.8, 4)
    _motion(ctx, res)
    _type_rep(ctx, res)
    return res


def _display(ctx: Context, res: Result) -> None:
    """A display heading at a stock size with stock tracking and leading."""
    untuned = []
    total = 0
    for n in ctx.nodes():
        if n.tag not in ("h1", "h2"):
            continue
        size = [d for d in n.decls if d.prop == "font-size"]
        if not size:
            continue
        big = [d for d in size if d.value in _DISPLAY]
        if n.tag == "h2" and not big:
            continue
        total += 1
        if not big or any(d.origin is not Origin.DEFAULT for d in size):
            continue
        tuned = any(d.prop in ("letter-spacing", "line-height") and
                    (d.origin is not Origin.DEFAULT or d.value in ("tighter", "none", "tight"))
                    for d in n.decls)
        if not tuned:
            untuned.append(n)
    if untuned and len(untuned) >= max(1, total // 2):
        res.findings.append(Finding(
            id="type.untuned_display", axis=Axis.TYPE, severity=round(min(1.0, 0.5 + len(untuned) / 10), 3),
            stat=f"{len(untuned)}/{total}", params={"count": len(untuned), "total": total},
            evidence=sample(untuned, extra=lambda n: " ".join(
                d.raw for d in n.decls if d.axis is Axis.TYPE)[:90]),
            fixable=True))


def _mono(ctx: Context, res: Result, axis: Axis, props: tuple[str, ...], fid: str,
          at: float, min_uses: int) -> None:
    uses = [d for d in ctx.decls if d.axis is axis and d.prop in props and not d.variant
            and d.value not in ("none", "0")]
    nodes_uses = [(n, d) for n in ctx.nodes() for d in n.decls
                  if d.axis is axis and d.prop in props and not d.variant and d.value not in ("none", "0")]
    values = [d.value for _, d in nodes_uses] or [d.value for d in uses]
    if not values:
        return
    value, share = dominant(values)
    res.repetition[axis] = 100.0 * share * min(1.0, len(values) / 8.0)
    origin_default = all(d.origin is Origin.DEFAULT for _, d in nodes_uses if d.value == value)
    if len(values) >= min_uses and share >= at and origin_default:
        res.findings.append(Finding(
            id=fid, axis=axis, severity=round(share * 0.8, 3), stat=f"{share * 100:.0f}%",
            params={"value": value or "DEFAULT", "share": f"{share * 100:.0f}", "count": len(values)},
            evidence=sample(n for n, d in nodes_uses if d.value == value), fixable=True))


def _motion(ctx: Context, res: Result) -> None:
    trans = [(n, d) for n in ctx.nodes() for d in n.decls if d.prop == "transition" and not d.variant]
    if not trans:
        durations = [d.value for d in ctx.decls if d.prop == "duration"]
        if durations:
            _, share = dominant(durations)
            res.repetition[Axis.MOTION] = 100.0 * share * min(1.0, len(durations) / 8.0)
        return
    stock = [(n, d) for n, d in trans if d.value in ("transition-all", "transition", "all")]
    durations = [d.value for n, _ in trans for d in n.decls if d.prop == "duration"]
    value, share = dominant(durations) if durations else ("", 0.0)
    all_share = len(stock) / len(trans)
    res.repetition[Axis.MOTION] = 100.0 * max(all_share, share) * min(1.0, len(trans) / 8.0)
    if len(trans) >= 4 and all_share >= 0.6:
        res.findings.append(Finding(
            id="motion.stock_transition", axis=Axis.MOTION, severity=round(all_share * 0.7, 3),
            stat=f"{len(stock)}/{len(trans)}",
            params={"count": len(stock), "total": len(trans), "duration": value or "150"},
            evidence=sample(n for n, _ in stock), fixable=True))


def _type_rep(ctx: Context, res: Result) -> None:
    sizes = [d.value for n in ctx.nodes() for d in n.decls if d.prop == "font-size" and not d.variant]
    weights = [d.value for n in ctx.nodes() for d in n.decls if d.prop == "font-weight" and not d.variant]
    reps = []
    for vals in (sizes, weights):
        if len(vals) >= 4:
            _, share = dominant(vals)
            reps.append(share)
    families = {d.value for d in ctx.decls if d.prop == "font-family"}
    stock_only = not families or families <= {"sans", "serif", "mono"}
    if reps:
        rep = sum(reps) / len(reps)
        res.repetition[Axis.TYPE] = 100.0 * min(1.0, rep + (0.15 if stock_only else 0.0))
