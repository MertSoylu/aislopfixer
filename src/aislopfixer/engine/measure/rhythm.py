"""Vertical rhythm and containers: is there one spacing decision or several?

Reads the rendered bands. ``py-20`` on nine bands of nine is one decision made
once and copied; a hero that breathes and a dense band that does not is a
rhythm. A shared ``<Section>`` wrapper serving six roles is reported on its own,
because there the rewrite can only change one value for all of them.
"""

from __future__ import annotations

from collections import defaultdict

from ..model import Axis, Finding
from . import Context, Result, dominant, sample
from . import structure as st

UNIFORM_AT = 0.6
MIN_BANDS = 4


def measure(ctx: Context) -> Result:
    res = Result()
    rhythm = st.band_rhythm(ctx)
    values = [v for _, v in rhythm]
    rep: list[float] = []
    if len(values) >= MIN_BANDS:
        value, share = dominant(values)
        rep.append(share)
        if share >= UNIFORM_AT:
            nodes = [n for n, v in rhythm if v == value]
            res.findings.append(Finding(
                id="space.uniform_rhythm", axis=Axis.SPACE, severity=round(share, 3),
                stat=f"{len(nodes)}/{len(values)}",
                params={"value": value, "count": len(nodes), "total": len(values),
                        "distinct": len(set(values))},
                evidence=sample(nodes), fixable=True))
    widths = st.containers(ctx)
    if len(widths) >= 3:
        value, share = dominant([v for _, v in widths])
        rep.append(share * 0.8)
        if share >= 0.85 and len({v for _, v in widths}) == 1:
            res.findings.append(Finding(
                id="space.single_container", axis=Axis.SPACE, severity=round(share * 0.8, 3),
                stat=f"{len(widths)}×{value}", params={"value": value, "count": len(widths)},
                evidence=sample(n for n, _ in widths), fixable=True))
    shared = _shared_wrappers(ctx)
    if shared:
        node, roles = shared
        res.findings.append(Finding(
            id="space.shared_band_wrapper", axis=Axis.SPACE, severity=0.5,
            stat=f"{len(roles)} roles", params={"roles": ", ".join(sorted(roles)),
                                                "count": len(roles)},
            evidence=sample([node])))
    if rep:
        res.repetition[Axis.SPACE] = 100.0 * sum(rep) / len(rep)
    return res


def _shared_wrappers(ctx: Context):
    """One authored band element rendered as many bands with different roles."""
    groups: dict[object, list] = defaultdict(list)
    for b in ctx.all_bands():
        n = b.node
        if n.doc is None:
            continue
        if not n.decls:
            continue
        groups[n.key or (n.doc.path, n.idx)].append(b)
    best = None
    for bands in groups.values():
        roles = {b.role for b in bands}
        if len(bands) >= 3 and len(roles) >= 3:
            if best is None or len(roles) > len(best[1]):
                best = (bands[0].node, roles)
    return best
