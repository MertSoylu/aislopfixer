"""Write a derived system out as code the project can use.

One stylesheet holds the tokens twice: inside ``@theme``, which Tailwind v4
reads to generate ``bg-accent`` and ``py-band-open``, and inside ``:root``,
which plain CSS and Tailwind v3 read. Duplicating them makes the file correct
without the tool having to be right about the stack, and an unknown at-rule is
inert in a browser rather than an error.

Tailwind v3 also needs the names in its config, so a ``theme.extend`` module is
written next to it. The user's own ``tailwind.config`` is deliberately not
patched: it often carries plugins and computed values, and a rewrite that
breaks a build is worse than one line of instructions.
"""

from __future__ import annotations

import os
import re
from dataclasses import dataclass

from ..engine.files import SYSTEM_MARKER as MARKER
from .derive import System, first_family
CSS_NAME = "design-system.css"
JS_NAME = "design-system.theme.cjs"

_V4 = re.compile(r"""@import\s+["']tailwindcss["'][^;\n]*;?""")
_V3 = re.compile(r"@tailwind\s+base\s*;?")
_CONFIG = ("tailwind.config.js", "tailwind.config.ts", "tailwind.config.cjs", "tailwind.config.mjs")


@dataclass
class Target:
    """Where the token file goes and how the project loads it."""

    flavor: str                 # "v4" | "v3" | "none"
    css_path: str               # project-relative path of the token stylesheet
    entry: str = ""             # stylesheet that will @import it, if any
    js_path: str = ""           # v3 theme module
    exists: bool = False        # a file of that name is already there

    @property
    def import_line(self) -> str:
        rel = os.path.relpath(self.css_path, os.path.dirname(self.entry) or ".").replace("\\", "/")
        if not rel.startswith("."):
            rel = "./" + rel
        return f'@import "{rel}";'


def locate(root: str, texts: dict[str, str]) -> Target:
    """Decide where the system lives. ``texts`` is every stylesheet by path."""
    for path in sorted(texts, key=lambda p: (p.count("/"), p)):
        if _V4.search(texts[path][:8000]):
            return _target(root, "v4", path)
    for path in sorted(texts, key=lambda p: (p.count("/"), p)):
        if _V3.search(texts[path][:8000]):
            return _target(root, "v3", path)
    if any(os.path.exists(os.path.join(root, n)) for n in _CONFIG):
        return _target(root, "v3", "")
    return _target(root, "none", "")


def _target(root: str, flavor: str, entry: str) -> Target:
    folder = os.path.dirname(entry)
    name = CSS_NAME
    css = f"{folder}/{name}" if folder else name
    full = os.path.join(root, css)
    if os.path.exists(full) and not _ours(full):
        name = "design-system.aislopfixer.css"
        css = f"{folder}/{name}" if folder else name
    js = JS_NAME if flavor == "v3" else ""
    return Target(flavor, css, entry, js, os.path.exists(os.path.join(root, css)))


def _ours(path: str) -> bool:
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            return MARKER in fh.read(400)
    except OSError:
        return False


def token_pairs(system: System) -> list[tuple[str, str, str]]:
    """``(group, custom property, value)`` in Tailwind v4 theme namespaces, so
    ``--color-accent`` is ``bg-accent`` with no further configuration."""
    out: list[tuple[str, str, str]] = []
    groups = (("color", "color", system.colors), ("font family", "font", system.families),
              ("type scale", "text", system.sizes), ("leading", "leading", system.leading),
              ("tracking", "tracking", system.tracking))
    for label, ns, values in groups:
        out += [(label, f"--{ns}-{k}", v) for k, v in values.items()]
    out += [("band rhythm", f"--spacing-band-{k}", v) for k, v in system.bands.items()]
    for label, ns, values in (("measure", "container", system.measures),
                              ("radius", "radius", system.radii),
                              ("elevation", "shadow", system.shadows),
                              ("easing", "ease", system.easings),
                              ("duration", "duration", system.durations)):
        out += [(label, f"--{ns}-{k}", v) for k, v in values.items()]
    return out


def token_css(system: System) -> str:
    pairs = token_pairs(system)
    a = system.archetype
    head = [
        f"/* {MARKER}",
        f"   Archetype: {a.name} — {a.note}",
        f"   Type: {first_family(system.families['display'])} / {first_family(system.families['body'])}, "
        f"ratio {a.ratio}",
        f"   Accent: {system.colors['accent']} ({system.accent_hue:.0f}°, "
        f"{'kept from the project' if system.inherited_hue else 'derived'})",
        "",
    ]
    head += [f"   · {rule}" for rule in system.doctrine("en")]
    head += ["",
             "   Generated and reproducible: the same project always derives the same",
             "   system. Edit the values freely; the class names are what the rewrite uses. */",
             "", "@theme {"]
    body = _block(pairs)
    return "\n".join(head + body + ["}", "", "/* The same values for plain CSS and Tailwind v3. */",
                                    ":root {"] + body + ["}", ""])


def _block(pairs: list[tuple[str, str, str]]) -> list[str]:
    out: list[str] = []
    group = ""
    for label, prop, value in pairs:
        if label != group:
            if out:
                out.append("")
            out.append(f"  /* {label} */")
            group = label
        out.append(f"  {prop}: {value};")
    return out


def theme_js(system: System) -> str:
    """Tailwind v3 ``theme.extend`` mirroring the token file through ``var()``."""
    def obj(values: dict[str, str], ns: str, prefix: str = "") -> str:
        return "\n".join(f"    '{prefix}{k}': 'var(--{ns}-{prefix}{k})'," for k in values)

    sections = (("colors", system.colors, "color", ""), ("fontFamily", system.families, "font", ""),
                ("fontSize", system.sizes, "text", ""), ("lineHeight", system.leading, "leading", ""),
                ("letterSpacing", system.tracking, "tracking", ""),
                ("spacing", system.bands, "spacing", "band-"),
                ("maxWidth", system.measures, "container", ""),
                ("borderRadius", system.radii, "radius", ""), ("boxShadow", system.shadows, "shadow", ""),
                ("transitionTimingFunction", system.easings, "ease", ""),
                ("transitionDuration", system.durations, "duration", ""))
    body = "".join(f"  {name}: {{\n{obj(values, ns, prefix)}\n  }},\n"
                   for name, values, ns, prefix in sections)
    return (f"// {MARKER} — Tailwind v3 theme extension.\n"
            f"// In tailwind.config.js:  theme: {{ extend: require('./{JS_NAME}') }}\n"
            f"// The values live in {CSS_NAME}; this file only names them.\n"
            "module.exports = {\n" + body + "};\n")


def files(system: System, target: Target) -> dict[str, str]:
    """``{project-relative path: text}`` for everything the system writes."""
    out = {target.css_path: token_css(system)}
    if target.js_path:
        out[target.js_path] = theme_js(system)
    return out


def wiring_hint(target: Target, tailwind: bool = False) -> str:
    """What the user still has to do by hand, if anything (English)."""
    if target.flavor == "none" and tailwind:
        return (f'import {target.css_path} right after @import "tailwindcss" in your main '
                f"stylesheet, so Tailwind generates the token classes")
    if target.flavor == "v4" and target.entry:
        return ""
    if target.flavor == "v3":
        hint = f"tailwind.config: theme: {{ extend: require('./{target.js_path}') }}"
        if not target.entry:
            hint += f" and load {target.css_path} on every page"
        return hint
    return f'add <link rel="stylesheet" href="/{target.css_path}"> to every page\'s <head>'
