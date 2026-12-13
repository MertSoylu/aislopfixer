"""A markdown brief for a person or a coding agent: what to change, in order.

The tool does the mechanical half itself (``aislopfixer fix``); the brief is
the other half, stated so that an agent can act on it without re-deriving the
measurement. Every item carries the measured number, real file:line positions
and a prescription; a finding without a prescription is noise and is dropped.
"""

from __future__ import annotations

from ..engine.model import Report
from ..i18n import lang, t
from ..system.derive import System, first_family
from ..system.emit import token_pairs
from . import explain

NEVER = "space.shared_band_wrapper"


def render(report: Report, system: System | None = None) -> str:
    out = [f"# {t('brief.title', name=report.name)}", ""]
    if not report.measured:
        return "\n".join(out + [explain.verdict(report), ""])
    out.append(t("brief.intro", score=f"{report.template:.0f}", grade=explain.grade_label(report),
                 decisions=f"{report.decisions:.0f}", repetition=f"{report.repetition:.0f}"))
    out.append("")
    out.append(f"> {explain.verdict(report)}")
    findings = [f for f in report.findings if explain.fix(f)]
    if not findings:
        return "\n".join(out + ["", t("brief.clean"), ""])
    auto = [f for f in findings if f.fixable]
    never = [f for f in findings if f.id == NEVER]
    manual = [f for f in findings if not f.fixable and f.id != NEVER]

    if auto:
        out += ["", f"## {t('brief.auto')}", "", t("brief.auto.note"), ""]
        out += [f"- {explain.title(f)} — {f.stat}" for f in auto]
    if manual:
        out += ["", f"## {t('brief.manual')}"]
        for i, f in enumerate(manual, 1):
            out += _item(i, f)
    if never:
        out += ["", f"## {t('brief.never')}"]
        for i, f in enumerate(never, 1):
            out += _item(i, f)
    if system is not None:
        out += ["", f"## {t('brief.system')}", "", t("brief.system.note"), "",
                f"**{system.name}** — {system.archetype.note}. "
                f"{first_family(system.families['display'])} / {first_family(system.families['body'])}, "
                f"ratio {system.archetype.ratio}.", ""]
        out += [f"- {rule}" for rule in system.doctrine(lang())]
        out += ["", "```css"]
        out += [f"{prop}: {value};" for _, prop, value in token_pairs(system)]
        out += ["```"]
    out += ["", f"## {t('brief.rules')}", ""]
    out += [f"{i}. {t(f'brief.rule.{i}')}" for i in range(1, 6)]
    return "\n".join(out) + "\n"


def _item(i: int, f) -> list[str]:
    worth = f" — {t('label.worth', drop=f'{f.drop:.1f}')}" if f.drop >= 0.5 else ""
    lines = ["", f"### {i}. {explain.title(f)}{worth}", "",
             f"**{t('brief.measured')}:** {f.stat}. {explain.detail(f)}", "",
             f"**{t('brief.do')}:** {explain.fix(f)}"]
    if f.evidence:
        lines += ["", f"**{t('brief.where')}:**", ""]
        lines += [f"- `{e.file}:{e.line}` — `{e.snippet[:100]}`" for e in f.evidence[:6]]
    return lines
