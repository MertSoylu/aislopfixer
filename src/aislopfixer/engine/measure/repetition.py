"""How much of the project is a copy of itself.

Repetition only counts once it crosses a boundary. Three identical cards side
by side are a list — a design system is supposed to repeat. The same card
serving as a feature, a price *and* a quote is a crossing between bands, and
two pages with the same skeleton are a template applied twice. The canonical
landing order is measured here too: it is repetition of *the* template rather
than of the project's own parts.
"""

from __future__ import annotations

from collections import defaultdict
from difflib import SequenceMatcher

from ..model import Axis, Finding
from ..render import Node
from ..sections import CANONICAL, canonical_run, collapse
from . import Context, Result, sample

CANONICAL_AT = 5
SKELETON_AT = 0.8
_IGNORE_PROPS = frozenset({"color", "background", "border-color", "text-align"})


def signature(n: Node) -> str:
    def own(x: Node) -> str:
        keys = sorted({d.key for d in x.decls if not d.variant and d.prop not in _IGNORE_PROPS})
        return f"{x.tag}[{' '.join(keys)}]"
    return own(n) + "(" + ",".join(own(c) for c in n.children) + ")"


def measure(ctx: Context) -> Result:
    res = Result()
    shares: list[float] = []

    clusters: dict[str, list[tuple[Node, str, str]]] = defaultdict(list)
    for page in ctx.pages:
        for b in ctx.bands.get(page.path, []):
            seen: set[int] = set()
            for n in b.node.walk():
                if n is b.node or id(n) in seen or len(n.children) < 2:
                    continue
                seen.add(id(n))
                if sum(1 for d in n.decls if not d.variant) < 3:
                    continue
                clusters[signature(n)].append((n, b.role, page.path))
    crossing = []
    for sig, members in clusters.items():
        roles = {r for _, r, _ in members}
        pages = {p for _, _, p in members}
        if len(members) >= 3 and (len(roles) >= 2 or len(pages) >= 2):
            crossing.append((sig, members, roles))
    shaped = sum(len(m) for m in clusters.values() if len(m) >= 1)
    if crossing:
        crossing.sort(key=lambda c: (-len(c[2]), -len(c[1])))
        sig, members, roles = crossing[0]
        covered = sum(len(m) for _, m, _ in crossing)
        share = covered / max(1, shaped)
        severity = min(1.0, 0.35 + 0.15 * len(roles))
        shares.append(min(1.0, share * 1.5))
        res.findings.append(Finding(
            id="repeat.block_shape", axis=Axis.LAYOUT, severity=round(severity, 3),
            stat=f"{len(members)}× · {len(roles)} roles",
            params={"count": len(members), "roles": ", ".join(sorted(roles)),
                    "role_count": len(roles), "clusters": len(crossing)},
            evidence=sample(n for n, _, _ in members)))
    elif shaped:
        shares.append(0.0)

    best_run: list[str] = []
    best_page = None
    for page in ctx.pages:
        roles = [b.role for b in ctx.bands.get(page.path, [])]
        run = canonical_run(roles)
        if len(run) > len(best_run):
            best_run, best_page = run, page
    if ctx.pages:
        shares.append(min(1.0, len(best_run) / 8.0) if len(best_run) >= 4 else 0.0)
    if len(best_run) >= CANONICAL_AT and "hero" in best_run:
        bands = [b.node for b in ctx.bands.get(best_page.path, []) if b.role in best_run]
        res.findings.append(Finding(
            id="repeat.canonical_order", axis=Axis.LAYOUT,
            severity=round(min(1.0, len(best_run) / 8.0), 3),
            stat=f"{len(best_run)}/{len(CANONICAL)}",
            params={"run": " → ".join(best_run), "count": len(best_run), "page": best_page.path},
            evidence=sample(bands)))

    skeletons = []
    for page in ctx.pages:
        own = collapse([b.role for b in ctx.bands.get(page.path, []) if b.node.owner == page.own])
        if len(own) >= 3:
            skeletons.append((page, own))
    skeletons = skeletons[:40]
    pairs = []
    for i in range(len(skeletons)):
        for j in range(i + 1, len(skeletons)):
            a, b = skeletons[i][1], skeletons[j][1]
            ratio = SequenceMatcher(None, a, b).ratio()
            if ratio >= SKELETON_AT and any(r in CANONICAL for r in a):
                pairs.append((skeletons[i][0], skeletons[j][0], ratio))
    if pairs:
        pairs.sort(key=lambda p: -p[2])
        a, b, ratio = pairs[0]
        shares.append(ratio)
        res.findings.append(Finding(
            id="repeat.page_skeleton", axis=Axis.LAYOUT, severity=round(ratio * 0.8, 3),
            stat=f"{ratio * 100:.0f}%", params={"a": a.path, "b": b.path, "pairs": len(pairs),
                                               "ratio": f"{ratio * 100:.0f}"},
            evidence=sample([x.roots[0] for x in (a, b) if x.roots])))
    if shares:
        res.repetition[Axis.LAYOUT] = 100.0 * sum(shares) / len(shares)
    return res
