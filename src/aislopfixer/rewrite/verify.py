"""Check the rewrite's output, not just that it ran.

* :func:`class_only` — the structural promise. Both versions of every edited
  markup file are parsed again and compared element by element: tag, attribute
  names, text. Only class values may differ. The wiring line that loads the
  token file is excluded, not tolerated: an invariant with a carve-out inside it
  proves nothing.
* :func:`nonsense` — the semantic one. The same class twice, a breakpoint
  variant that repeats its own base, two values fighting over one property.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ..engine.parse.classes import CLASS_ATTRS
from ..engine.parse.markup import parse_markup
from .apply import Result
from .classmap import keyed
from .plan import Plan

_UNSAFE = set("\"'`{}<>\\$")
_MARKUP_LANG = {".html": "html", ".htm": "html", ".vue": "vue", ".svelte": "svelte", ".astro": "astro",
                ".jsx": "jsx", ".tsx": "jsx", ".js": "jsx", ".ts": "jsx", ".mdx": "mdx"}


@dataclass
class Check:
    structural: list[str] = field(default_factory=list)   # files whose tree changed
    unsafe: list[str] = field(default_factory=list)       # edits that could escape a string
    nonsense: list[str] = field(default_factory=list)     # "path:line: reason"

    @property
    def ok(self) -> bool:
        return not self.structural and not self.unsafe


def _lang(path: str) -> str | None:
    for ext, lang in _MARKUP_LANG.items():
        if path.endswith(ext):
            return lang
    return None


def _shape(text: str, lang: str) -> list[tuple]:
    m = parse_markup(text, lang)
    out = []
    for el in m.elements:
        names = tuple(sorted(n for n in el.attrs if n not in CLASS_ATTRS))
        out.append((el.tag, el.parent, names, el.text.strip()))
    return out


def class_only(plan: Plan, result: Result) -> list[str]:
    bad = []
    wired = {e.path for e in plan.edits if e.wiring}
    for path, after in result.after.items():
        raw = result.before.get(path)
        lang = _lang(path)
        if raw is None or lang is None or path in wired:
            continue
        if _shape(raw.text, lang) != _shape(after, lang):
            bad.append(path)
    return bad


def unsafe(plan: Plan) -> list[str]:
    out = []
    for e in plan.class_edits:
        added = set(e.new.split()) - set(e.old.split())
        if any(set(t) & _UNSAFE for t in added):
            out.append(f"{e.path}:{e.line}")
    return out


def nonsense_of(tokens: list[str]) -> list[str]:
    out = []
    for t, n in Counter(tokens).items():
        if n > 1:
            out.append(f"duplicate {t}")
    keys = {t: keyed(t) for t in tokens}
    base: dict[str, set[str]] = {}
    seen: dict[tuple[str, str], str] = {}
    for t, k in keys.items():
        if k is None:
            continue
        variant, prop, value = k
        if not variant:
            base.setdefault(prop, set()).add(value)
        other = seen.get((variant, prop))
        if other is not None and keys[other][2] != value:
            out.append(f"{other} vs {t}")
        seen[(variant, prop)] = t
    for t, k in keys.items():
        if k is not None and k[0] and k[0].split(":")[0] in ("sm", "md", "lg", "xl", "2xl") \
                and k[2] in base.get(k[1], ()) and len(base.get(k[1], ())) == 1:
            out.append(f"{t} repeats its base")
    return out


def nonsense(plan: Plan) -> list[str]:
    out = []
    for e in plan.class_edits:
        for reason in nonsense_of(e.new.split()):
            out.append(f"{e.path}:{e.line}: {reason}")
    return out


def check(plan: Plan, result: Result) -> Check:
    return Check(class_only(plan, result), unsafe(plan), nonsense(plan))
