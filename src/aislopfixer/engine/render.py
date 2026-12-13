"""From the tree an author wrote to the tree a browser gets.

Every page is expanded into a *virtual* tree: a component usage is replaced by
what it renders, ``{children}`` / ``<slot>`` receive the caller's children, an
App Router or SvelteKit page is wrapped in its layout chain, and a loop over an
array whose length can be read from the source is repeated that many times.

Structural metrics read this tree, because a page that puts eighty elements on
screen is a page of that size however it was written. Vocabulary metrics read
the authored tree, because ``py-20`` written once inside a wrapper is one
decision however many bands it produces.

Nothing here guesses: an unreadable array repeats once, an unknown component is
kept as an opaque element, and depth, loop length and page size are capped —
so a cap under-reports, and every cap that is hit is recorded on the page.
"""

from __future__ import annotations

import posixpath
import re
from dataclasses import dataclass, field

from .model import Decl, Document, Element
from .parse.classes import collect, has_expression
from .project import Project, element_decls

MAX_NODES = 4000
MAX_DEPTH = 14
MAX_REPEAT = 12
SKIP = frozenset({"script", "style", "head", "meta", "link", "title", "noscript", "base",
                  "template"})
SKIP_UNRESOLVED = frozenset({"Head", "Script", "Meta", "Title", "Link", "Helmet"})
OUTLETS = frozenset({"#children", "slot", "Slot", "NuxtPage", "Outlet", "RouterView",
                     "router-view", "NuxtLayout"})
_IDENT = re.compile(r"^\s*([A-Za-z_$][\w$]*(?:\.[A-Za-z_$][\w$]*)*)\s*$")
_ROUTE_EXT = (".tsx", ".jsx", ".js", ".mjs", ".svelte", ".vue", ".astro", ".mdx", ".html", ".htm")


@dataclass(eq=False)
class Node:
    tag: str
    decls: list[Decl]
    classes: list[str]
    text: str
    children: list["Node"] = field(default_factory=list)
    doc: Document | None = None
    idx: int = -1
    owner: str = ""          # document whose own source wrote this node
    key: str = ""            # identity of the authored source (styled defs share one)

    @property
    def el(self) -> Element | None:
        return self.doc.elements[self.idx] if self.doc is not None and self.idx >= 0 else None

    def walk(self):
        stack = [self]
        while stack:
            n = stack.pop()
            yield n
            stack.extend(reversed(n.children))

    def text_all(self, limit: int = 3000) -> str:
        parts: list[str] = []
        size = 0
        for n in self.walk():
            if n.text:
                parts.append(n.text)
                size += len(n.text)
                if size > limit:
                    break
        return " ".join(parts)

    def has(self, prop: str, value: str | None = None, base_only: bool = True) -> bool:
        for d in self.decls:
            if d.prop == prop and (value is None or d.value == value) and (not base_only or not d.variant):
                return True
        return False

    def value(self, prop: str) -> str | None:
        """The base value of ``prop``, else its first breakpoint value."""
        responsive = None
        for d in self.decls:
            if d.prop != prop:
                continue
            if not d.variant:
                return d.value
            if responsive is None and d.variant in ("sm", "md", "lg", "xl", "media"):
                responsive = d.value
        return responsive


@dataclass(eq=False)
class Page:
    path: str
    roots: list[Node]
    own: str = ""                  # the page document (not its layouts)
    docs: set[str] = field(default_factory=set)
    capped: bool = False
    size: int = 0

    def walk(self):
        for r in self.roots:
            yield from r.walk()


class _Renderer:
    def __init__(self, project: Project):
        self.p = project
        self.budget = 0
        self.capped = False
        self.docs: set[str] = set()
        self.active: list[str] = []
        self._decl_cache: dict[tuple, list[Decl]] = {}

    def expand(self, doc: Document, idx: int, binds: dict, slot: list[Node] | None,
               depth: int, owner: str) -> list[Node]:
        if self.budget >= MAX_NODES:
            self.capped = True
            return []
        el = doc.elements[idx]
        tag = el.tag
        if tag in SKIP:
            return []
        if tag in OUTLETS:
            return list(slot or [])
        self.docs.add(doc.path)
        times = self._repeat(doc, el, binds)
        hit = self.p.component(doc, tag) if (el.is_component or "-" in tag) else None
        if hit is None and tag in SKIP_UNRESOLVED:
            return []
        if hit is not None and depth < MAX_DEPTH:
            cdef, cdoc = hit
            key = f"{cdoc.path}#{cdef.name}"
            if key not in self.active:
                kids = self._children(doc, el, binds, slot, depth, owner)
                props = self._props(doc, el, binds)
                for name in cdef.params:
                    # A declared prop the caller did not pass is undefined,
                    # which decides `tone === "muted"` as false.
                    props.setdefault(name, None)
                self.active.append(key)
                try:
                    if cdef.styled_tag:
                        self.docs.add(cdoc.path)
                        self.budget += 1
                        host = cdef.styled_tag if cdef.styled_tag[:1].islower() else "div"
                        node = Node(host, cdef.styled_decls + el.decls, el.classes, el.text,
                                    kids, doc, idx, owner, key)
                        out = [node]
                    else:
                        out = []
                        for r in cdef.roots:
                            out.extend(self.expand(cdoc, r, props, kids, depth + 1, cdoc.path))
                finally:
                    self.active.pop()
                return out * times
        self.budget += 1
        decls = el.decls
        classes = el.classes
        if binds and has_expression(el):
            classes, _, _, mods = collect(el, doc.lang, binds, set(doc.module_imports))
            ck = (doc.path, idx, tuple(classes))
            decls = self._decl_cache.get(ck)
            if decls is None:
                decls = element_decls(self.p, doc, idx, classes)
                self._decl_cache[ck] = decls
        kids = self._children(doc, el, binds, slot, depth, owner)
        node = Node(tag if not el.is_component else tag, decls, classes, el.text, kids, doc, idx, owner)
        return [node] * times

    def _children(self, doc, el, binds, slot, depth, owner) -> list[Node]:
        out: list[Node] = []
        for c in el.children:
            out.extend(self.expand(doc, c, binds, slot, depth, owner))
        return out

    def _props(self, doc: Document, el: Element, binds: dict) -> dict:
        props: dict[str, object] = {}
        for name, attr in el.attrs.items():
            key = name
            for prefix in (":", "v-bind:"):
                if key.startswith(prefix):
                    key = key[len(prefix):]
            if attr.kind == "str" and not name.startswith((":", "v-bind:")):
                props[key] = attr.value
            elif attr.kind == "bare":
                props[key] = True
            elif attr.kind == "expr":
                v = attr.value.strip()
                if v in ("true", "false"):
                    props[key] = v == "true"
                elif len(v) >= 2 and v[0] == v[-1] and v[0] in "\"'`" and "${" not in v:
                    props[key] = v[1:-1]
                else:
                    m = _IDENT.match(v)
                    if m is not None:
                        ident = m.group(1)
                        root = ident.split(".")[0]
                        if root in binds:
                            props[key] = binds[root] if "." not in ident else ("ref", doc, ident)
                        else:
                            props[key] = ("ref", doc, ident)
        return props

    def _repeat(self, doc: Document, el: Element, binds: dict) -> int:
        if not el.loop or el.loop == "?":
            return 1
        parts = el.loop.split(".")
        if parts[0] == "props" and len(parts) > 1:
            parts = parts[1:]
        n = self._length(doc, parts, binds)
        return max(1, min(MAX_REPEAT, n or 1))

    def _length(self, doc: Document, parts: list[str], binds: dict, hops: int = 0) -> int:
        if hops > 4:
            return 0
        first, last = parts[0], parts[-1]
        bound = binds.get(first)
        if isinstance(bound, tuple) and bound[0] == "ref":
            _, rdoc, ident = bound
            return self._length(rdoc, ident.split(".") + parts[1:], {}, hops + 1)
        for name in (last, first):
            if name in doc.arrays:
                return doc.arrays[name]
        spec = doc.imports.get(first)
        if spec is not None:
            target = self.p.resolve(doc, spec)
            if target is not None:
                for name in (last, first):
                    if name in target.arrays:
                        return target.arrays[name]
        return 0


def _stem(path: str) -> tuple[str, str]:
    folder, name = posixpath.split(path)
    return folder, posixpath.splitext(name)[0]


def _is_layout(doc: Document) -> bool:
    _, stem = _stem(doc.path)
    return stem in ("layout", "+layout", "_app", "_document")


# Files a router treats specially that render no page of their own.
_NOT_PAGES = frozenset({"opengraph-image", "twitter-image", "icon", "apple-icon", "manifest", "sitemap",
                        "robots", "loading", "error", "global-error", "default", "route", "middleware"})


def _framework_route(doc: Document) -> bool:
    folder, stem = _stem(doc.path)
    if stem in _NOT_PAGES:
        return False
    parts = folder.split("/")
    return stem in ("page", "+page") or ("pages" in parts and not stem.startswith("_")
                                         and "api" not in parts)


def _route_kind(doc: Document) -> bool:
    folder, stem = _stem(doc.path)
    parts = folder.split("/")
    if stem in ("page", "+page"):
        return True
    if "pages" in parts and not stem.startswith("_") and "api" not in parts:
        return True
    return doc.lang == "html"


def _entry(doc: Document) -> list[int]:
    """The elements a page document renders at its top."""
    if doc.lang == "jsx" and doc.components:
        m = re.search(r"export\s+default\s+(?:async\s+)?(?:function\s+)?([A-Z][\w$]*)", doc.text)
        cdef = doc.components.get(m.group(1)) if m else None
        if cdef is None:
            cdef = list(doc.components.values())[-1]
        if cdef.roots:
            return cdef.roots
    return [i for i, e in enumerate(doc.elements) if e.parent < 0]


def _layout_chain(project: Project, doc: Document) -> list[Document]:
    layouts = {}
    for d in project.docs:
        if d.elements and _is_layout(d) and _stem(d.path)[1] in ("layout", "+layout"):
            layouts[_stem(d.path)[0]] = d
    chain = []
    folder = _stem(doc.path)[0]
    while True:
        hit = layouts.get(folder)
        if hit is not None:
            chain.append(hit)
        if not folder:
            break
        folder = posixpath.dirname(folder)
    chain.reverse()
    return chain


def render_pages(project: Project, scope: tuple[str, ...] = ()) -> list[Page]:
    """Every page of the project, expanded. ``scope`` keeps pages under a path."""
    used: set[str] = set()
    for doc in project.docs:
        for el in doc.elements:
            if el.is_component or "-" in el.tag:
                hit = project.component(doc, el.tag)
                if hit is not None and hit[1].path != doc.path:
                    used.add(hit[1].path)
    # Where a router names its pages, only those (and plain HTML) are pages: an
    # icon component nobody imports by name is not a page of the site.
    routed = any(_framework_route(d) for d in project.markup)
    candidates = []
    for doc in project.markup:
        if _is_layout(doc) or _stem(doc.path)[1] in _NOT_PAGES:
            continue
        if routed:
            if _framework_route(doc) or doc.lang == "html":
                candidates.append(doc)
        elif _route_kind(doc) or doc.path not in used:
            candidates.append(doc)
    if scope:
        prefixes = tuple(s.strip("/") + "/" for s in scope)
        candidates = [d for d in candidates if (d.path + "/").startswith(prefixes) or
                      any(d.path.startswith(p) for p in prefixes)]
    pages: list[Page] = []
    for doc in sorted(candidates, key=lambda d: d.path):
        r = _Renderer(project)
        content: list[Node] = []
        for i in _entry(doc):
            content.extend(r.expand(doc, i, {}, None, 0, doc.path))
        for layout in reversed(_layout_chain(project, doc)):
            wrapped: list[Node] = []
            for i in _entry(layout):
                wrapped.extend(r.expand(layout, i, {}, content, 0, layout.path))
            if wrapped:
                content = wrapped
        size = sum(1 for root in content for _ in root.walk())
        if size == 0:
            continue
        pages.append(Page(doc.path, content, doc.path, r.docs | {doc.path}, r.capped, size))
    return pages
