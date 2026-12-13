"""Turn a project and a derived system into a list of edits.

Planning is separate from applying so the whole diff can be shown before a
single byte is written. Nothing here touches the filesystem.

Every element's context — which band it belongs to, whether it carries the
band's rhythm or its measure, whether it sits on a dark ground — is read off
the *rendered* page, because that is where a component learns what it is used
for. The edit itself lands in the *authored* element, so a component used in
six bands is rewritten once, for the role most of its uses serve. That is the
limit of a class-only rewrite and the report says so
(``space.shared_band_wrapper``).
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from ..engine.model import Axis, Document
from ..engine.project import Project
from ..engine.render import Node, Page, render_pages
from ..engine.sections import page_bands
from ..engine.measure.structure import _breaks, _vertical
from ..system.derive import System
from ..system.emit import Target, files as system_files, locate
from . import classmap
from .classmap import Context

_HEADS = ("h1", "h2", "h3")
_BLEED_ORDER = ("gallery", "statement", "stats", "logos", "testimonials", "cta", "list",
                "features", "content", "how")
_BG = re.compile(r"^bg-([a-z]+)-(\d{2,3})$")


@dataclass
class Edit:
    path: str                  # project-relative
    start: int                 # offsets in the LF-normalised text
    end: int
    old: str
    new: str
    line: int = 0
    axes: frozenset = frozenset()
    wiring: bool = False       # the one line that loads the token file

    @property
    def key(self) -> tuple[str, int]:
        return self.path, self.start


@dataclass
class Plan:
    system: System
    target: Target
    edits: list[Edit] = field(default_factory=list)
    created: dict[str, str] = field(default_factory=dict)   # new files: path → text
    skipped_dynamic: int = 0     # would change, but the class list is an expression
    axes: frozenset | None = None

    @property
    def files(self) -> list[str]:
        return sorted({e.path for e in self.edits} | set(self.created))

    def by_file(self) -> dict[str, list[Edit]]:
        out: dict[str, list[Edit]] = {}
        for e in self.edits:
            out.setdefault(e.path, []).append(e)
        for group in out.values():
            group.sort(key=lambda e: e.start)
        return out

    def counts(self) -> dict[str, int]:
        c: Counter = Counter()
        for e in self.edits:
            for a in e.axes:
                c[a.value] += 1
        return dict(c)

    @property
    def class_edits(self) -> list[Edit]:
        return [e for e in self.edits if not e.wiring]


def build(project: Project, system: System, *, scope: tuple[str, ...] = (),
          axes: frozenset[Axis] | None = None, pages: list[Page] | None = None) -> Plan:
    stylesheets = {d.path: d.text for d in project.docs if d.lang == "css"}
    target = locate(project.root, stylesheets)
    plan = Plan(system, target, axes=axes)
    pages = pages if pages is not None else render_pages(project, scope)
    contexts = _contexts(pages)
    in_scope = sorted({p for page in pages for p in page.docs})
    for path in in_scope:
        doc = project.doc(path)
        if doc is None or not doc.is_markup:
            continue
        _plan_document(doc, contexts, system, plan, axes)
    if plan.class_edits:
        _plan_system(project, plan, stylesheets)
    return plan


def _plan_document(doc: Document, contexts: dict, system: System, plan: Plan,
                   axes: frozenset[Axis] | None) -> None:
    for idx, el in enumerate(doc.elements):
        ctx = contexts.get((doc.path, idx)) or Context(el.tag)
        if el.slot is None:
            if el.classes:
                new, _ = classmap.rewrite(list(el.classes), ctx, system, axes)
                if new != list(el.classes):
                    plan.skipped_dynamic += 1
            continue
        tokens = el.slot.tokens
        if not tokens:
            continue
        new, touched = classmap.rewrite(tokens, ctx, system, axes)
        if new == tokens or not touched:
            continue
        text = el.slot.text
        lead = text[:len(text) - len(text.lstrip())]
        trail = text[len(text.rstrip()):]
        plan.edits.append(Edit(doc.path, el.slot.start, el.slot.end, text,
                               lead + " ".join(new) + trail, el.line, frozenset(touched)))


def _plan_system(project: Project, plan: Plan, stylesheets: dict[str, str]) -> None:
    target = plan.target
    for path, text in system_files(plan.system, target).items():
        current = stylesheets.get(path)
        if current is None:
            disk = _read(project.root, path)
            if disk == text:
                continue
        elif current == text:
            continue
        plan.created[path] = text
    if not target.entry:
        return
    entry = stylesheets.get(target.entry, "")
    line = target.import_line
    if line in entry:
        return
    if target.flavor == "v4":
        m = re.search(r"""@import\s+["']tailwindcss["'][^;\n]*;?""", entry)
        pos = m.end() if m else 0
        plan.edits.append(Edit(target.entry, pos, pos, "", "\n" + line, 1, frozenset(), wiring=True))
    else:
        plan.edits.append(Edit(target.entry, 0, 0, "", line + "\n", 1, frozenset(), wiring=True))


def _read(root: str, path: str) -> str | None:
    import os
    try:
        with open(os.path.join(root, path), encoding="utf-8") as fh:
            return fh.read().replace("\r\n", "\n")
    except OSError:
        return None


# ------------------------------------------------------------------ context


def _contexts(pages: list[Page]) -> dict[tuple[str, int], Context]:
    votes: dict[tuple[str, int], list[Context]] = {}
    for page in pages:
        _page_contexts(page, votes)
    out: dict[tuple[str, int], Context] = {}
    for key, seen in votes.items():
        roles = Counter(c.role for c in seen)
        role = roles.most_common(1)[0][0]
        pick = next(c for c in seen if c.role == role)
        # A component used in several places keeps a flag only if every use
        # agrees: a bleed or a dark ground in one band is not a fact about all.
        pick.bleed = all(c.bleed for c in seen)
        pick.dark = all(c.dark for c in seen)
        pick.accent_ground = all(c.accent_ground for c in seen)
        pick.band = all(c.band for c in seen)
        pick.container = all(c.container for c in seen)
        pick.grid = seen[0].grid if all(c.grid >= 0 for c in seen) else -1
        out[key] = pick
    return out


def _page_contexts(page: Page, votes: dict) -> None:
    bands = page_bands(page)
    role_of: dict[int, str] = {}
    band_nodes: set[int] = set()
    containers: set[int] = set()
    grids: dict[int, int] = {}
    order = 0
    bleed_container = -1
    breaks_already = any(_breaks(b.node) for b in bands if b.role not in ("nav", "footer"))
    candidates: list[tuple[int, int]] = []
    for b in bands:
        for n in b.node.walk():
            role_of.setdefault(id(n), b.role)
        carrier = _band_carrier(b.node)
        if carrier is not None:
            band_nodes.add(id(carrier))
        cont = _containers(b.node)
        containers.update(id(c) for c in cont)
        if cont and b.role in _BLEED_ORDER and len(cont) == 1:
            candidates.append((_BLEED_ORDER.index(b.role), id(cont[0])))
    for n in page.walk():
        if _symmetric_grid(n):
            grids[id(n)] = order
            order += 1
    if not breaks_already and candidates:
        bleed_container = min(candidates)[1]

    def visit(n: Node, dark: bool, accent: bool) -> None:
        ground = _ground(n)
        if ground is not None:
            dark, accent = ground
        if n.doc is not None and n.idx >= 0:
            ctx = Context(
                tag=n.tag, role=role_of.get(id(n), ""), band=id(n) in band_nodes,
                container=id(n) in containers, grid=grids.get(id(n), -1),
                bleed=id(n) == bleed_container, dark=dark, accent_ground=accent,
                heads=n.tag in _HEADS or _aligns_heading(n))
            votes.setdefault((n.doc.path, n.idx), []).append(ctx)
        for c in n.children:
            visit(c, dark, accent)

    for root in page.roots:
        visit(root, False, False)


def _band_carrier(node: Node) -> Node | None:
    level = [node]
    for _ in range(3):
        for n in level:
            if n.tag in ("a", "button", "span", "p") or n.tag[:1].isupper():
                continue
            if _vertical(n) is not None:
                return n
        level = [c for n in level for c in n.children][:6]
    return None


def _containers(band: Node) -> list[Node]:
    out = []
    stack = [(band, 0)]
    while stack:
        n, depth = stack.pop()
        v = n.value("max-width")
        if (v is not None and v not in ("none", "full") and n.value("margin-x") == "auto") \
                or n.has("container", "container"):
            out.append(n)
            continue
        if depth < 4:
            stack.extend((c, depth + 1) for c in n.children)
    return out


def _symmetric_grid(n: Node) -> bool:
    counts = [d.value for d in n.decls if d.prop == "grid-cols"]
    if not counts or not any(c in ("2", "3", "4") for c in counts):
        return False
    if len(n.children) < 2:
        return False
    return not any(d.prop in ("col-span", "col-start") for c in n.children for d in c.decls)


def _ground(n: Node) -> tuple[bool, bool] | None:
    """``(dark, accent)`` when this node paints its own background."""
    for cls in n.classes:
        if ":" in cls:
            continue
        if cls == "bg-black":
            return True, False
        if cls == "bg-white":
            return False, False
        m = _BG.match(cls)
        if m is None:
            continue
        family, shade = m.group(1), int(m.group(2))
        if family in classmap.NEUTRAL_FAMILIES:
            return shade >= 700, False
        if family in classmap.ACCENT_FAMILIES:
            return shade >= 500, shade >= 500
        return shade >= 600, False
    return None


def _aligns_heading(n: Node) -> bool:
    if not any(c == "text-center" for c in n.classes):
        return False
    stack = [(c, 1) for c in n.children]
    while stack:
        c, depth = stack.pop()
        if c.tag in _HEADS:
            return True
        if depth < 3:
            stack.extend((g, depth + 1) for g in c.children)
    return False
