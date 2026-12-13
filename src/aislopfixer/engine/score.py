"""Combine the metrics into one report, and the one formula behind the score.

``template = (100 − decisions) × (0.55 + 0.45 × repetition / 100) + tells``

Repetition alone cannot be the score — a real design system repeats on purpose.
Decisions alone cannot be it either — a small, plain, honest page has few
decisions and is not a template. What identifies the template is the *pair*:
almost no decisions, endlessly repeated. Decisions set the size of the problem,
repetition scales it, and a small capped bonus for the template's own
signature tells keeps a page that trips all of them out of the middle.

Only axes the project uses take part. A page with no shadows has declined the
material axis; restraint is not slop.
"""

from __future__ import annotations

import time

from .config import Config
from .measure import Context, copy, layout, palette, repetition, rhythm, states, surface, vocabulary
from .model import Axis, Coverage, Finding, Report
from .project import Project, load
from .render import Page, render_pages

AXIS_WEIGHT = {Axis.TYPE: 0.20, Axis.COLOR: 0.18, Axis.SPACE: 0.20, Axis.LAYOUT: 0.20,
               Axis.SHAPE: 0.08, Axis.MATERIAL: 0.07, Axis.MOTION: 0.07}
TELLS = frozenset({
    "repeat.canonical_order", "repeat.page_skeleton", "repeat.block_shape", "copy.stock_headings",
    "color.stock_palette", "space.uniform_rhythm", "layout.symmetric_grids",
    "layout.center_monoculture", "layout.no_break", "color.default_accent",
})
TELL_STEP = 2.0
TELL_CAP = 12.0
TELL_AT = 0.6
DESIGNED_AT = 60.0
SELF_FIXABLE = frozenset({
    "color.stock_palette", "color.default_accent", "color.no_decisions", "space.uniform_rhythm",
    "space.single_container", "space.no_decisions", "layout.symmetric_grids",
    "layout.center_monoculture", "layout.no_break", "layout.no_decisions",
    "type.untuned_display", "type.no_decisions", "shape.mono_radius", "shape.no_decisions",
    "material.mono_shadow", "material.no_decisions", "motion.stock_transition",
    "motion.no_decisions",
})


def weighted(values: dict[Axis, float]) -> float:
    total = sum(AXIS_WEIGHT[a] for a in values if a in AXIS_WEIGHT)
    if total <= 0:
        return 0.0
    return round(sum(values[a] * AXIS_WEIGHT[a] for a in values if a in AXIS_WEIGHT) / total, 1)


def formula(decisions: float, repetition: float, findings: list[Finding]) -> float:
    base = (100.0 - decisions) * (0.55 + 0.45 * repetition / 100.0)
    tells = sum(1 for f in findings if f.id in TELLS and f.severity >= TELL_AT)
    return round(max(0.0, min(100.0, base + min(TELL_CAP, TELL_STEP * tells))), 1)


def _stack(project: Project, pages: list[Page]) -> list[str]:
    out: set[str] = set()
    for d in project.docs:
        if d.lang in ("vue", "svelte", "astro", "html", "mdx"):
            out.add(d.lang)
        if d.lang == "jsx" and d.elements:
            out.add("react")
        if d.lang == "css":
            out.add("css")
        if ".module." in d.path:
            out.add("css-modules")
        if any(c.styled_decls or c.styled_tag for c in d.components.values()):
            out.add("css-in-js")
        if d.path.startswith(("app/", "src/app/")) and d.lang == "jsx":
            out.add("next")
    if project.theme or project.custom_props:
        out.add("tokens")
    if any(el.classes and any(c for c in el.classes) for d in project.markup for el in d.elements[:200]):
        from .parse.tailwind import decode
        if any(decode(c) is not None for d in project.markup for el in d.elements[:300] for c in el.classes):
            out.add("tailwind")
    return sorted(out)


def analyze(project: Project, scope: tuple[str, ...] = ()) -> Report:
    t0 = time.perf_counter()
    pages = render_pages(project, scope)
    if scope:
        reached = set().union(*(p.docs for p in pages)) if pages else set()
        docs = [d for d in project.markup if d.path in reached]
    else:
        docs = project.markup
    ctx = Context.build(project, pages, docs)
    report = Report(root=project.root, name=project.name)
    axes = vocabulary.score_axes(ctx)
    report.axes = axes

    findings: list[Finding] = []
    reps: dict[Axis, list[float]] = {}
    results = [vocabulary.measure(ctx, axes), rhythm.measure(ctx), layout.measure(ctx),
               repetition.measure(ctx), palette.measure(ctx), surface.measure(ctx),
               copy.measure(ctx), states.measure(ctx)]
    for r in results:
        findings.extend(r.findings)
        for axis, v in r.repetition.items():
            reps.setdefault(axis, []).append(v)
    disabled = project.config.disable
    findings = [f for f in findings if f.id not in disabled]
    for axis, values in reps.items():
        if axis in axes:
            axes[axis].repetition = round(sum(values) / len(values), 1)

    elements = sum(len(d.elements) for d in docs)
    rendered = sum(p.size for p in pages)
    rewritable = sum(1 for d in docs for el in d.elements if el.slot is not None and el.classes)
    report.coverage = Coverage(
        files=len(project.docs), markup=len(project.markup), pages=len(pages), elements=elements,
        rendered=rendered, rewritable=rewritable,
        dynamic=sum(1 for d in docs for el in d.elements if el.dynamic_class),
        skipped=dict(project.skipped), capped=[p.path for p in pages if p.capped],
        unread_styles=sum(d.unreadable for d in project.docs))
    report.stack = _stack(project, pages)
    report.roles = {p.path: [b.role for b in ctx.bands.get(p.path, [])] for p in pages}
    report.palette = palette.authored_palette(ctx)

    live = {a: s for a, s in axes.items() if s.measured}
    report.decisions = weighted({a: s.decisions for a, s in live.items()})
    report.repetition = weighted({a: s.repetition for a, s in live.items()})
    report.findings = findings
    if report.measured:
        report.template = formula(report.decisions, report.repetition, findings)
    for f in findings:
        f.fixable = f.id in SELF_FIXABLE and rewritable > 0
        f.drop = round(max(0.0, report.template - projected(report, [f])), 1) if report.measured else 0.0
    report.findings.sort(key=lambda f: (-f.drop, -f.severity, f.id))
    report.seconds = round(project.load_seconds + time.perf_counter() - t0, 2)
    return report


def projected(report: Report, closed: list[Finding]) -> float:
    """The score with ``closed`` findings closed, by the same formula.

    Closing ``*.no_decisions`` means that axis reaching :data:`DESIGNED_AT`;
    closing anything else removes its share of its axis's repetition and lifts
    the axis's decisions by its share of the gap. A projection of the tool's own
    scoring for ordering work — never a promise about a redesign.
    """
    live = {a: s for a, s in report.axes.items() if s.measured}
    dec = {a: s.decisions for a, s in live.items()}
    rep = {a: s.repetition for a, s in live.items()}
    for f in closed:
        if f.axis not in dec:
            continue
        if f.id.endswith(".no_decisions"):
            dec[f.axis] = max(dec[f.axis], DESIGNED_AT)
            continue
        same = [o for o in report.findings if o.axis is f.axis]
        weight = sum(o.severity for o in same) or 1.0
        rep[f.axis] *= max(0.0, 1.0 - f.severity / weight)
        concrete = [o for o in same if not o.id.endswith(".no_decisions")]
        share = sum(o.severity for o in concrete) or 1.0
        dec[f.axis] += max(0.0, DESIGNED_AT - dec[f.axis]) * (f.severity / share)
    remaining = [o for o in report.findings if o not in closed]
    return formula(weighted(dec), weighted(rep), remaining)


def scan(path: str, pages: tuple[str, ...] = (), *, overrides: dict[str, str] | None = None,
         config: Config | None = None) -> tuple[Report, Project]:
    """Load and measure a project. The single entry point every surface uses."""
    project = load(path, overrides=overrides, config=config)
    scope = tuple(pages) or project.config.pages
    return analyze(project, scope), project
