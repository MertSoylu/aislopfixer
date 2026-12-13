"""Bands and their roles: what each horizontal stripe of a page is *for*.

The template is an order — nav → hero → logos → features → how it works →
testimonials → pricing → FAQ → CTA → footer — and detecting it needs a name for
each band. Classification is content-first (the same three-card grid is a
feature row, a pricing table or a testimonial wall depending on its words) and
speaks English and Turkish. A band no vocabulary places gets a *shape* name
(gallery, list, statement, prose, contact) or ``content``; shape names sit
outside the canonical sequence, so they neither extend a template run nor
break it.

A band is the *outermost* stripe: nothing inside a band is another band, and a
run of three or more sibling ``<article>``s is a list, not three bands.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from .render import Node, Page

CANONICAL = ("nav", "hero", "logos", "features", "how", "stats", "testimonials",
             "pricing", "faq", "cta", "footer")
STRUCTURAL = ("gallery", "list", "statement", "prose", "contact")
BAND_TAGS = frozenset({"section", "header", "footer", "nav", "article", "aside"})
_LIST_TAGS = frozenset({"article", "aside"})
_I = re.IGNORECASE

_PRICING = re.compile(
    r"(?:^|\s)[$€£]\s?\d|\bper\s+month\b|/\s*mo\b|/\s*month\b|\bpricing\b|\bfiyat|\bpaket(?:ler)?\b|"
    r"\bayl[ıi]k\b|₺\s?\d|\btl\s*/\s*ay\b|\büyelik\b|\babonelik\b", _I)
_FAQ = re.compile(r"\bfaq\b|frequently\s+asked|sık\s+sorulan|sıkça\s+sorulan|merak\s+edilenler", _I)
_HOW = re.compile(r"how\s+it\s+works|nasıl\s+çalışır|\bstep\s+\d\b|\badım\s+\d|\b\d\s*\.\s*adım\b|"
                  r"nasıl\s+kullan|three\s+steps|in\s+\d\s+steps", _I)
_TESTIMONIAL = re.compile(
    r"\btestimonial|what\s+(?:our\s+)?(?:people|customers?|users?|clients?)\s+(?:are\s+)?say|loved\s+by|"
    r"müşteri(?:lerimiz)?\s+ne\s+diyor|kullanıcılar(?:ımız)?\s+ne\s+diyor|\breferans(?:lar)?\b|"
    r"\bcto\b|\bceo\b,|\bfounder\s+(?:at|of)\b|\bkurucu(?:su)?\b|\bgenel\s+müdür\b", _I)
_LOGOS = re.compile(r"trusted\s+by|as\s+seen\s+(?:in|on)|featured\s+in|powering\s+teams|"
                    r"companies\s+that\s+trust|used\s+by\s+teams|bize\s+güvenenler|"
                    r"bizi\s+tercih\s+edenler|\bbinlerce\s+(?:ekip|şirket|marka)", _I)
_STATS = re.compile(r"\b\d{1,3}(?:[.,]\d+)?%|\b\d[\d,.]*[kKmM]\+|\b24\s*/\s*7\b|\b\d{1,4}x\b|"
                    r"\b\d[\d,.]*\s*(?:bin|milyon)\+?", _I)
_CTA = re.compile(r"ready\s+to\s+(?:get\s+started|dive\s+in|begin|ship|start)|get\s+started\s+(?:today|now|free)|"
                  r"start\s+(?:your\s+)?free|start\s+building|hemen\s+başla|başlamaya\s+hazır|"
                  r"ücretsiz\s+dene|hemen\s+dene|şimdi\s+kaydol|hemen\s+kaydol", _I)
_FEATURES = re.compile(r"\bfeatures?\b|everything\s+you\s+need|why\s+(?:choose|us)\b|built\s+for|"
                       r"özellikler|neden\s+biz|ihtiyacınız\s+olan\s+her\s+şey|öne\s+çıkan", _I)
_FEATURE_HINT = re.compile(r"\bbuilt[- ]in\b|\bpowered\s+by\b|\bintegrat\w+|\bautomat\w+|\banalytics\b|"
                           r"\bcollaborat\w+|\bworkflow|\bsync\w*\b|\breal-?time\b", _I)
_CONTACT = re.compile(r"\bcontact\s+us\b|\bget\s+in\s+touch\b|\biletişim\b|bize\s+ulaşın|"
                      r"bize\s+yaz[ıi]n|\bdrop\s+us\s+a\s+line\b", _I)
_MEDIA = frozenset({"img", "figure", "picture", "video", "svg", "canvas", "Image"})
_FORM = frozenset({"form", "input", "textarea", "select"})
_TEXT = frozenset({"p", "li", "blockquote", "dd", "dt"})
_HEADINGS = frozenset({"h1", "h2", "h3", "h4", "h5", "h6"})


@dataclass(eq=False)
class Band:
    node: Node
    role: str
    page: str


def _is_band(n: Node) -> bool:
    return n.tag in BAND_TAGS


_INLINE = frozenset({"a", "button", "span", "p", "img", "svg", "li", "label", "input", "br", "hr",
                     "h1", "h2", "h3", "h4", "h5", "h6", "strong", "em", "small", "code", "i", "b"})


def bands_of(page: Page) -> list[Node]:
    """The outermost bands of a page, list runs removed.

    A band is a band tag, or a block that sits *beside* one: a page that wraps
    its hero in ``<header>`` and every other band in a ``<div>`` still has those
    other bands, and reading only the tagged one hid most of the page.
    """
    below: dict[int, bool] = {}

    def has_band(n: Node, depth: int = 0) -> bool:
        key = id(n)
        if key not in below:
            below[key] = depth <= 10 and (_is_band(n) or any(has_band(c, depth + 1) for c in n.children))
        return below[key]

    found: list[Node] = []

    def visit(n: Node, depth: int) -> None:
        if depth > 10:
            return
        if _is_band(n):
            found.append(n)
            return
        if not has_band(n, depth):
            return
        for c in n.children:
            if has_band(c, depth + 1):
                visit(c, depth + 1)
            elif _substantial(c):
                found.append(c)

    for r in page.roots:
        visit(r, 0)
    if not found:
        found = _implicit_bands(page)
    return _drop_lists(found)


def _substantial(n: Node) -> bool:
    """A block that reads as a band of its own: some structure and some content."""
    if n.tag in _INLINE or n.tag[:1].isupper() or n.tag.startswith("#"):
        return False
    size = 0
    heading = False
    for d in n.walk():
        size += 1
        heading = heading or d.tag in _HEADINGS
        if size >= 4 and heading:
            return True
    return size >= 8 and len(n.text_all(400).split()) >= 12


def _implicit_bands(page: Page) -> list[Node]:
    """A page with no band tags: the block children of its main wrapper."""
    best: list[Node] = []
    for n in page.walk():
        if n.tag in ("main", "body") or (n.tag == "div" and len(n.children) >= 3):
            blocks = [c for c in n.children if sum(1 for _ in c.walk()) >= 4]
            if len(blocks) >= 3 and len(blocks) > len(best):
                best = blocks
        if n.tag == "main" and best:
            break
    return best


def _drop_lists(found: list[Node]) -> list[Node]:
    out: list[Node] = []
    run: list[Node] = []
    for n in found + [None]:  # type: ignore[list-item]
        if n is not None and run and n.tag == run[0].tag and n.tag in _LIST_TAGS:
            run.append(n)
            continue
        if run:
            if not (len(run) >= 3 and run[0].tag in _LIST_TAGS):
                out.extend(run)
        run = [n] if n is not None else []
    return out


def _repeats(node: Node) -> int:
    """Equal sibling blocks inside a band: the grid/list signal."""
    best = 0
    stack = [(node, 0)]
    while stack:
        n, depth = stack.pop()
        if depth > 5:
            continue
        if len(n.children) >= 2 and (n.has("display", "grid") or n.has("display", "flex")
                                     or n.value("grid-cols") is not None or n.tag in ("ul", "ol")):
            sigs = [c.tag for c in n.children]
            common = max(sigs.count(s) for s in set(sigs))
            best = max(best, common)
        stack.extend((c, depth + 1) for c in n.children)
    return best


def _has_h1(node: Node) -> bool:
    return any(n.tag == "h1" for n in node.walk())


def classify(node: Node) -> str:
    tag = node.tag
    if tag == "nav":
        return "nav"
    if tag == "footer":
        return "footer"
    text = node.text_all(1600)
    if _FAQ.search(text):
        return "faq"
    if _PRICING.search(text):
        return "pricing"
    if _TESTIMONIAL.search(text):
        return "testimonials"
    if _HOW.search(text):
        return "how"
    if _LOGOS.search(text):
        return "logos"
    if tag == "header" and not node.text_all(200).strip() == "":
        if any(c.tag == "nav" for c in node.walk()) and not _has_h1(node):
            return "nav"
        return "hero"
    if _has_h1(node):
        return "hero"
    words = len(text.split())
    if _CTA.search(text) and words < 60:
        return "cta"
    if len(_STATS.findall(text)) >= 2 and words < 80:
        return "stats"
    if _FEATURES.search(text):
        return "features"
    if _CONTACT.search(text):
        return "contact"
    reps = _repeats(node)
    if reps >= 3 and _FEATURE_HINT.search(text):
        return "features"
    return _structural(node, reps, words)


def _structural(node: Node, reps: int, words: int) -> str:
    media = texts = forms = headings = 0
    for n in node.walk():
        if n.tag in _MEDIA:
            media += 1
        elif n.tag in _TEXT:
            texts += 1
        elif n.tag in _FORM:
            forms += 1
        elif n.tag in _HEADINGS:
            headings += 1
    if forms:
        return "contact"
    if reps >= 3 and media >= reps and words < 40 * reps:
        return "gallery"
    if reps >= 3:
        return "list"
    if headings == 0 and texts <= 2 and 8 <= words <= 60:
        return "statement"
    if texts >= 2 and words >= 90 and reps == 0:
        return "prose"
    return "content"


def collapse(roles: list[str]) -> list[str]:
    out: list[str] = []
    for r in roles:
        if not out or out[-1] != r:
            out.append(r)
    return out


def page_bands(page: Page) -> list[Band]:
    bands = [Band(n, classify(n), page.path) for n in bands_of(page)]
    # The first content band of a page that opens with a heading and an action
    # is its hero, h1 or not: a generated hero often says "Everything you need".
    for b in bands:
        if b.role == "nav":
            continue
        if b.role in ("features", "content", "statement", "cta"):
            has_heading = any(n.tag in _HEADINGS for n in b.node.walk())
            has_action = any(n.tag in ("a", "button") for n in b.node.walk())
            if has_heading and has_action and len(b.node.text_all(800).split()) < 70:
                b.role = "hero"
        break
    return bands


def canonical_run(roles: list[str]) -> list[str]:
    """The longest in-order subsequence of the canonical landing sequence.

    Shape names and ``content`` are transparent: they neither extend nor break
    the run.
    """
    seq = [r for r in collapse(roles) if r in CANONICAL]
    order = {r: i for i, r in enumerate(CANONICAL)}
    # longest increasing subsequence over canonical positions
    best: list[list[str]] = []
    for r in seq:
        cand = [r]
        for prev in best:
            if order[prev[-1]] < order[r] and len(prev) + 1 > len(cand):
                cand = prev + [r]
        best.append(cand)
    return max(best, key=len) if best else []
