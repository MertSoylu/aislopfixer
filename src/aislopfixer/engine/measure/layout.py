"""Layout: symmetric grids, centred everything, a column nothing ever leaves."""

from __future__ import annotations

from ..model import Axis, Finding
from . import Context, Result, sample
from . import structure as st

SYMMETRIC_AT = 0.8
CENTER_AT = 0.75


def measure(ctx: Context) -> Result:
    res = Result()
    rep: list[float] = []
    grids = st.grids(ctx)
    real = [g for g in grids if len(g.node.children) >= 2]
    if len(real) >= 2:
        even = [g for g in real if not g.uneven and g.count in ("2", "3", "4")]
        share = len(even) / len(real)
        rep.append(share)
        if share >= SYMMETRIC_AT:
            counts = sorted({g.count for g in even})
            res.findings.append(Finding(
                id="layout.symmetric_grids", axis=Axis.LAYOUT, severity=round(share, 3),
                stat=f"{len(even)}/{len(real)}",
                params={"count": len(even), "total": len(real), "columns": "/".join(counts)},
                evidence=sample(g.node for g in even), fixable=True))
    centered, headings = st.heading_alignment(ctx)
    if len(headings) >= 4:
        share = len(centered) / len(headings)
        rep.append(share)
        if share >= CENTER_AT:
            res.findings.append(Finding(
                id="layout.center_monoculture", axis=Axis.LAYOUT, severity=round(share, 3),
                stat=f"{len(centered)}/{len(headings)}",
                params={"count": len(centered), "total": len(headings)},
                evidence=sample(centered), fixable=True))
    bands = [b for b in ctx.all_bands() if b.role not in ("nav", "footer")]
    if len(bands) >= 4:
        breaks = st.band_breaks(ctx)
        asym = [g for g in grids if g.uneven]
        if not breaks and not asym:
            rep.append(0.8)
            res.findings.append(Finding(
                id="layout.no_break", axis=Axis.LAYOUT, severity=0.7,
                stat=f"0/{len(bands)}", params={"total": len(bands)},
                evidence=sample(b.node for b in bands), fixable=True))
        else:
            rep.append(0.0)
    if rep:
        res.repetition[Axis.LAYOUT] = 100.0 * sum(rep) / len(rep)
    return res
