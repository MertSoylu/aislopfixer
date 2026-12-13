"""Plain-text description of a derived system and a planned rewrite."""

from __future__ import annotations

from ..i18n import lang, t
from ..rewrite.preview import Preview
from ..rewrite.verify import Check
from ..system.derive import System, first_family
from ..system.emit import wiring_hint

WORTH_AT = 3.0      # points: below this the tool does not recommend itself


def system_lines(system: System) -> list[str]:
    a = system.archetype
    accent = t("fix.accent.kept" if system.inherited_hue else "fix.accent.derived")
    rows = [
        (t("fix.archetype"), f"{a.name} — {a.note}"),
        (t("fix.type"), f"{first_family(system.families['display'])} / "
                        f"{first_family(system.families['body'])} · {a.ratio}× · "
                        f"{system.sizes['body']} → {system.sizes['display']}"),
        (t("fix.accent"), f"{system.colors['accent']} ({system.accent_hue:.0f}°, {accent})"),
        (t("fix.rhythm"), " · ".join(f"{k} {v}" for k, v in system.bands.items())),
        (t("fix.measures"), " · ".join(f"{k} {v}" for k, v in system.measures.items())),
        (t("fix.radius"), " · ".join(f"{k} {v}" for k, v in system.radii.items())),
    ]
    out = [t("fix.system")]
    out += [f"  {k:<12} {v}" for k, v in rows]
    out.append(f"  {t('fix.doctrine')}")
    out += [f"    · {rule}" for rule in system.doctrine(lang())]
    return out


def plan_lines(pv: Preview, verdict: Check) -> list[str]:
    plan = pv.plan
    edits = len(plan.class_edits)
    if not edits:
        return [t("fix.nothing")]
    files = len({e.path for e in plan.class_edits})
    out = [t("fix.plan", edits=edits, files=files)]
    counts = plan.counts()
    if counts:
        out.append(f"  {t('fix.by_axis')}: " + " · ".join(f"{k} {v}" for k, v in sorted(counts.items())))
    for path in plan.created:
        out.append("  + " + t("fix.creates", path=path))
    for e in plan.edits:
        if e.wiring:
            out.append("  + " + t("fix.wires", path=e.path))
    hint = wiring_hint(plan.target, "tailwind" in pv.before.stack)
    if hint:
        out.append("  ! " + t("fix.manual", hint=hint))
    if plan.skipped_dynamic:
        out.append("  ! " + t("fix.dynamic", n=plan.skipped_dynamic))
    if pv.result.refused:
        out.append("  ! " + t("fix.refused", n=len(pv.result.refused),
                               files=", ".join(pv.result.refused[:4])))
    out.append("")
    out.append(t("fix.score", before=f"{pv.before.template:.1f}", after=f"{pv.after.template:.1f}"))
    if pv.after.template > pv.before.template:
        out.append(t("fix.up"))
    elif pv.drop < WORTH_AT:
        out.append(t("fix.small", drop=f"{pv.drop:.1f}", edits=edits))
    if verdict.ok:
        out.append(t("fix.verify.ok"))
    else:
        why = ", ".join((verdict.structural + verdict.unsafe)[:4])
        out.append(t("fix.verify.bad", why=why))
    return out
