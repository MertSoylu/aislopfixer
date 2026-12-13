"""Forecast the rewrite by running it, not by modelling it.

The same plan is applied in memory — token file and wiring included, because
the next scan will read them — and the project is measured again by the same
pipeline. The number shown before a write is the number the next scan reports.
"""

from __future__ import annotations

from dataclasses import dataclass

from ..engine.model import Axis, Report
from ..engine.project import Project
from ..engine.score import scan
from ..system.derive import System, derive
from . import apply as A
from .plan import Plan, build


@dataclass
class Preview:
    before: Report
    after: Report
    plan: Plan
    result: A.Result

    @property
    def drop(self) -> float:
        return round(self.before.template - self.after.template, 1)


def prepare(report: Report, project: Project, *, archetype: str | None = None, offset: int = 0,
            axes: frozenset[Axis] | None = None, scope: tuple[str, ...] = ()) -> tuple[System, Plan]:
    system = derive(project.root, report, archetype=archetype, offset=offset)
    return system, build(project, system, scope=scope or project.config.pages, axes=axes)


def preview(report: Report, project: Project, plan: Plan, scope: tuple[str, ...] = ()) -> Preview:
    result = A.render(project.root, plan)
    after, _ = scan(project.root, scope or project.config.pages, overrides=dict(result.after),
                    config=project.config)
    return Preview(report, after, plan, result)
