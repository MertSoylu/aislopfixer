"""``python -m bench.run`` — score the corpus, check bands, twins and the margin.

Exit status is non-zero when any case leaves its band, a required finding is
missing or a forbidden one fires, a twin pair drifts apart, or the slop and
non-slop families stop separating. CI runs this on every push.
"""

from __future__ import annotations

import json
import sys
from dataclasses import dataclass

from aislopfixer.engine.score import scan

from .cases import CASES, TWIN_MARGIN, Case

MIN_MARGIN = 10.0


@dataclass
class Outcome:
    case: Case
    template: float
    decisions: float
    repetition: float
    fired: set[str]

    @property
    def missing(self) -> list[str]:
        return [o for o in self.case.must_observe if o not in self.fired]

    @property
    def spurious(self) -> list[str]:
        return [o for o in self.case.must_not_observe if o in self.fired]

    @property
    def in_band(self) -> bool:
        lo, hi = self.case.template
        dlo, dhi = self.case.decisions
        return lo <= self.template <= hi and dlo <= self.decisions <= dhi

    @property
    def ok(self) -> bool:
        return self.in_band and not self.missing and not self.spurious


def evaluate(case: Case) -> Outcome:
    report, _ = scan(case.path)
    return Outcome(case, report.template, report.decisions, report.repetition,
                   {f.id for f in report.findings})


def run() -> list[Outcome]:
    return [evaluate(c) for c in CASES]


def twin_gaps(outcomes: list[Outcome]) -> list[tuple[str, str, float]]:
    by = {o.case.name: o for o in outcomes}
    return [(o.case.name, by[o.case.twin_of].case.name, abs(o.template - by[o.case.twin_of].template))
            for o in outcomes if o.case.twin_of in by]


def margin(outcomes: list[Outcome]) -> tuple[float, float, float]:
    slop = [o.template for o in outcomes if o.case.family == "slop"]
    rest = [o.template for o in outcomes if o.case.family in ("middle", "clean")]
    return min(slop) - max(rest), min(slop), max(rest)


def main(argv: list[str] | None = None) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    outcomes = run()
    gaps = twin_gaps(outcomes)
    m, lo, hi = margin(outcomes)
    ok = all(o.ok for o in outcomes) and all(g <= TWIN_MARGIN for *_, g in gaps) and m >= MIN_MARGIN
    if "--json" in argv:
        print(json.dumps({
            "ok": ok, "margin": round(m, 1),
            "cases": [{"name": o.case.name, "family": o.case.family, "template": o.template,
                       "decisions": o.decisions, "repetition": o.repetition, "band": o.case.template,
                       "ok": o.ok, "missing": o.missing, "spurious": o.spurious} for o in outcomes],
            "twins": [{"a": a, "b": b, "gap": round(g, 1)} for a, b, g in gaps]}, indent=2))
        return 0 if ok else 1
    md = "--markdown" in argv
    width = max(len(o.case.name) for o in outcomes)
    if md:
        print("| case | family | template | decisions | repetition | band | |")
        print("|---|---|---:|---:|---:|---|---|")
    else:
        print(f"{'case':<{width}}  family  template  decisions  repetition  band      ")
        print("-" * (width + 60))
    for o in outcomes:
        lo_b, hi_b = o.case.template
        mark = "ok" if o.ok else "FAIL"
        if md:
            print(f"| `{o.case.name}` | {o.case.family} | {o.template:.1f} | {o.decisions:.1f} | "
                  f"{o.repetition:.1f} | {lo_b:.0f}–{hi_b:.0f} | {'✅' if o.ok else '❌'} |")
        else:
            print(f"{o.case.name:<{width}}  {o.case.family:<6}  {o.template:8.1f}  {o.decisions:9.1f}  "
                  f"{o.repetition:10.1f}  {lo_b:>3.0f}–{hi_b:<3.0f}  {mark}")
        if not md:
            for x in o.missing:
                print(f"{'':<{width}}    missing finding: {x}")
            for x in o.spurious:
                print(f"{'':<{width}}    false positive:  {x}")
            if not o.in_band:
                print(f"{'':<{width}}    out of band (decisions band {o.case.decisions})")
    print()
    for a, b, g in gaps:
        print(f"twin gap {a} / {b}: {g:.1f} (limit {TWIN_MARGIN:.0f})  {'ok' if g <= TWIN_MARGIN else 'FAIL'}"
              + ("  " if md else ""))
    print(f"\nseparation margin: {m:.1f} points (lowest template {lo:.1f} · highest other {hi:.1f}, "
          f"required ≥ {MIN_MARGIN:.0f})")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
