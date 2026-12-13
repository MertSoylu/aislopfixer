"""The report as plain data: the ``--json`` output and the input of every other format.

``schema`` is bumped on any incompatible change. Text fields are in the active
language; ids, numbers and paths are not.
"""

from __future__ import annotations

from .. import __version__
from ..engine.model import Report
from ..i18n import axis_label, lang
from . import explain

SCHEMA = 1


def report_data(report: Report, config_error: str = "") -> dict:
    c = report.coverage
    return {
        "schema": SCHEMA,
        "tool": {"name": "aislopfixer", "version": __version__},
        "lang": lang(),
        "project": report.name,
        "measured": report.measured,
        "template_score": round(report.template, 1),
        "grade": report.grade,
        "grade_label": explain.grade_label(report),
        "verdict": explain.verdict(report),
        "decisions": round(report.decisions, 1),
        "repetition": round(report.repetition, 1),
        "confidence": c.confidence,
        "stack": report.stack,
        "axes": {
            a.value: {
                "label": axis_label(a),
                "measured": r.measured,
                "decisions": round(r.decisions, 1),
                "repetition": round(r.repetition, 1),
                "default_share": round(r.default_share, 3),
                "entries": round(r.entries, 1),
                "uses": r.uses,
                "top": [[k, v] for k, v in r.top[:8]],
            }
            for a, r in report.axes.items() if a.visual
        },
        "findings": [
            {
                "id": f.id,
                "axis": f.axis.value,
                "severity": round(f.severity, 3),
                "stat": f.stat,
                "tell": f.tell,
                "fixable": f.fixable,
                "worth": round(f.drop, 1),
                "title": explain.title(f),
                "detail": explain.detail(f),
                "fix": explain.fix(f),
                "evidence": [{"file": e.file, "line": e.line, "snippet": e.snippet}
                             for e in f.evidence],
            }
            for f in report.findings
        ],
        "coverage": {
            "files": c.files, "markup": c.markup, "pages": c.pages, "elements": c.elements,
            "rendered": c.rendered, "rewritable": c.rewritable, "dynamic": c.dynamic,
            "skipped": dict(sorted(c.skipped.items())), "capped": c.capped,
            "unread_styles": c.unread_styles,
        },
        "roles": report.roles,
        "notes": explain.notes(report, config_error),
        "seconds": report.seconds,
    }
