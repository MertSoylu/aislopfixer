"""Screens: scan → report → rewrite. Every slow step runs in a worker thread."""

from __future__ import annotations

import os

from rich.text import Text
from textual import on, work
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Horizontal, Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import Digits, Footer, LoadingIndicator, OptionList, Static
from textual.widgets.option_list import Option

from ..engine.model import Axis, Report
from ..engine.project import Project
from ..engine.score import scan
from ..i18n import axis_label, lang, t
from ..output import explain
from ..output.brief import render as render_brief
from ..output.fixtext import WORTH_AT
from ..rewrite import apply as A
from ..rewrite import diff as D
from ..rewrite.preview import Preview, prepare, preview
from ..rewrite.verify import Check, check
from ..system.archetypes import ARCHETYPES
from ..system.derive import System, derive, first_family
from .widgets import GRADE_COLOR, MUTED, axes_table, swatches

AXIS_KEYS = (Axis.TYPE, Axis.COLOR, Axis.SPACE, Axis.LAYOUT, Axis.SHAPE, Axis.MATERIAL, Axis.MOTION)


class ScanScreen(Screen):
    """Scanning, or the reason it failed. A failed scan stays here: falling
    through to an empty report would read as a clean project."""

    BINDINGS = [Binding("r", "retry", t("tui.retry")), Binding("q", "app.quit", t("tui.quit"))]

    def __init__(self, path: str, pages: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.path = path
        self.pages = pages

    def compose(self) -> ComposeResult:
        with Vertical(id="scan"):
            yield Static(_logo(), id="logo")
            yield Static(t("tui.scanning", path=self.path), id="scan-status")
            yield LoadingIndicator(id="spinner")
        yield Footer()

    def on_mount(self) -> None:
        self.run_scan()

    @work(thread=True, exclusive=True)
    def run_scan(self) -> None:
        try:
            report, project = scan(self.path, self.pages)
        except Exception as exc:  # noqa: BLE001 - shown to the user, never swallowed
            self.app.call_from_thread(self._failed, f"{type(exc).__name__}: {exc}")
            return
        self.app.call_from_thread(self.app.show_report, report, project)

    def _failed(self, message: str) -> None:
        self.query_one("#spinner").display = False
        self.query_one("#scan-status", Static).update(Text(t("tui.failed", error=message), style="bold #ef5b4c"))

    def action_retry(self) -> None:
        self.query_one("#spinner").display = True
        self.query_one("#scan-status", Static).update(t("tui.scanning", path=self.path))
        self.run_scan()


class ReportScreen(Screen):
    BINDINGS = [
        Binding("f", "fix", t("tui.fix")),
        Binding("b", "brief", t("tui.brief")),
        Binding("r", "rescan", t("tui.rescan")),
        Binding("l", "lang", t("tui.lang")),
        Binding("q", "app.quit", t("tui.quit")),
    ]

    def __init__(self, report: Report, project: Project, previous: float | None = None) -> None:
        super().__init__()
        self.report = report
        self.project = project
        self.previous = previous

    def compose(self) -> ComposeResult:
        r = self.report
        color = GRADE_COLOR.get(r.grade, MUTED)
        with Horizontal(id="report"):
            with Vertical(id="left"):
                yield Static(Text(r.name, style="bold"), id="project")
                yield Digits(f"{r.template:.0f}" if r.measured else "--", id="score")
                yield Static(self._headline(color), id="grade")
                yield Static(Text(explain.verdict(r), style="italic"), id="verdict")
                yield Static(axes_table(r), id="axes")
                yield Static(self._coverage(), id="coverage")
            with Vertical(id="right"):
                yield Static(Text(f"{t('tui.findings')} ({len(r.findings)})", style="bold"), classes="title")
                options = [Option(self._option(f), id=f.id) for f in r.findings]
                yield OptionList(*options, id="findings")
                with VerticalScroll(id="detail-box"):
                    yield Static(id="detail")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#score", Digits).styles.color = GRADE_COLOR.get(self.report.grade, MUTED)
        if self.report.findings:
            self.call_after_refresh(self._focus_first)
        else:
            self.query_one("#detail", Static).update(t("tui.no_findings"))

    def _focus_first(self) -> None:
        options = self.query_one("#findings", OptionList)
        options.highlighted = 0
        options.focus()

    def _headline(self, color: str) -> Text:
        r = self.report
        out = Text(f"{t('label.template')} · ", style=MUTED)
        out.append(explain.grade_label(r), style=f"bold {color}")
        if self.previous is not None and r.measured:
            d = r.template - self.previous
            out.append(f"   {self.previous:.0f} → {r.template:.0f} ({d:+.1f})", style="bold")
        out.append(f"\n{t('label.decisions')} {r.decisions:.0f} · {t('label.repetition')} {r.repetition:.0f}",
                   style=MUTED)
        return out

    def _coverage(self) -> Text:
        c = self.report.coverage
        out = Text(t("coverage.line", markup=c.markup, pages=c.pages, elements=c.elements,
                     rendered=c.rendered, rewritable=c.rewritable), style=MUTED)
        for note in explain.notes(self.report, self.project.config.error):
            out.append(f"\n! {note}", style="#e8c547")
        return out

    def _option(self, f) -> Text:
        out = Text("⚡ " if f.fixable else "  ", style="#e8c547")
        out.append(explain.title(f))
        out.append(f"  {f.stat}", style=MUTED)
        if f.drop >= 0.5:
            out.append(f"  −{f.drop:.1f}", style="bold #4cc38a")
        return out

    @on(OptionList.OptionHighlighted, "#findings")
    def show_detail(self, event: OptionList.OptionHighlighted) -> None:
        f = self.report.finding(event.option.id)
        if f is None:
            return
        out = Text(explain.title(f), style="bold")
        out.append(f"\n{axis_label(f.axis)} · {f.stat}", style=MUTED)
        if f.fixable:
            out.append(f"   {t('tui.fixable')}", style="#e8c547")
        out.append(f"\n\n{explain.detail(f)}\n\n")
        out.append(f"{t('tui.prescription')}: ", style="bold #4cc38a")
        out.append(explain.fix(f))
        if f.evidence:
            out.append(f"\n\n{t('tui.evidence')}\n", style="bold")
            for e in f.evidence[:6]:
                out.append(f"  {e.file}:{e.line}", style="#7aa2f7")
                out.append(f"  {e.snippet[:70]}\n", style=MUTED)
        self.query_one("#detail", Static).update(out)

    def action_fix(self) -> None:
        if self.report.measured:
            self.app.push_screen(FixScreen(self.report, self.project))

    def action_brief(self) -> None:
        system = derive(self.project.root, self.report) if self.report.measured else None
        path = os.path.join(self.project.root, A.STATE_DIR, "brief.md")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="\n") as fh:
            fh.write(render_brief(self.report, system))
        self.notify(t("tui.brief.saved", path=os.path.relpath(path, self.project.root)))

    def action_rescan(self) -> None:
        self.app.rescan()

    def action_lang(self) -> None:
        self.app.toggle_lang()


class FixScreen(Screen):
    BINDINGS = [
        Binding("a", "apply", t("tui.apply")),
        Binding("d", "diff", t("tui.diff")),
        Binding("n", "archetype(1)", t("tui.next")),
        Binding("p", "archetype(-1)", t("tui.prev"), show=False),
        Binding("u", "undo", t("tui.undo")),
        Binding("escape", "back", t("tui.back")),
        *[Binding(str(i + 1), f"axis({i})", show=False) for i in range(len(AXIS_KEYS))],
        Binding("0", "axis(-1)", show=False),
    ]

    def __init__(self, report: Report, project: Project) -> None:
        super().__init__()
        self.report = report
        self.project = project
        self.turn = 0
        self.axes: set[Axis] = set(AXIS_KEYS)
        self.system: System | None = None
        self.pv: Preview | None = None
        self.verdict: Check | None = None
        self.armed = False

    def compose(self) -> ComposeResult:
        with Horizontal(id="fix"):
            with VerticalScroll(id="system"):
                yield Static(id="system-head")
                yield Static(id="system-body")
            with Vertical(id="plan"):
                yield Static(Text(t("tui.plan"), style="bold"), classes="title")
                yield Static(id="axis-toggles")
                with Horizontal(id="scores"):
                    with Vertical():
                        yield Static(t("tui.before"), classes="caption")
                        yield Digits(f"{self.report.template:.0f}", id="score-before")
                    yield Static("→", classes="arrow")
                    with Vertical():
                        yield Static(t("tui.after"), classes="caption")
                        yield Digits("--", id="score-after")
                yield Static(id="plan-body")
                yield Static(id="status")
                with VerticalScroll(id="plan-sample"):
                    yield Static(id="sample")
        yield Footer()

    def on_mount(self) -> None:
        self.query_one("#score-before", Digits).styles.color = GRADE_COLOR.get(self.report.grade, MUTED)
        self.recompute()

    def recompute(self) -> None:
        self.armed = False
        self.query_one("#status", Static).update(Text(t("tui.measuring"), style=MUTED))
        self._render_toggles()
        self.compute()

    @work(thread=True, exclusive=True)
    def compute(self) -> None:
        axes = frozenset(self.axes) if self.axes != set(AXIS_KEYS) else None
        system, plan = prepare(self.report, self.project, offset=self.turn, axes=axes,
                               scope=self.project.config.pages)
        pv = preview(self.report, self.project, plan)
        self.app.call_from_thread(self._show, system, pv, check(plan, pv.result))

    def _show(self, system: System, pv: Preview, verdict: Check) -> None:
        self.system, self.pv, self.verdict = system, pv, verdict
        a = system.archetype
        head = Text(a.name, style="bold #e8c547")
        head.append(f"\n{a.note}", style=MUTED)
        self.query_one("#system-head", Static).update(head)
        body = Text()
        body.append(f"\n{first_family(system.families['display'])} / {first_family(system.families['body'])}"
                    f" · {a.ratio}×\n", style="bold")
        for role, size in system.sizes.items():
            body.append(f"  {role:<9}{size}\n", style=MUTED)
        body.append(f"\n{t('tui.swatches')}\n", style="bold")
        body.append_text(swatches(system.colors))
        body.append(f"\n{t('fix.rhythm')}  ", style="bold")
        body.append(" · ".join(f"{k} {v}" for k, v in system.bands.items()) + "\n", style=MUTED)
        body.append(f"{t('fix.radius')}  ", style="bold")
        body.append(" · ".join(f"{k} {v}" for k, v in system.radii.items()) + "\n\n", style=MUTED)
        for rule in system.doctrine(lang()):
            body.append(f"· {rule}\n")
        self.query_one("#system-body", Static).update(body)

        after = self.query_one("#score-after", Digits)
        after.update(f"{pv.after.template:.0f}")
        after.styles.color = GRADE_COLOR.get(pv.after.grade, MUTED)
        plan = pv.plan
        info = Text()
        edits = len(plan.class_edits)
        if not edits:
            info.append(t("fix.nothing"), style=MUTED)
        else:
            info.append(t("fix.plan", edits=edits, files=len({e.path for e in plan.class_edits})) + "\n",
                        style="bold")
            for path in plan.created:
                info.append("+ " + t("fix.creates", path=path) + "\n", style="#4cc38a")
            for e in plan.edits:
                if e.wiring:
                    info.append("+ " + t("fix.wires", path=e.path) + "\n", style="#4cc38a")
            counts = plan.counts()
            if counts:
                info.append(f"{t('fix.by_axis')}: " + " · ".join(
                    f"{k} {v}" for k, v in sorted(counts.items())) + "\n", style=MUTED)
            if plan.skipped_dynamic:
                info.append("! " + t("fix.dynamic", n=plan.skipped_dynamic) + "\n", style="#e8c547")
            ok = verdict.ok
            info.append(("✓ " if ok else "✗ ") + (t("fix.verify.ok") if ok else t(
                "fix.verify.bad", why=", ".join(verdict.structural + verdict.unsafe))) + "\n",
                style="#4cc38a" if ok else "bold #ef5b4c")
        self.query_one("#plan-body", Static).update(info)
        self.query_one("#status", Static).update(self._warning())
        self.query_one("#sample", Static).update(_sample(plan))

    def _warning(self) -> Text:
        pv = self.pv
        if pv is None or not pv.plan.class_edits:
            return Text("")
        if pv.after.template > pv.before.template:
            return Text(t("fix.up"), style="bold #ef5b4c")
        if pv.drop < WORTH_AT:
            return Text(t("fix.small", drop=f"{pv.drop:.1f}", edits=len(pv.plan.class_edits)), style="#e8c547")
        return Text("")

    def _render_toggles(self) -> None:
        out = Text(f"{t('tui.axes')}  ", style=MUTED)
        for i, axis in enumerate(AXIS_KEYS):
            on_ = axis in self.axes
            out.append(f"{i + 1}", style="bold")
            out.append(f" {axis_label(axis)}  ", style="bold #7aa2f7" if on_ else "#3a3f4b strike")
        self.query_one("#axis-toggles", Static).update(out)

    def action_axis(self, index: int) -> None:
        if index < 0:
            self.axes = set(AXIS_KEYS)
        else:
            axis = AXIS_KEYS[index]
            if axis in self.axes and len(self.axes) > 1:
                self.axes.discard(axis)
            else:
                self.axes.add(axis)
        self.recompute()

    def action_archetype(self, step: int) -> None:
        self.turn = (self.turn + step) % len(ARCHETYPES)
        self.recompute()

    def action_diff(self) -> None:
        if self.pv is None or not self.pv.plan.class_edits:
            return
        path = os.path.join(self.project.root, A.STATE_DIR, "plan.diff")
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8", newline="") as fh:
            fh.write(D.unified(self.pv.result))
        self.notify(t("tui.diff.saved", path=os.path.relpath(path, self.project.root)))

    def action_apply(self) -> None:
        pv = self.pv
        if pv is None or not pv.plan.class_edits or self.verdict is None or not self.verdict.ok:
            return
        status = self.query_one("#status", Static)
        if not self.armed:
            self.armed = True
            warning = self._warning()
            if warning.plain:
                status.update(Text(t("tui.disarmed", why=warning.plain), style="bold #e8c547"))
            else:
                status.update(Text(t("tui.armed", edits=len(pv.plan.class_edits),
                                     files=len(pv.result.after)), style="bold #e8c547"))
            return
        self.armed = False
        try:
            A.write(self.project.root, pv.plan)
        except A.StaleEdit as exc:
            self.notify(str(exc), severity="error")
            return
        self.notify(t("tui.written", files=len(pv.result.after), before=f"{pv.before.template:.0f}",
                      after=f"{pv.after.template:.0f}"), timeout=8)
        self.app.rescan(previous=pv.before.template)

    def action_undo(self) -> None:
        touched = A.undo(self.project.root)
        if touched:
            self.notify(t("tui.undone", n=len(touched)))
            self.app.rescan()
        else:
            self.notify(t("tui.nothing_to_undo"))

    def action_back(self) -> None:
        self.app.pop_screen()


def _sample(plan, limit: int = 40) -> Text:
    out = Text()
    for e in plan.class_edits[:limit]:
        out.append(f"{e.path}:{e.line}\n", style="#7aa2f7")
        out.append(f"- {e.old.strip()}\n", style="#ef5b4c")
        out.append(f"+ {e.new.strip()}\n", style="#4cc38a")
    if len(plan.class_edits) > limit:
        out.append(f"… {len(plan.class_edits) - limit}\n", style=MUTED)
    return out


def _logo() -> Text:
    out = Text()
    out.append("ai", style="bold #8b8f98")
    out.append("slop", style="bold #ef5b4c")
    out.append("fixer", style="bold #4cc38a")
    return out
