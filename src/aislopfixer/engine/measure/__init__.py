"""Metrics. Each module exposes ``measure(ctx) -> Result``.

Metrics never mutate the project and never read each other. Which tree a metric
reads is the most consequential choice in it: structure (rhythm, layout,
repetition, contrast) reads the *rendered* pages; anything that counts what a
person wrote (vocabulary, palette, copy, state coverage) reads the *authored*
documents.
"""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass, field

from ..model import Axis, Decl, Document, Evidence, Finding
from ..project import Project
from ..render import Node, Page
from ..sections import Band, page_bands


@dataclass
class Result:
    findings: list[Finding] = field(default_factory=list)
    repetition: dict[Axis, float] = field(default_factory=dict)   # 0..100


@dataclass(eq=False)
class Context:
    project: Project
    pages: list[Page]
    docs: list[Document]                 # authored markup in scope
    decls: list[Decl]                    # every authored declaration in scope
    bands: dict[str, list[Band]] = field(default_factory=dict)

    @classmethod
    def build(cls, project: Project, pages: list[Page], docs: list[Document]) -> "Context":
        decls: list[Decl] = []
        for d in docs:
            for el in d.elements:
                decls.extend(el.decls)
            for cdef in d.components.values():
                decls.extend(cdef.styled_decls)
        decls.extend(project.style_decls)
        ctx = cls(project, pages, docs, decls)
        ctx.bands = {p.path: page_bands(p) for p in pages}
        return ctx

    def all_bands(self) -> list[Band]:
        return [b for bs in self.bands.values() for b in bs]

    def nodes(self):
        for p in self.pages:
            yield from p.walk()


def evidence(node: Node | None, extra: str = "") -> Evidence | None:
    if node is None or node.doc is None or node.idx < 0:
        return None
    el = node.doc.elements[node.idx]
    snippet = extra or " ".join(el.classes[:8]) or el.tag
    return Evidence(node.doc.path, el.line, f"<{el.tag}> {snippet}"[:120])


def sample(nodes, limit: int = 6, extra=None) -> list[Evidence]:
    """Up to ``limit`` evidence entries, one per source position."""
    out: list[Evidence] = []
    seen: set[tuple[str, int]] = set()
    for n in nodes:
        ev = evidence(n, extra(n) if extra else "")
        if ev is None or (ev.file, ev.line) in seen:
            continue
        seen.add((ev.file, ev.line))
        out.append(ev)
        if len(out) >= limit:
            break
    return out


def dominant(values: list[str]) -> tuple[str, float]:
    """The most common value and its share."""
    if not values:
        return "", 0.0
    value, count = Counter(values).most_common(1)[0]
    return value, count / len(values)
