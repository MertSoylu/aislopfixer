"""The data the engine passes between its stages.

Three layers, each produced by one stage and only read by the ones after it:

* **Source** — :class:`Document`, :class:`Element`, :class:`Rule`: what the
  parsers saw. An element knows its tag, its attributes, the class tokens that
  reach it, and where in the file its class list can be rewritten.
* **Atoms** — :class:`Decl`: one design declaration on one axis, tagged with its
  :class:`Origin`. Every metric counts these.
* **Verdicts** — :class:`Finding`, :class:`AxisResult`, :class:`Report`: what a
  person reads. A finding is a statement about a *distribution* with a sample of
  places it shows up, never a match at one location.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class Axis(str, Enum):
    """The axes a design is measured on, in the order a viewer notices them."""

    TYPE = "type"
    COLOR = "color"
    SPACE = "space"
    LAYOUT = "layout"
    SHAPE = "shape"
    MATERIAL = "material"
    MOTION = "motion"
    COPY = "copy"

    @property
    def visual(self) -> bool:
        """Copy has no decision vocabulary; it only feeds findings."""
        return self is not Axis.COPY


VISUAL_AXES: tuple[Axis, ...] = tuple(a for a in Axis if a.visual)


class Origin(str, Enum):
    """Where a value came from — the line between a decision and a default.

    ``DEFAULT`` is a value the framework already chose (``py-20``,
    ``bg-gray-100``). ``LITERAL`` is a raw value typed into a stylesheet,
    ``ARBITRARY`` one typed into an escape hatch (``text-[2.75rem]``): someone
    looked at the screen. ``TOKEN`` is a project-defined name (``bg-surface``,
    ``var(--ink)``): someone built a system.
    """

    DEFAULT = "default"
    LITERAL = "literal"
    ARBITRARY = "arbitrary"
    TOKEN = "token"

    @property
    def weight(self) -> float:
        return _ORIGIN_WEIGHT[self]


_ORIGIN_WEIGHT = {
    Origin.DEFAULT: 0.25,
    Origin.LITERAL: 1.0,
    Origin.ARBITRARY: 1.0,
    Origin.TOKEN: 1.5,
}


@dataclass(frozen=True)
class Decl:
    """One normalized design declaration.

    ``prop`` is shared across dialects: ``py-20``, ``padding-block: 5rem`` and
    ``padding: 5rem 0`` all land on ``padding-y`` with value ``20``.
    ``variant`` is the state/breakpoint prefix (``md``, ``hover``, ``dark``).
    """

    axis: Axis
    prop: str
    value: str
    origin: Origin
    variant: str = ""
    raw: str = ""

    @property
    def key(self) -> str:
        return f"{self.prop}={self.value}"


# ----------------------------------------------------------------- source


@dataclass
class Attr:
    """One attribute as written. ``kind`` is ``str``, ``expr`` or ``bare``."""

    name: str
    value: str
    kind: str
    start: int = 0          # offset of the value body (inside quotes/braces)
    end: int = 0


@dataclass
class ClassSlot:
    """A span of plain text inside a class attribute that may be rewritten.

    Only spans whose every token always reaches the element qualify: a static
    ``class="…"``, a ``className={"…"}``, or the unconditional first argument of
    ``cn(…)``. Everything else is measured but never edited.
    """

    start: int
    end: int
    text: str

    @property
    def tokens(self) -> list[str]:
        return self.text.split()


@dataclass(eq=False)
class Element:
    tag: str
    start: int              # offset of '<'
    end: int                # offset just past the opening tag's '>'
    line: int
    parent: int = -1
    depth: int = 0
    attrs: dict[str, Attr] = field(default_factory=dict)
    children: list[int] = field(default_factory=list)
    text: str = ""          # direct text, expressions stripped
    loop: str = ""          # array expression this element is repeated over
    # Filled by the class stage.
    classes: list[str] = field(default_factory=list)
    slot: ClassSlot | None = None
    dynamic_class: bool = False   # had a class expression we could not rewrite
    module_classes: list[str] = field(default_factory=list)
    decls: list[Decl] = field(default_factory=list)

    @property
    def is_component(self) -> bool:
        return bool(self.tag) and (self.tag[0].isupper() or "." in self.tag)

    def attr(self, *names: str) -> str | None:
        for n in names:
            a = self.attrs.get(n)
            if a is not None:
                return a.value
        return None


@dataclass
class Rule:
    """A CSS rule, flattened out of any at-rule nesting."""

    selector: str
    decls: list[tuple[str, str]]
    media: str = ""
    line: int = 1


@dataclass
class ComponentDef:
    """A component whose markup lives in a document.

    ``roots`` are element indices in the defining document; ``tag`` and
    ``decls`` describe a styled-component, which has no markup at all.
    """

    name: str
    doc: str                         # rel path of the defining document
    roots: list[int] = field(default_factory=list)
    styled_tag: str = ""
    styled_decls: list[Decl] = field(default_factory=list)
    span: tuple[int, int] = (0, 0)
    params: tuple[str, ...] = ()     # declared prop names, when they can be read


@dataclass(eq=False)
class Document:
    path: str               # project-relative, forward slashes
    lang: str               # html | jsx | vue | svelte | astro | mdx | css | js
    text: str
    elements: list[Element] = field(default_factory=list)
    rules: list[Rule] = field(default_factory=list)
    custom_props: dict[str, str] = field(default_factory=dict)
    components: dict[str, ComponentDef] = field(default_factory=dict)
    imports: dict[str, str] = field(default_factory=dict)      # local name → spec
    arrays: dict[str, int] = field(default_factory=dict)       # name → literal length
    stylesheets: list[str] = field(default_factory=list)       # linked/imported css
    module_imports: dict[str, str] = field(default_factory=dict)  # styles → x.module.css
    unreadable: int = 0     # declarations hidden behind an interpolation

    @property
    def is_markup(self) -> bool:
        return self.lang not in ("css", "js")

    def line_of(self, offset: int) -> int:
        return self.text.count("\n", 0, offset) + 1

    def subtree(self, idx: int) -> list[int]:
        out, stack = [], [idx]
        while stack:
            i = stack.pop()
            out.append(i)
            stack.extend(reversed(self.elements[i].children))
        return out

    def text_of(self, idx: int, limit: int = 4000) -> str:
        parts: list[str] = []
        size = 0
        for i in self.subtree(idx):
            t = self.elements[i].text
            if t:
                parts.append(t)
                size += len(t)
                if size > limit:
                    break
        return " ".join(parts)


# ----------------------------------------------------------------- verdicts


@dataclass(frozen=True)
class Evidence:
    file: str
    line: int
    snippet: str


@dataclass
class Finding:
    """A measured statement about the design, with a sample of where it shows."""

    id: str                 # stable: "space.uniform_rhythm"
    axis: Axis
    severity: float         # 0..1, distance from a designed baseline
    stat: str               # the measured number, short
    params: dict = field(default_factory=dict)   # values the text is formatted with
    evidence: list[Evidence] = field(default_factory=list)
    fixable: bool = False   # the rewrite closes it by itself
    drop: float = 0.0       # projected template-score points it is worth

    @property
    def tell(self) -> bool:
        from .score import TELLS
        return self.id in TELLS


@dataclass
class AxisResult:
    axis: Axis
    decisions: float = 0.0      # 0..100
    repetition: float = 0.0     # 0..100
    weight: float = 0.0         # weighted decisions found
    goal: float = 0.0           # weighted decisions expected
    entries: float = 0.0        # distinct vocabulary entries (scales folded)
    uses: int = 0               # declarations seen; 0 means the axis is unused
    default_share: float = 0.0
    structure: float = 0.0      # share of the goal credited to structure
    top: list[tuple[str, int]] = field(default_factory=list)

    @property
    def measured(self) -> bool:
        return self.uses > 0


@dataclass
class Coverage:
    files: int = 0              # files read
    markup: int = 0             # markup documents
    pages: int = 0              # documents/routes measured as pages
    elements: int = 0           # authored elements
    rendered: int = 0           # elements after component expansion
    rewritable: int = 0         # elements with a class list the rewrite may edit
    dynamic: int = 0            # elements whose class list is an expression
    skipped: dict[str, int] = field(default_factory=dict)   # reason → files
    capped: list[str] = field(default_factory=list)         # pages cut by a cap
    unread_styles: int = 0      # CSS-in-JS values behind an interpolation

    @property
    def confidence(self) -> str:
        """``full`` · ``partial`` · ``none``."""
        if self.elements <= 0:
            return "none"
        foreign = sum(n for k, n in self.skipped.items() if k.startswith("template:"))
        if self.elements < 40 or (self.pages == 0 and foreign):
            return "partial"
        return "full"


@dataclass
class Report:
    root: str
    name: str
    template: float = 0.0
    decisions: float = 0.0
    repetition: float = 0.0
    axes: dict[Axis, AxisResult] = field(default_factory=dict)
    findings: list[Finding] = field(default_factory=list)
    coverage: Coverage = field(default_factory=Coverage)
    stack: list[str] = field(default_factory=list)
    roles: dict[str, list[str]] = field(default_factory=dict)   # page → band roles
    palette: list[str] = field(default_factory=list)            # authored hexes
    seconds: float = 0.0

    @property
    def measured(self) -> bool:
        return self.coverage.elements > 0 and any(a.measured for a in self.axes.values())

    @property
    def grade(self) -> str:
        """A one-word band for the score: what a badge says."""
        if not self.measured:
            return "unmeasured"
        s = self.template
        if s >= 70:
            return "template"
        if s >= 50:
            return "near-template"
        if s >= 30:
            return "mixed"
        return "designed"

    def finding(self, fid: str) -> Finding | None:
        return next((f for f in self.findings if f.id == fid), None)
