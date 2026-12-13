"""Calibration against public repositories nobody tuned for this tool.

The corpus in :mod:`bench.cases` is a closed circuit: every page in it was
written here, so it can only prove the measurement is *consistent*. This is the
open circuit. Each entry names a public repository, the side it belongs on and
why; the run clones each one shallowly into a cache **outside** the repository,
scans it, and writes ``bench/field.md`` with the wrong rows left in and named.

There are three sides, not two. ``crafted`` is a commercial template made by a
design house: tuned type ramps, authored motion, varied structure. What makes
it a template is how many sites will *be* it, which is not a property of the
source. Those rows are judged against the band ``crafted_kit`` pins in the
corpus, read from there so the two cannot drift.

Nothing here is a gate, and no score is hand-tuned to make a row turn green: a
row on the wrong side either fixes the measurement or stays wrong in the table.

    python -m bench.field                 # clone what is missing, scan, write the table
    python -m bench.field --no-fetch      # scan the cache only
    python -m bench.field --only landwind
    python -m bench.field --transform     # also build, verify and measure the rewrite
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from aislopfixer.engine.score import scan

from .cases import CASES

CACHE = Path(os.environ.get("AISLOPFIXER_FIELD_CACHE", Path.home() / ".cache" / "aislopfixer-field"))
CLONE_TIMEOUT = 300
SIDE_AT = 50.0                     # at or above: reads as generated
CRAFTED_BAND = next(c.template for c in CASES if c.name == "crafted_kit")
MIN_ELEMENTS = 40                  # below this the scan has not seen a page: no verdict
OUT = Path(__file__).with_name("field.md")


@dataclass(frozen=True)
class Repo:
    name: str
    url: str
    side: str                      # template | crafted | designed
    note: str
    pages: tuple[str, ...] = ()


REPOS: tuple[Repo, ...] = (
    Repo("cruip-landing", "https://github.com/cruip/tailwind-landing-page-template", "crafted",
         "Tailwind landing template sold by a design house: tuned type ramp, authored motion"),
    Repo("cruip-open-react", "https://github.com/cruip/open-react-template", "crafted",
         "React landing template from the same house, same profile"),
    Repo("saas-starter", "https://github.com/mickasmt/next-saas-stripe-starter", "crafted",
         "SaaS starter on a shadcn token system; only its marketing route is measured",
         pages=("app/(marketing)",)),
    Repo("landwind", "https://github.com/themesberg/landwind", "template",
         "Free Tailwind landing page, the canonical shape"),
    Repo("tailwindtoolbox", "https://github.com/tailwindtoolbox/Landing-Page", "template",
         "Single-file Tailwind landing page"),
    # Both were labelled `template` in 0.7. Read again for 1.0, neither is a
    # generated page. Precedent tunes its display type (-0.02em tracking, its
    # own leading), staggers authored animations and ships its own display
    # face. next-enterprise was redesigned upstream ("colours and type follow
    # blazity.com"): its own neutral ramp, accent and type. What makes them
    # templates is how many projects start from them — the `crafted` argument.
    Repo("precedent", "https://github.com/steven-tey/precedent", "crafted",
         "Next.js starter by a designer: tuned display type, authored motion, own display face"),
    Repo("next-enterprise", "https://github.com/Blazity/next-enterprise", "crafted",
         "Enterprise boilerplate redesigned upstream on its owner's brand: own neutral ramp, accent and type"),
    Repo("nextjs-landing-starter", "https://github.com/ixartz/Next-js-Landing-Page-Starter-Template",
         "template", "Landing-page starter template"),
    Repo("bchiang-v4", "https://github.com/bchiang7/v4", "designed",
         "A portfolio with an authored type scale and its own palette"),
    Repo("leerob-site", "https://github.com/leerob/site", "designed",
         "A personal site: restrained, typographic, no landing kit"),
    Repo("tholman", "https://github.com/tholman/tholman.com", "designed",
         "A personal site with a point of view"),
    Repo("daisyui", "https://github.com/saadeghi/daisyui", "designed",
         "A component library's own site and demos"),
    Repo("hono-website", "https://github.com/honojs/website", "designed",
         "Docs site with an authored landing page"),
    Repo("nuxt-website", "https://github.com/nuxt/nuxt.com", "designed",
         "Nuxt's site: componentised and token-driven"),
    Repo("solid-site", "https://github.com/solidjs/solid-site", "designed",
         "A framework site with its own palette and layout language"),
)


@dataclass
class Row:
    repo: Repo
    template: float = 0.0
    decisions: float = 0.0
    repetition: float = 0.0
    elements: int = 0
    confidence: str = ""
    stack: str = ""
    seconds: float = 0.0
    error: str = ""
    commit: str = ""
    edits: int = -1
    after: float = -1.0
    second: int = -1
    verified: str = ""

    @property
    def judged(self) -> bool:
        return not self.error and self.elements >= MIN_ELEMENTS

    @property
    def correct(self) -> bool:
        if not self.judged:
            return False
        if self.repo.side == "crafted":
            lo, hi = CRAFTED_BAND
            return lo <= self.template <= hi
        return (self.template >= SIDE_AT) == (self.repo.side == "template")


_DONE = ".aislopfixer-clone-ok"


def clone(repo: Repo, fetch: bool) -> Path | None:
    """Shallow clone into the cache. An interrupted clone is not a cache hit."""
    target = CACHE / repo.name
    if (target / _DONE).exists():
        return target
    if target.exists():
        shutil.rmtree(target, ignore_errors=True)
    if not fetch:
        return None
    CACHE.mkdir(parents=True, exist_ok=True)
    try:
        done = subprocess.run(["git", "clone", "--depth", "1", "--single-branch", "--quiet",
                               repo.url, str(target)], capture_output=True, text=True,
                              timeout=CLONE_TIMEOUT)
    except (OSError, subprocess.TimeoutExpired):
        shutil.rmtree(target, ignore_errors=True)
        return None
    if done.returncode != 0:
        shutil.rmtree(target, ignore_errors=True)
        return None
    (target / _DONE).write_text(repo.url + "\n", encoding="utf-8")
    return target


def _commit(root: Path) -> str:
    try:
        done = subprocess.run(["git", "-C", str(root), "rev-parse", "--short=7", "HEAD"],
                              capture_output=True, text=True, timeout=30)
        return done.stdout.strip()
    except (OSError, subprocess.TimeoutExpired):
        return ""


def evaluate(repo: Repo, fetch: bool = True, transform: bool = False) -> Row:
    root = clone(repo, fetch)
    if root is None:
        return Row(repo, error="could not clone")
    t0 = time.perf_counter()
    try:
        report, project = scan(str(root), repo.pages)
    except Exception as exc:  # noqa: BLE001 - a crash is a row, not a stop
        return Row(repo, error=f"{type(exc).__name__}: {exc}")
    row = Row(repo, report.template, report.decisions, report.repetition, report.coverage.elements,
              report.coverage.confidence, ", ".join(report.stack), time.perf_counter() - t0,
              commit=_commit(root))
    if transform and row.judged:
        _transform(root, repo, report, project, row)
    return row


def _transform(root: Path, repo: Repo, report, project, row: Row) -> None:
    """Build the rewrite on a scratch copy, verify it, measure the result."""
    from aislopfixer.rewrite import apply as A
    from aislopfixer.rewrite.preview import prepare, preview
    from aislopfixer.rewrite.verify import check

    system, plan = prepare(report, project, scope=repo.pages)
    pv = preview(report, project, plan, repo.pages)
    verdict = check(plan, pv.result)
    row.edits = len(plan.class_edits)
    row.after = pv.after.template
    row.verified = "ok" if verdict.ok else f"{len(verdict.structural)} tree, {len(verdict.unsafe)} unsafe"
    if verdict.nonsense:
        row.verified += f", {len(verdict.nonsense)} contradictory"
    scratch = CACHE / f".{repo.name}-rewrite"
    shutil.rmtree(scratch, ignore_errors=True)
    shutil.copytree(root, scratch, ignore=shutil.ignore_patterns(".git", "node_modules"))
    try:
        A.write(str(scratch), plan)
        r2, p2 = scan(str(scratch), repo.pages)
        _, again = prepare(r2, p2, scope=repo.pages)
        row.second = len(again.class_edits)
    except A.StaleEdit:
        row.second = -2
    finally:
        shutil.rmtree(scratch, ignore_errors=True)


def table(rows: list[Row], transform: bool) -> str:
    judged = [r for r in rows if r.judged]
    right = sum(r.correct for r in judged)
    lo, hi = CRAFTED_BAND
    out = [
        "# Field calibration", "",
        "Generated by `python -m bench.field`. The corpus is a closed circuit: every case in it was "
        "written for this tool, so it can only show that the measurement is consistent. Nobody wrote "
        "the repositories below for it.", "",
        f"A template score of **{SIDE_AT:.0f}** or more reads as generated, below it as designed. "
        f"`crafted` rows are commercial templates made by design houses and are judged against the band "
        f"the corpus pins for `crafted_kit` ({lo:.0f}–{hi:.0f}). A scan that saw fewer than "
        f"{MIN_ELEMENTS} elements gives no verdict.", "",
        "Rows are pinned to the commit they were measured at: a repository that changes upstream "
        "can move, and the table says which version it is about.", "",
        f"**{right}/{len(judged)} on the right side**"
        + (f" · {len(rows) - len(judged)} without a verdict" if len(rows) > len(judged) else ""), "",
    ]
    head = "| repository | commit | expected | score | decisions | repetition | elements | coverage | time |"
    sep = "|---|---|---|---:|---:|---:|---:|---|---:|"
    if transform:
        head += " rewrite | after | 2nd pass | verified |"
        sep += "---:|---:|---:|---|"
    out += [head, sep]
    for r in rows:
        mark = "✓" if r.correct else ("·" if not r.judged else "✗")
        if r.error:
            out.append(f"| `{r.repo.name}` {mark} | | {r.repo.side} | {r.error} | | | | | |"
                       + (" | | | |" if transform else ""))
            continue
        line = (f"| [`{r.repo.name}`]({r.repo.url}) {mark} | `{r.commit}` | {r.repo.side} | "
                f"{r.template:.1f} | {r.decisions:.1f} | "
                f"{r.repetition:.1f} | {r.elements} | {r.confidence} | {r.seconds:.1f}s |")
        if transform:
            line += (f" {r.edits if r.edits >= 0 else '–'} | {r.after:.1f} | {r.second} | {r.verified} |"
                     if r.edits >= 0 else " – | – | – | – |")
        out.append(line)
    wrong = [r for r in judged if not r.correct]
    out += ["", "## Why each repository is on its side", ""]
    out += [f"- **{r.repo.name}** ({r.repo.side}): {r.repo.note}" for r in rows]
    if wrong:
        out += ["", "## Wrong rows", ""]
        out += [f"- **{r.repo.name}** measured {r.template:.1f}, expected {r.repo.side}." for r in wrong]
    out.append("")
    return "\n".join(out)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m bench.field")
    p.add_argument("--no-fetch", action="store_true")
    p.add_argument("--only", action="append", default=[])
    p.add_argument("--transform", action="store_true")
    p.add_argument("--no-write", action="store_true", help="print the table instead of writing field.md")
    p.add_argument("--check", action="store_true", help="exit 1 when a judged row is on the wrong side")
    p.add_argument("--summary", metavar="FILE", help="also append the table to FILE (a CI job summary)")
    args = p.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    rows = []
    for repo in REPOS:
        if args.only and repo.name not in args.only:
            continue
        row = evaluate(repo, fetch=not args.no_fetch, transform=args.transform)
        rows.append(row)
        status = row.error or f"{row.template:5.1f}  {'ok' if row.correct else 'WRONG' if row.judged else 'no verdict'}"
        extra = f"  rewrite {row.edits} edits → {row.after:.1f}, 2nd {row.second}, {row.verified}" if row.edits >= 0 else ""
        print(f"{repo.name:24} {repo.side:9} {status}{extra}", flush=True)
    text = table(rows, args.transform)
    if args.summary:
        with open(args.summary, "a", encoding="utf-8") as fh:
            fh.write(text)
    if args.no_write or args.only:
        print()
        print(text)
    else:
        OUT.write_text(text, encoding="utf-8")
        print(f"\nwrote {OUT}")
    if args.check and any(r.judged and not r.correct for r in rows):
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
