"""Load a project: discover, parse, and wire everything that crosses files.

The order matters and :func:`load` is the only place it is written down:
theme first (the class decoder needs it), then every document, then the
cross-file passes — imports, component definitions, stylesheets, CSS Modules —
and only then the declarations on each element. The in-memory preview of a
rewrite goes through the same function with the edited texts, so a forecast
can never skip a step the next real scan will take.
"""

from __future__ import annotations

import os
import posixpath
import re
import time
from dataclasses import dataclass, field

from .config import Config, load_config
from .files import Discovery, SourceFile, classify, discover, is_system_file
from .model import ComponentDef, Decl, Document, Element
from .parse import tailwind
from .parse.classes import element_classes
from .parse.components import component_name, read_definitions, read_imports, read_styled
from .parse.css import RuleIndex, custom_decl, normalize, parse_css, rule_decls
from .parse.lexer import array_lengths
from .parse.markup import parse_markup
from .parse.theme import Theme, read_config, read_object, read_theme_css

_EXTS = ("", ".tsx", ".jsx", ".js", ".ts", ".mjs", ".vue", ".svelte", ".astro", ".mdx",
         "/index.tsx", "/index.jsx", "/index.js", "/index.ts", "/index.vue")
_STYLE_ATTR = re.compile(r"([\w-]+)\s*:\s*([^;]+)")
_CAMEL = re.compile(r"(?<!^)(?=[A-Z])")
_UNITLESS = frozenset({"opacity", "z-index", "font-weight", "line-height", "flex", "order",
                       "flex-grow", "flex-shrink"})


@dataclass(eq=False)
class Project:
    root: str
    name: str
    docs: list[Document] = field(default_factory=list)
    theme: Theme = field(default_factory=Theme)
    global_rules: RuleIndex = field(default_factory=RuleIndex)
    scoped: dict[str, RuleIndex] = field(default_factory=dict)
    modules: dict[str, RuleIndex] = field(default_factory=dict)
    style_decls: list[Decl] = field(default_factory=list)   # every stylesheet decl
    custom_props: dict[str, str] = field(default_factory=dict)
    skipped: dict[str, int] = field(default_factory=dict)
    config: Config = field(default_factory=Config)
    load_seconds: float = 0.0
    system_values: set[str] = field(default_factory=set)    # values the tool's own token file defines
    _by_path: dict[str, Document] = field(default_factory=dict)
    _by_name: dict[str, list[tuple[ComponentDef, Document]]] = field(default_factory=dict)

    @property
    def markup(self) -> list[Document]:
        return [d for d in self.docs if d.is_markup and d.elements]

    def doc(self, path: str) -> Document | None:
        return self._by_path.get(path)

    def resolve(self, doc: Document, spec: str) -> Document | None:
        """An import specifier → the scanned document it names."""
        base = posixpath.dirname(doc.path)
        candidates: list[str] = []
        if spec.startswith("."):
            candidates.append(posixpath.normpath(posixpath.join(base, spec)))
        elif spec.startswith(("@/", "~/", "#/", "$lib/")):
            tail = spec.split("/", 1)[1]
            prefix = "src/lib/" if spec.startswith("$lib/") else ""
            candidates += [prefix + tail, "src/" + tail, "app/" + tail]
        elif spec.startswith("/"):
            candidates.append(spec.lstrip("/"))
        else:
            candidates += [spec, "src/" + spec]
        for c in candidates:
            for ext in _EXTS:
                hit = self._by_path.get(c + ext)
                if hit is not None:
                    return hit
        return None

    def component(self, doc: Document, tag: str) -> tuple[ComponentDef, Document] | None:
        """The definition a tag in ``doc`` renders, when it can be known."""
        if not tag or tag.startswith("#"):
            return None
        name = tag if tag[0].isupper() else _pascal(tag) if "-" in tag else ""
        if not name:
            return None
        own = doc.components.get(name)
        if own is not None:
            return own, doc
        spec = doc.imports.get(name)
        if spec is not None:
            target = self.resolve(doc, spec)
            if target is not None and target.components:
                pick = (target.components.get(name)
                        or target.components.get(component_name(target.path))
                        or next(iter(target.components.values())))
                return pick, target
        found = self._by_name.get(name, [])
        if len(found) == 1:
            return found[0]
        return None


def _pascal(tag: str) -> str:
    return "".join(p[:1].upper() + p[1:] for p in tag.split("-") if p)


def _inline_style(el: Element) -> list[Decl]:
    attr = el.attrs.get("style")
    if attr is None or not attr.value.strip():
        return []
    out: list[Decl] = []
    if attr.kind == "str":
        for m in _STYLE_ATTR.finditer(attr.value):
            out.extend(normalize(m.group(1).strip().lower(), m.group(2).strip()))
        return out
    value = attr.value.strip()
    if value.startswith("{"):
        obj, _ = read_object(value, 0)
        for k, v in obj.items():
            if not isinstance(v, str):
                continue
            prop = _CAMEL.sub("-", k).lower()
            v = v.strip()
            if re.fullmatch(r"-?\d+(?:\.\d+)?", v) and prop not in _UNITLESS:
                v = f"{v}px"
            if v and not re.search(r"[A-Za-z_$][\w$]*\.", v):
                out.extend(normalize(prop, v))
    return out


def element_decls(project: Project, doc: Document, idx: int,
                  classes: list[str] | None = None) -> list[Decl]:
    """Everything that styles one element: utilities, inline style, rules."""
    el = doc.elements[idx]
    cls = el.classes if classes is None else classes
    decls = tailwind.decode_all(cls, project.theme or None)
    decls.extend(_inline_style(el))
    for ref in el.module_classes:
        imp, _, key = ref.partition(".")
        spec = doc.module_imports.get(imp)
        if spec is None:
            continue
        path = posixpath.normpath(posixpath.join(posixpath.dirname(doc.path), spec))
        index = project.modules.get(path)
        if index is not None:
            for sel, ds in index.by_class.get(key, ()):
                decls.extend(ds)
    if project.global_rules:
        decls.extend(project.global_rules.match(doc.elements, idx, list(cls) + _module_names(el)))
    scoped = project.scoped.get(doc.path)
    if scoped:
        decls.extend(scoped.match(doc.elements, idx, list(cls)))
    return decls


def _module_names(el: Element) -> list[str]:
    return [r.partition(".")[2] for r in el.module_classes]


def _parse_file(f: SourceFile, project: Project) -> Document:
    doc = Document(path=f.path, lang=f.lang if f.kind != "style" else "css", text=f.text)
    if f.kind == "style":
        rules, props = parse_css(f.text)
        doc.rules = rules
        doc.custom_props = props
        return doc
    if f.kind == "code":
        doc.lang = "js"
        read_imports(doc, f.text)
        read_styled(doc)
        doc.arrays = array_lengths(f.text)
        return doc
    markup = parse_markup(f.text, f.lang)
    doc.elements = markup.elements
    code_regions = [f.text[a:b] for a, b in markup.scripts] if f.lang != "jsx" else [f.text]
    for code in code_regions:
        read_imports(doc, code)
        doc.arrays.update(array_lengths(code))
    for a, b in markup.styles:
        line = f.text.count("\n", 0, a)
        rules, props = parse_css(f.text[a:b], line)
        doc.rules.extend(rules)
        doc.custom_props.update(props)
    for el in doc.elements:
        if el.tag == "link" and (el.attr("rel") or "").lower() == "stylesheet":
            href = el.attr("href") or ""
            if href and not href.startswith(("http:", "https:", "//")):
                doc.stylesheets.append(href)
    if f.lang == "jsx":
        read_styled(doc)
    read_definitions(doc)
    return doc


def load(root: str, *, overrides: dict[str, str] | None = None,
         config: Config | None = None) -> Project:
    """Read and wire a project. ``overrides`` replaces file texts in memory."""
    t0 = time.perf_counter()
    root = os.path.abspath(root)
    cfg = config if config is not None else load_config(root)
    found: Discovery = discover(root, cfg.ignore)
    if overrides:
        known = set()
        for f in found.files:
            known.add(f.path)
            if f.path in overrides:
                f.text = overrides[f.path]
        # A file that does not exist yet (the token stylesheet a rewrite would
        # create) is read exactly as the next scan will read it.
        for path in sorted(set(overrides) - known):
            kind = classify(path.rsplit("/", 1)[-1])
            if isinstance(kind, tuple) and overrides[path].strip():
                found.files.append(SourceFile(path, os.path.join(root, path), kind[0], kind[1],
                                              overrides[path]))
    name = os.path.basename(root.rstrip(os.sep)) or root
    project = Project(root=root, name=name, skipped=dict(found.skipped), config=cfg)

    # 1. theme
    for f in found.files:
        if f.kind == "config":
            read_config(f.text, project.theme, f.path)
        elif f.kind == "style" and "@theme" in f.text:
            read_theme_css(f.text, project.theme, f.path)
            if is_system_file(f.text):
                project.system_values.update(
                    v.strip().lower() for v in re.findall(r"--[\w-]+:\s*([^;]+);", f.text))

    # 2. documents
    for f in found.files:
        if f.kind == "config" or (f.kind == "style" and is_system_file(f.text)):
            continue
        doc = _parse_file(f, project)
        project.docs.append(doc)
        project._by_path[doc.path] = doc
        project.custom_props.update(doc.custom_props)

    # 3. stylesheets: modules, scoped SFC styles, everything else global
    for doc in project.docs:
        if not doc.rules:
            continue
        index = RuleIndex()
        for rule in doc.rules:
            index.add(rule)
        if doc.lang == "css" and ".module." in doc.path:
            project.modules[doc.path] = index
        elif doc.lang in ("vue", "svelte", "astro"):
            project.scoped[doc.path] = index
        else:
            for rule in doc.rules:
                project.global_rules.add(rule)
        for rule in doc.rules:
            variant = "media" if rule.media else ""
            project.style_decls.extend(rule_decls(rule.decls, variant))
            if not rule.media:
                for name, value in rule.decls:
                    if name.startswith("--"):
                        cd = custom_decl(name, value)
                        if cd is not None:
                            project.style_decls.append(cd)

    # 4. components by name, for usages that resolve through no import
    for doc in project.docs:
        for cname, cdef in doc.components.items():
            project._by_name.setdefault(cname, []).append((cdef, doc))

    # 5. classes and declarations on every authored element
    for doc in project.docs:
        if not doc.elements:
            continue
        modules = set(doc.module_imports)
        for el in doc.elements:
            element_classes(el, doc.lang, None, modules)
        for i in range(len(doc.elements)):
            doc.elements[i].decls = element_decls(project, doc, i)
    project.load_seconds = time.perf_counter() - t0
    return project

