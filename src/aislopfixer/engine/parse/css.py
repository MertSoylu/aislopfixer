"""Stylesheets: CSS text → rules, custom properties, and normalized declarations.

A raw declaration lands on the same ``(axis, prop, value, origin)`` a utility
would: ``padding: 5rem 0`` is ``padding-y=20`` + ``padding-x=0``, both
``DEFAULT``; ``color: var(--ink)`` is a ``TOKEN``; ``max-width: 1200px`` is a
``LITERAL`` because no shipped step equals it.

Rules reach elements through a deliberately simple selector matcher: the last
compound of each selector (tag, classes, id) must match the element, and any
plain ancestor compounds must appear somewhere above it. Pseudo-classes become
variants; attribute selectors and pseudo-elements are skipped. Under-matching
under-reports, which is the safe direction.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from ..model import Axis, Decl, Element, Origin, Rule
from .values import PROPS, stock_key

_COMMENT = re.compile(r"/\*.*?\*/", re.S)
_VAR = re.compile(r"var\(\s*--[\w-]+")
_COLORISH = re.compile(r"#[0-9a-fA-F]{3,8}\b|\b(?:rgba?|hsla?|oklch|oklab|lab|lch|color-mix)\(|"
                       r"var\(\s*--[\w-]*(?:color|ink|paper|surface|accent|bg|fg|brand)[\w-]*")
_SKIP_AT = ("@keyframes", "@font-face", "@property", "@counter-style", "@page",
            "@-webkit-keyframes")


def strip_comments(text: str) -> str:
    return _COMMENT.sub(lambda m: "".join("\n" if c == "\n" else " " for c in m.group()), text)


def parse_css(text: str, line_offset: int = 0) -> tuple[list[Rule], dict[str, str]]:
    """Flatten a stylesheet into rules plus every custom property it declares."""
    text = strip_comments(text)
    rules: list[Rule] = []
    props: dict[str, str] = {}
    _block(text, 0, len(text), "", "", rules, props, line_offset)
    return rules, props


def _block(text: str, i: int, end: int, media: str, parent_sel: str,
           rules: list[Rule], props: dict[str, str], line_offset: int) -> None:
    decls: list[tuple[str, str]] = []
    start_line = text.count("\n", 0, i) + 1 + line_offset
    while i < end:
        j = _next_any(text, i, end, "{};")
        if j >= end:
            _decl(text[i:end], decls, props)
            break
        c = text[j]
        if c == ";":
            _decl(text[i:j], decls, props)
            i = j + 1
            continue
        if c == "}":
            _decl(text[i:j], decls, props)
            i = j + 1
            continue
        # '{': a nested rule or at-rule
        prelude = text[i:j].strip()
        close = _match_brace(text, j, end)
        line = text.count("\n", 0, i + len(text[i:j]) - len(text[i:j].lstrip())) + 1 + line_offset
        if prelude.startswith("@"):
            low = prelude.lower()
            if low.startswith(_SKIP_AT):
                pass
            elif low.startswith(("@media", "@supports", "@container")):
                _block(text, j + 1, close, prelude, parent_sel, rules, props, line_offset)
            elif low.startswith(("@layer", "@theme", "@utility", "@scope")) or low.startswith("@"):
                inner_sel = prelude if low.startswith("@utility") else parent_sel
                _block(text, j + 1, close, media, inner_sel, rules, props, line_offset)
        else:
            sel = _nest(parent_sel, prelude)
            _block(text, j + 1, close, media, sel, rules, props, line_offset)
            _ = line
        i = close + 1
    if decls and parent_sel:
        rules.append(Rule(selector=parent_sel, decls=decls, media=media, line=start_line))


def _nest(parent: str, child: str) -> str:
    if not parent:
        return child
    parts = []
    for p in _split_commas(parent):
        for c in _split_commas(child):
            parts.append(c.replace("&", p) if "&" in c else f"{p} {c}")
    return ", ".join(parts)


def _split_commas(sel: str) -> list[str]:
    out, depth, last = [], 0, 0
    for i, ch in enumerate(sel):
        if ch in "([":
            depth += 1
        elif ch in ")]":
            depth -= 1
        elif ch == "," and depth == 0:
            out.append(sel[last:i].strip())
            last = i + 1
    out.append(sel[last:].strip())
    return [s for s in out if s]


def _next_any(text: str, i: int, end: int, chars: str) -> int:
    while i < end:
        c = text[i]
        if c in chars:
            return i
        if c in "\"'":
            q = text.find(c, i + 1)
            i = end if q < 0 else q + 1
            continue
        if c == "(":
            depth = 1
            i += 1
            while i < end and depth:
                if text[i] == "(":
                    depth += 1
                elif text[i] == ")":
                    depth -= 1
                i += 1
            continue
        i += 1
    return end


def _match_brace(text: str, j: int, end: int) -> int:
    depth = 0
    i = j
    while i < end:
        c = text[i]
        if c in "\"'":
            q = text.find(c, i + 1)
            i = end if q < 0 else q + 1
            continue
        if c == "{":
            depth += 1
        elif c == "}":
            depth -= 1
            if depth == 0:
                return i
        i += 1
    return end


def _decl(chunk: str, decls: list[tuple[str, str]], props: dict[str, str]) -> None:
    chunk = chunk.strip()
    if not chunk or ":" not in chunk:
        return
    name, _, value = chunk.partition(":")
    name = name.strip().lower()
    value = value.strip().removesuffix("!important").strip()
    if not name or not value or " " in name:
        return
    if name.startswith("--"):
        props[name] = value
    decls.append((name, value))


# ------------------------------------------------------------ normalization


def _origin(axis: Axis, prop: str, value: str) -> tuple[Origin, str]:
    if _VAR.search(value):
        return Origin.TOKEN, value
    key = stock_key(axis, prop, value)
    if key is not None:
        return Origin.DEFAULT, key
    low = value.lower()
    if low in ("inherit", "initial", "unset", "currentcolor", "transparent", "none", "0", "auto",
               "normal"):
        return Origin.DEFAULT, low
    return Origin.LITERAL, value


def _make(axis: Axis, prop: str, value: str, variant: str, raw: str) -> Decl:
    origin, v = _origin(axis, prop, value)
    return Decl(axis, prop, v, origin, variant, raw)


def _box(base: str, value: str) -> list[tuple[str, str]]:
    parts = value.split()
    if len(parts) == 1:
        return [(base, parts[0])]
    if len(parts) == 2:
        return [(f"{base}-y", parts[0]), (f"{base}-x", parts[1])]
    if len(parts) == 3:
        return [(f"{base}-top", parts[0]), (f"{base}-x", parts[1]), (f"{base}-bottom", parts[2])]
    if len(parts) == 4:
        if parts[0] == parts[2] and parts[1] == parts[3]:
            return [(f"{base}-y", parts[0]), (f"{base}-x", parts[1])]
        return [(f"{base}-{s}", p) for s, p in zip(("top", "right", "bottom", "left"), parts)]
    return [(base, value)]


_TIME = re.compile(r"^-?\d*\.?\d+m?s$")
_LENGTHY = re.compile(r"^-?\d*\.?\d+(?:px|rem|em|%)?$|^thin$|^medium$|^thick$")


def normalize(name: str, value: str, variant: str = "") -> list[Decl]:
    """One CSS declaration → its declarations on the shared vocabulary."""
    raw = f"{name}: {value}"
    if name.startswith("--"):
        return []
    if name in ("padding", "margin"):
        return [_make(Axis.SPACE, p, v, variant, raw) for p, v in _box(name, value)]
    if name == "border":
        out = []
        for part in value.split():
            if _LENGTHY.match(part):
                out.append(_make(Axis.SHAPE, "border", part, variant, raw))
            elif _COLORISH.match(part) or part.startswith("var("):
                out.append(_make(Axis.COLOR, "border-color", part, variant, raw))
        return out
    if name in ("border-top", "border-bottom", "border-left", "border-right",
                "border-block", "border-inline"):
        axis_prop = PROPS[name][1]
        out = []
        for part in value.split():
            if _LENGTHY.match(part):
                out.append(_make(Axis.SHAPE, axis_prop, part, variant, raw))
            elif _COLORISH.match(part):
                out.append(_make(Axis.COLOR, "border-color", part, variant, raw))
        return out
    if name in ("background", "background-color") and name == "background":
        if "gradient(" in value or "url(" in value:
            return [Decl(Axis.MATERIAL, "background-image", value,
                         Origin.TOKEN if _VAR.search(value) else Origin.LITERAL, variant, raw)]
        m = _COLORISH.search(value)
        token = m.group() if m else value.split()[0]
        if m and m.group().startswith("var("):
            end = value.find(")", m.start())
            token = value[m.start():end + 1]
        elif m and m.group().endswith("("):
            end = value.find(")", m.start())
            token = value[m.start():end + 1]
        return [_make(Axis.COLOR, "background", token, variant, raw)]
    if name == "font":
        out = []
        for part in value.replace("/", " ").split():
            if re.match(r"^\d*\.?\d+(px|rem|em)$", part):
                out.append(_make(Axis.TYPE, "font-size", part, variant, raw))
                break
        return out
    if name in ("transition", "animation"):
        out = []
        for part in value.replace(",", " ").split():
            if _TIME.match(part):
                out.append(_make(Axis.MOTION, "duration", part, variant, raw))
                break
        m = re.search(r"cubic-bezier\([^)]*\)|\bease(?:-in-out|-in|-out)?\b|\blinear\b", value)
        if m:
            out.append(_make(Axis.MOTION, "easing", m.group(), variant, raw))
        if name == "transition":
            first = value.split()[0] if value.split() else value
            out.append(Decl(Axis.MOTION, "transition", first.rstrip(","), Origin.DEFAULT
                            if first in ("all", "color", "opacity", "transform") else Origin.LITERAL,
                            variant, raw))
        return out
    if name == "inset":
        return [_make(Axis.LAYOUT, "inset", value, variant, raw)]
    if name == "border-radius":
        return [_make(Axis.SHAPE, "radius", value.split()[0], variant, raw)]
    hit = PROPS.get(name)
    if hit is None:
        return []
    axis, prop = hit
    if prop == "background-image" and value == "none":
        return []
    return [_make(axis, prop, value, variant, raw)]


_PAIRS = (("padding-top", "padding-bottom", "padding-block"),
          ("padding-left", "padding-right", "padding-inline"),
          ("margin-top", "margin-bottom", "margin-block"),
          ("margin-left", "margin-right", "margin-inline"))


def rule_decls(decls: list[tuple[str, str]], variant: str = "") -> list[Decl]:
    """A rule's declarations, folding equal side pairs into one decision.

    ``padding-top: 2.5rem; padding-bottom: 2.5rem`` is ``py-10`` written twice.
    """
    d = {k: v for k, v in decls}
    items = list(decls)
    for a, b, joint in _PAIRS:
        if a in d and b in d and d[a] == d[b]:
            items = [(k, v) for k, v in items if k not in (a, b)] + [(joint, d[a])]
    out: list[Decl] = []
    for k, v in items:
        out.extend(normalize(k, v, variant))
    return out


# ------------------------------------------------------------ selectors

_PSEUDO = re.compile(r"::?[\w-]+(?:\([^)]*\))?")
_COMPOUND = re.compile(r"^(?P<tag>[a-zA-Z][\w-]*|\*)?(?P<rest>(?:[.#][\w-]+)*)$")
_DARK = re.compile(r"\.dark\b|\[data-theme=['\"]?dark|\[data-mode=['\"]?dark", re.I)


@dataclass(frozen=True)
class Compound:
    tag: str
    classes: tuple[str, ...]
    ident: str

    def matches(self, el: Element, classes: set[str]) -> bool:
        if self.tag and self.tag != "*" and el.tag.lower() != self.tag.lower():
            return False
        if self.ident and el.attr("id") != self.ident:
            return False
        return all(c in classes for c in self.classes)


@dataclass(frozen=True)
class Selector:
    target: Compound
    ancestors: tuple[Compound, ...]
    variant: str


def _compound(text: str) -> Compound | None:
    text = text.strip()
    if not text or "[" in text:
        return None
    m = _COMPOUND.match(text)
    if m is None:
        return None
    rest = m.group("rest") or ""
    classes = tuple(re.findall(r"\.([\w-]+)", rest))
    ids = re.findall(r"#([\w-]+)", rest)
    tag = (m.group("tag") or "")
    if not tag and not classes and not ids:
        return None
    return Compound(tag, classes, ids[0] if ids else "")


def compile_selector(sel: str, media: str = "") -> list[Selector]:
    """Selector text → matchable selectors. Unmatchable parts are dropped."""
    out: list[Selector] = []
    for part in _split_commas(sel):
        if "::" in part:
            continue
        variant = []
        if _DARK.search(part) or "prefers-color-scheme: dark" in media.replace("  ", " "):
            variant.append("dark")
            part = _DARK.sub("", part)
        if media and "dark" not in variant:
            variant.append("md" if "min-width" in media else "media")
        pseudos = _PSEUDO.findall(part)
        for p in pseudos:
            name = p.lstrip(":").split("(")[0]
            if name in ("hover", "focus", "focus-visible", "focus-within", "active", "disabled"):
                variant.append(name.replace("focus-visible", "focus"))
        clean = _PSEUDO.sub("", part)
        clean = re.sub(r"\s*[>+~]\s*", " ", clean).strip()
        pieces = clean.split()
        if not pieces:
            if part.strip().startswith(":root") or part.strip() in ("html", "body"):
                continue
            continue
        target = _compound(pieces[-1])
        if target is None:
            continue
        ancestors = tuple(c for c in (_compound(p) for p in pieces[:-1]) if c is not None)
        out.append(Selector(target, ancestors, ":".join(variant)))
    return out


class RuleIndex:
    """Rules indexed by the class, tag or id their target compound needs."""

    def __init__(self) -> None:
        self.by_class: dict[str, list[tuple[Selector, list[Decl]]]] = {}
        self.by_tag: dict[str, list[tuple[Selector, list[Decl]]]] = {}
        self.by_id: dict[str, list[tuple[Selector, list[Decl]]]] = {}

    def add(self, rule: Rule) -> None:
        for sel in compile_selector(rule.selector, rule.media):
            decls = rule_decls(rule.decls, sel.variant)
            if not decls:
                continue
            entry = (sel, decls)
            t = sel.target
            if t.classes:
                self.by_class.setdefault(t.classes[0], []).append(entry)
            elif t.ident:
                self.by_id.setdefault(t.ident, []).append(entry)
            elif t.tag and t.tag != "*":
                self.by_tag.setdefault(t.tag.lower(), []).append(entry)

    def __bool__(self) -> bool:
        return bool(self.by_class or self.by_tag or self.by_id)

    def match(self, els: list[Element], idx: int, classes: list[str]) -> list[Decl]:
        el = els[idx]
        cls = set(classes)
        cands: list[tuple[Selector, list[Decl]]] = []
        for c in cls:
            cands.extend(self.by_class.get(c, ()))
        ident = el.attr("id")
        if ident:
            cands.extend(self.by_id.get(ident, ()))
        cands.extend(self.by_tag.get(el.tag.lower(), ()))
        out: list[Decl] = []
        seen: set[int] = set()
        for sel, decls in cands:
            if id(decls) in seen or not sel.target.matches(el, cls):
                continue
            if sel.ancestors and not _ancestors_match(els, idx, sel.ancestors):
                continue
            seen.add(id(decls))
            out.extend(decls)
        return out


def _ancestors_match(els: list[Element], idx: int, ancestors: tuple[Compound, ...]) -> bool:
    need = list(ancestors)
    p = els[idx].parent
    while need and p >= 0:
        el = els[p]
        if need[-1].matches(el, set(el.classes) | set(el.module_classes)):
            need.pop()
        p = el.parent
    return not need


_PROP_AXIS = (
    (re.compile(r"colou?r|ink|paper|surface|shell|accent|brand|\bbg\b|-bg|fg|rule|muted|primary|secondary"), Axis.COLOR),
    (re.compile(r"text|font|leading|tracking|type|line-height|letter"), Axis.TYPE),
    (re.compile(r"radius|rounded|corner|border-width"), Axis.SHAPE),
    (re.compile(r"shadow|elev|depth|blur|opacity"), Axis.MATERIAL),
    (re.compile(r"ease|duration|motion|transition|delay|animate"), Axis.MOTION),
    (re.compile(r"measure|container|width|column|grid|max-w"), Axis.LAYOUT),
    (re.compile(r"space|spacing|gap|band|pad|margin|gutter|rhythm|inset|section|stack"), Axis.SPACE),
)


def custom_decl(name: str, value: str) -> Decl | None:
    """A custom property *definition* is a token: someone named a value.

    Its axis is read from its name (``--color-ink``, ``--band-open``) and,
    failing that, from its value. Unclassifiable names are dropped.
    """
    low = name.lower()
    if low.startswith(("--tw-", "--un-", "--vp-c-", "--docsearch")):
        return None
    axis = next((a for pat, a in _PROP_AXIS if pat.search(low)), None)
    if axis is None and _COLORISH.search(value):
        axis = Axis.COLOR
    if axis is None:
        return None
    return Decl(axis, low, value.strip(), Origin.TOKEN, "", f"{name}: {value}")
