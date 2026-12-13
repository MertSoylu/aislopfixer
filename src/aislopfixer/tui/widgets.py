"""Small rendering helpers shared by the screens. Pure functions over rich Text."""

from __future__ import annotations

from rich.text import Text

from ..engine.model import Report
from ..i18n import axis_label, t

GRADE_COLOR = {"template": "#ef5b4c", "near-template": "#f58c3a", "mixed": "#e8c547",
               "designed": "#4cc38a", "unmeasured": "#8b8f98"}
DECISION = "#7aa2f7"
REPEAT = "#ef5b4c"
MUTED = "#8b8f98"


def bar(value: float, width: int, color: str) -> Text:
    value = max(0.0, min(100.0, value))
    cells = value / 100 * width
    full = int(cells)
    part = " ▏▎▍▌▋▊▉"[int((cells - full) * 8)] if full < width else ""
    out = Text("█" * full, style=color)
    if part.strip():
        out.append(part, style=color)
    out.append("·" * (width - full - (1 if part.strip() else 0)), style="#3a3f4b")
    return out


def axes_table(report: Report, width: int = 14) -> Text:
    out = Text()
    head = Text(f"{'':<18}", style=MUTED)
    head.append(f"{t('label.decisions'):<{width + 6}}", style=DECISION)
    head.append(t("label.repetition"), style=REPEAT)
    out.append(head)
    out.append("\n")
    for axis, a in report.axes.items():
        if not axis.visual:
            continue
        out.append(f"{axis_label(axis):<18}", style="bold" if a.measured else MUTED)
        if not a.measured:
            out.append(t("label.unused"), style=MUTED)
            out.append("\n")
            continue
        out.append_text(bar(a.decisions, width, DECISION))
        out.append(f" {a.decisions:>3.0f}  ", style=DECISION)
        out.append_text(bar(a.repetition, width, REPEAT))
        out.append(f" {a.repetition:>3.0f}", style=REPEAT)
        out.append("\n")
    return out


def swatches(colors: dict[str, str]) -> Text:
    out = Text()
    for name, value in colors.items():
        out.append("  ", style=f"on {value}")
        out.append(f" {name:<14}", style="bold")
        out.append(f"{value}\n", style=MUTED)
    return out
