"""Copy: the headings every generated landing page writes, in two languages.

Reads authored text. Copy has no decision vocabulary and does not enter the
headline averages; its findings are tells.
"""

from __future__ import annotations

import re
import statistics

from ..model import Axis, Finding
from . import Context, Result, sample

_I = re.IGNORECASE
STOCK = [re.compile(p, _I) for p in (
    r"everything\s+you\s+need", r"^how\s+it\s+works\b", r"ready\s+to\s+(?:get\s+started|dive\s+in|ship|start)",
    r"simple,?\s+transparent\s+pricing", r"^frequently\s+asked\s+questions", r"loved\s+by\s+(?:teams|developers|thousands)",
    r"why\s+choose\s+us", r"trusted\s+by\s+(?:teams|companies|thousands|the\s+best)", r"^powerful\s+features",
    r"build\s+faster", r"ship\s+faster", r"scale\s+effortlessly", r"all[- ]in[- ]one\s+platform",
    r"supercharge\s+your", r"take\s+your\s+\w+\s+to\s+the\s+next\s+level", r"seamless(?:ly)?\b",
    r"what\s+our\s+customers\s+say", r"join\s+thousands\s+of", r"get\s+started\s+(?:today|for\s+free)",
    r"choose\s+the\s+plan", r"unlock\s+the\s+power", r"no\s+credit\s+card\s+required",
    r"ihtiyacınız\s+olan\s+her\s+şey", r"nasıl\s+çalışır", r"başlamaya\s+hazır", r"sık\s+sorulan\s+sorular",
    r"müşterilerimiz\s+ne\s+diyor", r"neden\s+biz", r"daha\s+hızlı\s+(?:geliştirin|büyüyün)",
    r"hemen\s+başlayın", r"şeffaf\s+fiyatlandırma", r"kredi\s+kartı\s+gerekmez", r"binlerce\s+(?:ekip|şirket)",
)]
_TRIPLET = re.compile(r"^\s*(\w+(?:\s\w+){0,2})\.\s+(\w+(?:\s\w+){0,2})\.\s+(\w+(?:\s\w+){0,2})\.\s*$")
_HEADS = frozenset({"h1", "h2", "h3", "p", "span", "a", "button"})


def measure(ctx: Context) -> Result:
    res = Result()
    hits = []
    seen_text: set[str] = set()
    triplets = []
    # Rendered nodes, deduplicated by source: a styled `Title` is an h2 only
    # once it is rendered, and a component's heading is one heading.
    visited: set[tuple[str, int]] = set()
    for n in ctx.nodes():
        if n.doc is None or n.tag not in _HEADS or not n.text:
            continue
        key = (n.doc.path, n.idx)
        if key in visited:
            continue
        visited.add(key)
        doc, i = n.doc, n.idx
        text = n.text.strip()
        if n.tag in ("h1", "h2", "h3") and _TRIPLET.match(text):
            triplets.append((doc, i))
        if text.lower() in seen_text:
            continue
        if any(p.search(text) for p in STOCK):
            if n.tag in ("h1", "h2", "h3") or len(text.split()) <= 8:
                seen_text.add(text.lower())
                hits.append((doc, i, text))
    if len(hits) >= 3:
        res.findings.append(Finding(
            id="copy.stock_headings", axis=Axis.COPY, severity=round(min(1.0, 0.4 + 0.08 * len(hits)), 3),
            stat=f"{len(hits)}×", params={"count": len(hits),
                                          "examples": " · ".join(f"“{t[:40]}”" for _, _, t in hits[:3])},
            evidence=_ev(hits)))
    if triplets:
        res.findings.append(Finding(
            id="copy.triplet_tagline", axis=Axis.COPY, severity=0.5, stat=f"{len(triplets)}×",
            params={"example": ctx_text(triplets[0])}, evidence=_ev([(d, i, "") for d, i in triplets])))

    lengths_rep = _uniform_lengths(ctx, res)
    res.repetition[Axis.COPY] = 100.0 * max(min(1.0, len(hits) / 6.0), lengths_rep)
    return res


def ctx_text(pair) -> str:
    doc, i = pair
    return doc.elements[i].text[:60]


def _ev(items) -> list:
    from ..model import Evidence
    out = []
    for doc, i, *_ in items[:6]:
        el = doc.elements[i]
        out.append(Evidence(doc.path, el.line, f"<{el.tag}> {el.text[:80]}"))
    return out


def _uniform_lengths(ctx: Context, res: Result) -> float:
    """Sibling cards whose copy is the same length to within a few words."""
    groups = []
    for page in ctx.pages:
        for n in page.walk():
            kids = [c for c in n.children if c.children]
            if len(kids) < 3:
                continue
            words = [len(c.text_all(600).split()) for c in kids]
            if min(words) < 6:
                continue
            mean = statistics.mean(words)
            cv = statistics.pstdev(words) / mean if mean else 1.0
            groups.append((n, cv, kids))
    if not groups:
        return 0.0
    uniform = [g for g in groups if g[1] < 0.12]
    share = len(uniform) / len(groups)
    if len(uniform) >= 2 and share >= 0.5:
        res.findings.append(Finding(
            id="copy.uniform_length", axis=Axis.COPY, severity=round(share * 0.6, 3),
            stat=f"{len(uniform)}/{len(groups)}", params={"count": len(uniform), "total": len(groups)},
            evidence=sample(g[0] for g in uniform)))
    return share * 0.6
