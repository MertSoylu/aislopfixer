"""A self-contained SVG badge in the familiar flat style. No network, no service."""

from __future__ import annotations

from html import escape

from ..engine.model import Report
from ..i18n import t
from . import explain

COLORS = {"template": "#e05d44", "near-template": "#fe7d37", "mixed": "#dfb317",
          "designed": "#3fb950", "unmeasured": "#9f9f9f"}

# Verdana 11px advance widths, coarse but stable: the badge must not depend on
# a font being installed to measure itself.
_NARROW = set("ijlt.,:;|!'Iı ")
_WIDE = set("mwMW@%")


def _width(text: str) -> int:
    w = 0.0
    for ch in text:
        w += 3.6 if ch in _NARROW else 9.5 if ch in _WIDE else 7.0
    return int(round(w)) + 10


def svg(report: Report) -> str:
    label = t("badge.label")
    value = f"{report.template:.0f} · {explain.grade_label(report)}" if report.measured \
        else explain.grade_label(report)
    color = COLORS.get(report.grade, COLORS["unmeasured"])
    lw, vw = _width(label), _width(value)
    total = lw + vw
    title = f"{label}: {value}"
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{total}" height="20" role="img" '
        f'aria-label="{escape(title)}">'
        f"<title>{escape(title)}</title>"
        '<linearGradient id="s" x2="0" y2="100%"><stop offset="0" stop-color="#bbb" stop-opacity=".1"/>'
        '<stop offset="1" stop-opacity=".1"/></linearGradient>'
        f'<clipPath id="r"><rect width="{total}" height="20" rx="3" fill="#fff"/></clipPath>'
        f'<g clip-path="url(#r)"><rect width="{lw}" height="20" fill="#555"/>'
        f'<rect x="{lw}" width="{vw}" height="20" fill="{color}"/>'
        f'<rect width="{total}" height="20" fill="url(#s)"/></g>'
        '<g fill="#fff" text-anchor="middle" font-family="Verdana,Geneva,DejaVu Sans,sans-serif" '
        'font-size="11">'
        f'<text x="{lw / 2:.1f}" y="15" fill="#010101" fill-opacity=".3">{escape(label)}</text>'
        f'<text x="{lw / 2:.1f}" y="14">{escape(label)}</text>'
        f'<text x="{lw + vw / 2:.1f}" y="15" fill="#010101" fill-opacity=".3">{escape(value)}</text>'
        f'<text x="{lw + vw / 2:.1f}" y="14">{escape(value)}</text></g></svg>\n'
    )
