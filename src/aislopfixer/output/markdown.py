"""The report as GitHub-flavoured markdown: ``score --markdown`` and the PR comment."""

from __future__ import annotations

from .. import __version__
from ..i18n import t
from .data import report_data

URL = "https://github.com/MertSoylu/aislopfixer"
MARKER = "<!-- aislopfixer -->"


def _bar(value: float, width: int = 10) -> str:
    full = round(max(0.0, min(100.0, value)) / 100 * width)
    return "█" * full + "░" * (width - full)


def delta_text(head: float, base: float | None) -> str:
    if base is None:
        return ""
    d = round(head - base, 1)
    if abs(d) < 0.05:
        return f" ({t('md.unchanged')} {t('md.vs')})"
    arrow = "▲" if d > 0 else "▼"
    return f" ({arrow} {d:+.1f} {t('md.vs')})"


def render(data: dict, *, base: dict | None = None, limit: int = 5, marker: bool = False,
           heading: str = "###") -> str:
    out: list[str] = []
    if marker:
        out.append(MARKER)
    name = data["project"]
    if not data["measured"]:
        out.append(f"{heading} {t('md.title')} · {name}")
        out.append("")
        out.append(f"> {data['verdict']}")
        return "\n".join(out) + "\n"
    base_score = base["template_score"] if base and base.get("measured") else None
    score = data["template_score"]
    out.append(f"{heading} {t('md.title')} · {name}: {t('md.score')} **{score:.0f}**/100 "
               f"· {data['grade_label']}{delta_text(score, base_score)}")
    out.append("")
    out.append(f"> {data['verdict']}")
    out.append("")
    out.append(f"| {t('md.axis')} | {t('label.decisions')} | {t('label.repetition')} |")
    out.append("|---|---|---|")
    for axis in data["axes"].values():
        if not axis["measured"]:
            out.append(f"| {axis['label']} | — {t('label.unused')} | |")
            continue
        out.append(f"| {axis['label']} | `{_bar(axis['decisions'])}` {axis['decisions']:.0f} "
                   f"| {axis['repetition']:.0f} |")
    findings = data["findings"]
    if findings:
        out.append("")
        out.append(f"**{t('md.top')}**")
        out.append("")
        for f in findings[:limit]:
            drop = f"{f['worth']:.1f}"
            worth = f" · {t('label.worth', drop=drop)}" if f["worth"] >= 0.5 else ""
            fix = f" · {t('md.fixable')}" if f["fixable"] else ""
            where = ""
            if f["evidence"]:
                e = f["evidence"][0]
                where = f" — `{e['file']}:{e['line']}`"
            out.append(f"- **{f['title']}** ({f['stat']}{worth}{fix}){where}")
            out.append(f"  {f['fix']}")
        if len(findings) > limit:
            out.append(f"- _{t('md.more', n=len(findings) - limit)}_")
    c = data["coverage"]
    out.append("")
    out.append(f"<details><summary>{t('md.details')}</summary>")
    out.append("")
    out.append(t("coverage.line", markup=c["markup"], pages=c["pages"], elements=c["elements"],
                 rendered=c["rendered"], rewritable=c["rewritable"]))
    for note in data["notes"]:
        out.append(f"- {note}")
    out.append("")
    out.append("</details>")
    out.append("")
    out.append(f"<sub>{t('md.footer', url=URL, version=__version__)}</sub>")
    return "\n".join(out) + "\n"


def render_report(report, config_error: str = "", **kw) -> str:
    return render(report_data(report, config_error), **kw)
