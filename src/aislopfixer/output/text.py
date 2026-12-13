"""Plain-text report for a terminal or a log. No colour codes: the TUI does colour."""

from __future__ import annotations

from ..engine.model import Report
from ..i18n import axis_label, t
from . import explain


def render(report: Report, config_error: str = "", limit: int = 8, path: str = ".") -> str:
    lines: list[str] = []
    name = report.name or report.root
    if not report.measured:
        lines.append(f"{name}: {explain.verdict(report)}")
        return "\n".join(lines) + "\n"
    lines.append(f"{name}  {t('label.template')} {report.template:.0f}/100 "
                 f"({explain.grade_label(report)})")
    lines.append(f"  {t('label.decisions')} {report.decisions:.0f} · "
                 f"{t('label.repetition')} {report.repetition:.0f}")
    lines.append(f"  {explain.verdict(report)}")
    lines.append("")
    for axis, a in report.axes.items():
        if not axis.visual:
            continue
        if not a.measured:
            lines.append(f"  {axis_label(axis):<18} {t('label.unused')}")
            continue
        bar = "█" * round(a.decisions / 10) + "·" * (10 - round(a.decisions / 10))
        lines.append(f"  {axis_label(axis):<18} {bar} {a.decisions:5.1f}  "
                     f"{t('label.repetition')} {a.repetition:.0f}")
    if report.findings:
        lines.append("")
        lines.append(f"  {t('label.findings')} ({len(report.findings)})")
        for f in report.findings[:limit]:
            worth = f"  {t('label.worth', drop=f'{f.drop:.1f}')}" if f.drop >= 0.5 else ""
            lines.append(f"  · {explain.title(f)}  [{f.stat}]{worth}")
            if f.evidence:
                e = f.evidence[0]
                lines.append(f"      {e.file}:{e.line}")
    c = report.coverage
    lines.append("")
    lines.append("  " + t("coverage.line", markup=c.markup, pages=c.pages, elements=c.elements,
                          rendered=c.rendered, rewritable=c.rewritable))
    for note in explain.notes(report, config_error):
        lines.append(f"  ! {note}")
    if any(f.fixable for f in report.findings):
        lines.append("")
        lines.append("  " + t("hint.fix", path=path))
    return "\n".join(lines) + "\n"
