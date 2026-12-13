"""Component definitions, imports, CSS Modules and styled-components.

A JSX component is a top-level ``function Name(…)`` or ``const Name = (…) =>``;
its markup is every element in its span whose parent lies outside it. A
single-file component (``.vue``, ``.svelte``, ``.astro``) is named after its
file. ``const Card = styled.div`…``` is a component with a known host tag and
known declarations and no markup at all.
"""

from __future__ import annotations

import os
import re

from ..model import ComponentDef, Decl, Document
from .css import normalize, parse_css
from .lexer import skip_template

_IMPORT = re.compile(
    r"""import\s+(?:type\s+)?(?P<what>[\w$*\s{},]+?)\s+from\s+['"](?P<spec>[^'"]+)['"]""")
_SIDE_IMPORT = re.compile(r"""(?:import|@import)\s+(?:url\()?['"](?P<spec>[^'"]+\.(?:css|scss|pcss))['"]""")
_FUNC = re.compile(r"^[ \t]*(?:export\s+)?(?:default\s+)?(?:async\s+)?function\s*\*?\s*([A-Z][\w$]*)\s*[(<]",
                   re.M)
_ARROW = re.compile(
    r"^[ \t]*(?:export\s+)?(?:const|let|var)\s+([A-Z][\w$]*)\s*(?::[^=\n]{0,200})?=\s*"
    r"(?!styled\b)(?:React\.)?(?:memo|forwardRef)?\s*\(?\s*(?:async\s*)?(?:\(|[a-z_$][\w$]*\s*=>|function\b)",
    re.M)
_DEFAULT_ANON = re.compile(r"^[ \t]*export\s+default\s+(?:async\s+)?(?:function\s*\(|\()", re.M)
_STYLED = re.compile(
    r"(?:const|let|var)\s+([A-Z][\w$]*)\s*(?::[^=]{0,80})?=\s*styled"
    r"(?:\.(?P<tag>[a-z][\w]*)|\(\s*(?P<base>['\"]?[\w$.]+['\"]?)\s*\))"
    r"(?:\s*\.attrs\s*\([^`]*?\))?\s*(?:<[^`]*?>)?\s*`")
_INTERP = re.compile(r"\$\{")


def read_imports(doc: Document, code: str) -> None:
    for m in _IMPORT.finditer(code):
        spec = m.group("spec")
        what = m.group("what")
        if re.search(r"\.module\.(?:css|scss|sass|less)$", spec):
            name = what.split(",")[0].strip().replace("* as ", "")
            if name:
                doc.module_imports[name] = spec
            continue
        if spec.endswith((".css", ".scss", ".pcss")):
            doc.stylesheets.append(spec)
            continue
        default, _, named = what.partition("{")
        default = default.strip().rstrip(",").strip()
        if default and default != "*" and re.fullmatch(r"[\w$]+", default):
            doc.imports[default] = spec
        for part in named.rstrip("}").split(","):
            part = part.strip()
            if not part:
                continue
            src, _, local = part.partition(" as ")
            doc.imports[(local or src).strip()] = spec
    for m in _SIDE_IMPORT.finditer(code):
        if ".module." not in m.group("spec"):
            doc.stylesheets.append(m.group("spec"))


def component_name(path: str) -> str:
    stem = os.path.splitext(os.path.basename(path))[0]
    if stem in ("index", "+page", "+layout", "page", "layout"):
        stem = os.path.basename(os.path.dirname(path)) or stem
    parts = re.split(r"[-_.\s+]+", stem)
    return "".join(p[:1].upper() + p[1:] for p in parts if p)


_PARAM_OBJ = re.compile(r"\(\s*\{([^{}()]*)\}")
_SVELTE_PROP = re.compile(r"\bexport\s+let\s+([A-Za-z_$][\w$]*)")
_SVELTE_RUNES = re.compile(r"let\s*\{([^{}]*)\}\s*=\s*\$props\(\)")
_VUE_PROPS = re.compile(r"defineProps\s*(?:<\s*\{([^{}]*)\}\s*>\s*\(\s*\)|\(\s*\{([^{}]*)\})")
_VUE_ARRAY = re.compile(r"defineProps\s*\(\s*\[([^\]]*)\]")


def _names(body: str) -> tuple[str, ...]:
    """``tone, size = "md", ...rest`` → ("tone", "size")."""
    out = []
    for part in body.split(","):
        part = part.strip()
        if not part or part.startswith("..."):
            continue
        m = re.match(r"([A-Za-z_$][\w$]*)\s*\??\s*[:=]?", part)
        if m:
            out.append(m.group(1))
    return tuple(out)


def _params(text: str, start: int, end: int, lang: str) -> tuple[str, ...]:
    """The prop names a component declares, so an absent one reads as undefined."""
    if lang == "jsx":
        m = _PARAM_OBJ.search(text, start, min(end, start + 400))
        if m and "=>" not in text[start:m.start()] and "{" not in text[start:m.start()]:
            return _names(m.group(1))
        return ()
    if lang == "svelte":
        names = list(_SVELTE_PROP.findall(text))
        for m in _SVELTE_RUNES.finditer(text):
            names.extend(_names(m.group(1)))
        return tuple(names)
    if lang == "vue":
        m = _VUE_PROPS.search(text)
        if m:
            body = m.group(1) or m.group(2) or ""
            return tuple(n for n in _names(re.sub(r"\{[^{}]*\}", "", body)))
        m = _VUE_ARRAY.search(text)
        if m:
            return tuple(re.findall(r"['\"]([\w$]+)['\"]", m.group(1)))
    return ()


def read_definitions(doc: Document) -> None:
    """Fill ``doc.components`` for one parsed document."""
    if doc.lang in ("vue", "svelte", "astro"):
        roots = [i for i, e in enumerate(doc.elements) if e.parent < 0
                 and e.tag.lower() not in ("script", "style")]
        name = component_name(doc.path)
        doc.components[name] = ComponentDef(name, doc.path, roots, span=(0, len(doc.text)),
                                            params=_params(doc.text, 0, len(doc.text), doc.lang))
        return
    if doc.lang != "jsx":
        return
    starts: list[tuple[int, str]] = []
    for pat in (_FUNC, _ARROW):
        for m in pat.finditer(doc.text):
            starts.append((m.start(), m.group(1)))
    for m in _DEFAULT_ANON.finditer(doc.text):
        starts.append((m.start(), component_name(doc.path)))
    starts.sort()
    for k, (start, name) in enumerate(starts):
        end = starts[k + 1][0] if k + 1 < len(starts) else len(doc.text)
        roots = [i for i, e in enumerate(doc.elements)
                 if start <= e.start < end and (e.parent < 0 or doc.elements[e.parent].start < start)]
        if roots and name not in doc.components:
            doc.components[name] = ComponentDef(name, doc.path, roots, span=(start, end),
                                                params=_params(doc.text, start, end, "jsx"))


def read_styled(doc: Document) -> None:
    """``const Card = styled.div`…``` → a component with known declarations."""
    text = doc.text
    for m in _STYLED.finditer(text):
        name = m.group(1)
        tick = m.end() - 1
        end = skip_template(text, tick)
        body = text[tick + 1:end - 1]
        unreadable = 0
        clean = []
        # A value behind ${…} cannot be read; count it instead of guessing.
        for line in re.split(r";|\n", _INTERP.sub("\x00{", body)):
            if "\x00" in line and ":" in line.split("\x00")[0]:
                unreadable += 1
                continue
            clean.append(line)
        body = ";\n".join(clean).replace("\x00", "$")
        body = re.sub(r"\$\{[^}]*\}", "", body)
        rules, _ = parse_css("x{" + body + "}")
        decls: list[Decl] = []
        for rule in rules:
            variant = ""
            if ":hover" in rule.selector:
                variant = "hover"
            elif ":focus" in rule.selector:
                variant = "focus"
            elif rule.media:
                variant = "md"
            for prop, value in rule.decls:
                decls.extend(normalize(prop, value, variant))
        tag = m.group("tag") or ""
        base = (m.group("base") or "").strip("'\"")
        if not tag and base and base[0].islower():
            tag = base
        doc.unreadable += unreadable
        doc.components[name] = ComponentDef(name, doc.path, [], styled_tag=tag or base,
                                            styled_decls=decls, span=(m.start(), end))
