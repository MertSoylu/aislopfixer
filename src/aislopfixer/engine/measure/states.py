"""State coverage: a half-finished dark mode, uneven focus styling.

A coverage measure only speaks about a *claim*. A project with no ``dark:``
anywhere has declined the mode, and declining is a decision. Both measures
also stand down when a stylesheet does the work (``.dark``, ``:focus-visible``),
because counting utilities there would measure the authoring style, not the
design. Reads the authored tree: a ``dark:`` written once on a component
covers every place it renders.
"""

from __future__ import annotations

import re

from ..model import Axis, Evidence, Finding
from . import Context, Result

_INTERACTIVE = frozenset({"a", "button", "input", "select", "textarea", "summary"})
_CSS_DARK = re.compile(r"\.dark\b|prefers-color-scheme:\s*dark|\[data-theme=.?dark", re.I)
_CSS_FOCUS = re.compile(r":focus-visible|:focus\b")


def measure(ctx: Context) -> Result:
    res = Result()
    css = " ".join(d.text for d in ctx.project.docs if d.lang == "css") + " ".join(
        d.text for d in ctx.docs if "<style" in d.text)
    if not _CSS_DARK.search(css):
        _dark(ctx, res)
    if not _CSS_FOCUS.search(css):
        _focus(ctx, res)
    return res


def _dark(ctx: Context, res: Result) -> None:
    colored = []
    covered = 0
    darks = 0
    for doc in ctx.docs:
        for el in doc.elements:
            base = [d for d in el.decls if d.axis is Axis.COLOR and not d.variant
                    and d.prop in ("background", "color", "border-color")]
            dark = [d for d in el.decls if d.axis is Axis.COLOR and "dark" in d.variant.split(":")]
            darks += len(dark)
            if not base:
                continue
            props_dark = {d.prop for d in dark}
            ok = all(d.prop in props_dark for d in base if d.prop in ("background", "color"))
            if ok:
                covered += 1
            else:
                colored.append((doc, el))
    total = covered + len(colored)
    if darks < 3 or total < 4:
        return
    share = covered / total
    if share < 0.85:
        res.findings.append(Finding(
            id="color.partial_dark", axis=Axis.COLOR, severity=round(0.4 + (1 - share) * 0.4, 3),
            stat=f"{covered}/{total}", params={"covered": covered, "total": total,
                                               "missing": len(colored)},
            evidence=[Evidence(d.path, el.line, f"<{el.tag}> {' '.join(el.classes[:8])}")
                      for d, el in colored[:6]]))


def _focus(ctx: Context, res: Result) -> None:
    """Controls with a focus style of their own, and those whose ring was removed."""
    every = []
    focused = 0
    stripped = []
    for doc in ctx.docs:
        for el in doc.elements:
            if not (el.tag in _INTERACTIVE or el.attr("role") == "button" or "tabindex" in el.attrs):
                continue
            states = {v for d in el.decls for v in d.variant.split(":") if v}
            has_focus = bool(states & {"focus", "focus-visible", "focus-within"})
            every.append((doc, el))
            if has_focus:
                focused += 1
            elif any(c.endswith("outline-none") or c.endswith("outline-hidden") for c in el.classes):
                stripped.append((doc, el))
    if not every:
        return
    share = focused / len(every)
    partial = focused and len(every) >= 3 and share < 0.7
    if partial or stripped:
        missing = stripped or [(d, e) for d, e in every if not any(
            "focus" in v for x in e.decls for v in x.variant.split(":"))]
        res.findings.append(Finding(
            id="color.partial_focus", axis=Axis.COLOR, severity=round(min(1.0, 0.5 + (1 - share) / 2), 3),
            stat=f"{focused}/{len(every)}", params={"covered": focused, "total": len(every),
                                                   "stripped": len(stripped)},
            evidence=[Evidence(d.path, el.line, f"<{el.tag}> {' '.join(el.classes[:8])}")
                      for d, el in missing[:6]]))
