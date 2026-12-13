"""The words around the numbers: verdict, coverage notes, finding text."""

from __future__ import annotations

from ..engine.model import Finding, Report
from ..i18n import finding_text, t


def verdict(report: Report) -> str:
    if not report.measured:
        return t("verdict.unmeasured")
    if report.coverage.confidence == "partial":
        return t("verdict.partial")
    s = report.template
    if s >= 70:
        return t("verdict.template")
    if s >= 50:
        return t("verdict.near-template")
    if s >= 30:
        return t("verdict.mixed.repeat" if report.repetition >= 55 else "verdict.mixed.plain")
    return t("verdict.designed")


def grade_label(report: Report) -> str:
    return t(f"grade.{report.grade}")


def notes(report: Report, config_error: str = "") -> list[str]:
    """What the measurement could not read, said out loud. Never a verdict."""
    c = report.coverage
    out: list[str] = []
    if config_error:
        out.append(t("note.config", error=config_error))
    foreign = {k.split(":", 1)[1]: n for k, n in c.skipped.items() if k.startswith("template:")}
    if foreign:
        out.append(t("note.foreign", n=sum(foreign.values()), kinds=", ".join(sorted(foreign))))
    prose = sum(n for k, n in c.skipped.items() if k.startswith("prose:"))
    if prose:
        out.append(t("note.prose", n=prose))
    if c.skipped.get("generated"):
        out.append(t("note.generated", n=c.skipped["generated"]))
    if c.skipped.get("minified"):
        out.append(t("note.minified", n=c.skipped["minified"]))
    if c.capped:
        shown = ", ".join(c.capped[:3]) + (f" (+{len(c.capped) - 3})" if len(c.capped) > 3 else "")
        out.append(t("note.capped", n=len(c.capped), pages=shown))
    if c.unread_styles:
        out.append(t("note.unread_styles", n=c.unread_styles))
    if c.dynamic:
        out.append(t("note.dynamic", n=c.dynamic))
    return out


def title(f: Finding) -> str:
    return finding_text(f.id, "title", f.params)


def detail(f: Finding) -> str:
    return finding_text(f.id, "detail", f.params)


def fix(f: Finding) -> str:
    return finding_text(f.id, "fix", f.params)
