"""The project's own Tailwind config: which scale keys it redefined.

A project that writes its own ``fontSize.lg`` gets credit for ``text-lg``;
``text-4xl`` beside it stays a default. Read from ``tailwind.config.*`` (v3) and
from ``@theme { … }`` blocks (v4). The config is evaluated by a tolerant
object-literal reader, never executed — a value it cannot read is skipped.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from .lexer import skip_balanced, skip_block_comment, skip_line_comment, skip_string

# config section → the normalized props whose keys it defines
SECTIONS: dict[str, tuple[str, ...]] = {
    "colors": ("color", "background", "border-color", "ring-color", "divide-color",
               "outline-color", "gradient-from", "gradient-via", "gradient-to", "fill",
               "stroke", "accent-color", "decoration-color", "shadow-color",
               "placeholder-color", "caret-color", "ring-offset-color"),
    "textColor": ("color",), "backgroundColor": ("background",), "borderColor": ("border-color",),
    "fontSize": ("font-size",), "fontFamily": ("font-family",), "fontWeight": ("font-weight",),
    "lineHeight": ("line-height",), "letterSpacing": ("letter-spacing",),
    "spacing": ("padding", "padding-x", "padding-y", "padding-top", "padding-right",
                "padding-bottom", "padding-left", "margin", "margin-x", "margin-y",
                "margin-top", "margin-right", "margin-bottom", "margin-left", "gap", "gap-x",
                "gap-y", "space-x", "space-y", "width", "height", "size", "max-height",
                "min-height", "inset", "top", "left", "right", "bottom", "translate-x",
                "translate-y", "flex-basis"),
    "borderRadius": ("radius",), "boxShadow": ("shadow",), "maxWidth": ("max-width",),
    "transitionDuration": ("duration",), "transitionTimingFunction": ("easing",),
    "animation": ("animation",), "opacity": ("opacity",), "dropShadow": ("drop-shadow",),
}
# v4 @theme namespace → section
NAMESPACES: list[tuple[str, str]] = sorted([
    ("--color-", "colors"), ("--text-", "fontSize"), ("--font-weight-", "fontWeight"),
    ("--font-", "fontFamily"), ("--leading-", "lineHeight"), ("--tracking-", "letterSpacing"),
    ("--spacing-", "spacing"), ("--radius-", "borderRadius"), ("--shadow-", "boxShadow"),
    ("--container-", "maxWidth"), ("--ease-", "transitionTimingFunction"),
    ("--animate-", "animation"), ("--drop-shadow-", "dropShadow"),
], key=lambda t: -len(t[0]))
_CORNER = re.compile(r"^radius-")


@dataclass(eq=False)
class Theme:
    """Keys the project defined, per normalized prop. Hashable by identity."""

    keys: dict[str, set[str]] = field(default_factory=dict)
    # section → {key: raw value}, for colour hues and for the derived system
    values: dict[str, dict[str, str]] = field(default_factory=dict)
    sources: list[str] = field(default_factory=list)
    # colour keys whose value is a colour the framework already ships: a
    # `primary` that is indigo under another name is still indigo
    stock_alias: set[str] = field(default_factory=set)

    def __hash__(self) -> int:
        return id(self)

    def add(self, section: str, key: str, value: str) -> None:
        props = SECTIONS.get(section)
        if not props or not key:
            return
        key = key[:-8] if key.endswith("-DEFAULT") else key
        self.values.setdefault(section, {})[key] = value
        if _restates(section, props[0], key, value):
            # Writing the framework's own value under the framework's own key
            # (or a shipped colour under a new name) is not a decision.
            if props[0] == "color":
                self.stock_alias.add(key)
            return
        for p in props:
            self.keys.setdefault(p, set()).add(key)

    def defines(self, prop: str, key: str) -> bool:
        if _CORNER.match(prop):
            prop = "radius"
        elif prop.startswith("border-") and prop != "border-color":
            return False
        keys = self.keys.get(prop)
        return bool(keys) and key in keys

    def section_of(self, prop: str) -> str | None:
        if _CORNER.match(prop):
            prop = "radius"
        for name, props in SECTIONS.items():
            if prop in props and name in self.values:
                return name
        return None

    def __bool__(self) -> bool:
        return bool(self.keys)


def _restates(section: str, prop: str, key: str, value: str) -> bool:
    from ..model import Axis
    from .values import stock_hex, stock_key

    first = value.strip().strip("[]").split(",")[0].strip().strip("'\"")
    if prop == "color" or section in ("textColor", "backgroundColor", "borderColor"):
        return stock_hex(first)
    return stock_key(Axis.TYPE, prop, first) == key


# ----------------------------------------------------------------- JS objects


def _skip_ws(text: str, i: int) -> int:
    n = len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif text.startswith("//", i):
            i = skip_line_comment(text, i)
        elif text.startswith("/*", i):
            i = skip_block_comment(text, i)
        else:
            break
    return i


_KEY = re.compile(r"[A-Za-z_$][\w$-]*|\d+(?:\.\d+)?")


def read_object(text: str, i: int) -> tuple[dict, int]:
    """Read the object literal at ``text[i] == '{'``. Unknown values are strings."""
    out: dict = {}
    n = len(text)
    i += 1
    while i < n:
        i = _skip_ws(text, i)
        if i >= n:
            break
        c = text[i]
        if c == "}":
            return out, i + 1
        if c == ",":
            i += 1
            continue
        if text.startswith("...", i):
            i = _skip_value(text, i + 3)
            continue
        if c in "\"'`":
            j = skip_string(text, i)
            key = text[i + 1:j - 1]
            i = j
        elif c == "[":
            i = skip_balanced(text, i)
            key = ""
        else:
            m = _KEY.match(text, i)
            if m is None:
                i += 1
                continue
            key = m.group()
            i = m.end()
        i = _skip_ws(text, i)
        if i < n and text[i] == "(":            # method shorthand
            i = skip_balanced(text, i)
            i = _skip_ws(text, i)
            if i < n and text[i] == "{":
                i = skip_balanced(text, i)
            continue
        if i < n and text[i] == ":":
            i = _skip_ws(text, i + 1)
            value, i = read_value(text, i)
            if key:
                out[key] = value
        elif key:
            out[key] = key                      # shorthand property
    return out, n


def read_value(text: str, i: int):
    n = len(text)
    if i >= n:
        return "", n
    c = text[i]
    if c == "{":
        return read_object(text, i)
    if c == "[":
        end = skip_balanced(text, i)
        items = []
        j = i + 1
        while j < end - 1:
            j = _skip_ws(text, j)
            if j >= end - 1:
                break
            v, j = read_value(text, j)
            items.append(v)
            j = _skip_ws(text, j)
            if j < n and text[j] == ",":
                j += 1
            elif j < end - 1:
                j = _skip_value(text, j)
        return items, end
    if c in "\"'`":
        j = skip_string(text, i)
        return text[i + 1:j - 1], j
    j = _skip_value(text, i)
    return text[i:j].strip(), j


def _skip_value(text: str, i: int) -> int:
    n = len(text)
    while i < n:
        c = text[i]
        if c in "{([":
            i = skip_balanced(text, i)
            continue
        if c in "\"'`":
            i = skip_string(text, i)
            continue
        if c in ",}]":
            return i
        i += 1
    return n


def _flatten(prefix: str, value, out: dict[str, str]) -> None:
    if isinstance(value, dict):
        for k, v in value.items():
            key = f"{prefix}-{k}" if prefix else str(k)
            if k == "DEFAULT":
                key = prefix
            _flatten(key, v, out)
    elif isinstance(value, list):
        out[prefix] = str(value[0]) if value else ""
    else:
        out[prefix] = str(value)


_THEME_KEY = re.compile(r"\btheme\s*:\s*\{")


def read_config(text: str, theme: Theme, source: str) -> None:
    """Fold a ``tailwind.config.*`` into ``theme``."""
    m = _THEME_KEY.search(text)
    if m is None:
        return
    obj, _ = read_object(text, m.end() - 1)
    layers = [obj]
    extend = obj.get("extend")
    if isinstance(extend, dict):
        layers.append(extend)
    found = False
    for layer in layers:
        for section, value in layer.items():
            if section not in SECTIONS or not isinstance(value, dict):
                continue
            flat: dict[str, str] = {}
            _flatten("", value, flat)
            for key, raw in flat.items():
                theme.add(section, key, raw)
                found = True
    if found:
        theme.sources.append(source)


_THEME_BLOCK = re.compile(r"@theme\b[^{]*\{")
_DECL = re.compile(r"(--[\w-]+)\s*:\s*([^;}]+)")


def read_theme_css(text: str, theme: Theme, source: str) -> None:
    """Fold v4 ``@theme { --color-brand-500: … }`` blocks into ``theme``."""
    found = False
    for m in _THEME_BLOCK.finditer(text):
        end = skip_balanced(text, m.end() - 1)
        for d in _DECL.finditer(text, m.end(), end):
            name, value = d.group(1), d.group(2).strip()
            for prefix, section in NAMESPACES:
                if name.startswith(prefix):
                    key = name[len(prefix):]
                    if "--" in key:                 # --text-lg--line-height
                        break
                    if value.strip() == "initial":
                        break
                    theme.add(section, key, value)
                    found = True
                    break
    if found:
        theme.sources.append(source)
