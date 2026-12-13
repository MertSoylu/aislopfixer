"""Command line entry point."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from . import __version__
from .i18n import LANGS, set_lang, t

AXES = ("type", "color", "space", "layout", "shape", "material", "motion")


def _parser() -> argparse.ArgumentParser:
    from .system.archetypes import BY_KEY

    p = argparse.ArgumentParser(
        prog="aislopfixer",
        description="Measure how templated a web project's design is, derive a design system of "
                    "its own, and rewrite the class lists onto it. Offline and deterministic.")
    p.add_argument("--version", action="version", version=f"aislopfixer {__version__}")
    p.add_argument("--lang", choices=LANGS, help="output language (default: en, or $AISLOPFIXER_LANG)")
    sub = p.add_subparsers(dest="cmd")

    def common(sp: argparse.ArgumentParser) -> None:
        sp.add_argument("path", nargs="?", default=".", help="project directory (default: .)")
        sp.add_argument("--pages", action="append", default=[], metavar="DIR",
                        help="measure only the site under this path (repeatable)")

    s = sub.add_parser("score", help="print the template score and what drives it")
    common(s)

    f = sub.add_parser("fix", help="derive a design system and preview (or apply) the rewrite")
    common(f)
    f.add_argument("--axis", action="append", choices=AXES, default=[],
                   help="limit the rewrite to these axes (repeatable; default: all)")
    f.add_argument("--archetype", choices=sorted(BY_KEY), help="override the seeded archetype")
    f.add_argument("--diff", metavar="FILE", help="write the patch to FILE ('-' for stdout) instead of applying")
    f.add_argument("--apply", action="store_true", help="write the rewrite (asks first)")
    f.add_argument("--yes", "-y", action="store_true", help="do not ask before writing")

    u = sub.add_parser("undo", help="restore every file the last --apply changed")
    u.add_argument("path", nargs="?", default=".")
    return p


def _utf8_stdio() -> None:
    """A Windows pipe defaults to cp1252, which cannot print a bar or a ş."""
    for stream in (sys.stdout, sys.stderr):
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is not None:
            try:
                reconfigure(encoding="utf-8", errors="replace")
            except (ValueError, OSError):
                pass


def _dir(path: str) -> Path | None:
    root = Path(path)
    if not root.is_dir():
        print(f"aislopfixer: not a directory: {root}", file=sys.stderr)
        return None
    return root


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    p = _parser()
    args = p.parse_args(argv)
    set_lang(args.lang)
    if args.cmd is None:
        p.print_help()
        return 0
    if args.cmd == "score":
        return _score(args)
    if args.cmd == "fix":
        return _fix(args)
    if args.cmd == "undo":
        return _undo(args)
    return 2


def _score(args) -> int:
    from .engine.score import scan
    from .output.text import render

    root = _dir(args.path)
    if root is None:
        return 2
    report, project = scan(str(root), pages=tuple(args.pages))
    sys.stdout.write(render(report, project.config.error, path=args.path))
    return 0


def _fix(args) -> int:
    from .engine.model import Axis
    from .engine.score import scan
    from .output.fixtext import plan_lines, system_lines
    from .rewrite import apply as A
    from .rewrite import diff as D
    from .rewrite.preview import prepare, preview
    from .rewrite.verify import check

    root = _dir(args.path)
    if root is None:
        return 2
    scope = tuple(args.pages)
    report, project = scan(str(root), pages=scope)
    if not report.measured:
        from .output.explain import verdict
        print(verdict(report))
        return 1
    axes = frozenset(Axis(a) for a in args.axis) if args.axis else None
    system, plan = prepare(report, project, archetype=args.archetype, axes=axes, scope=scope)
    pv = preview(report, project, plan, scope)
    verdict = check(plan, pv.result)

    if args.diff:
        patch = D.unified(pv.result)
        if args.diff == "-":
            sys.stdout.write(patch)
        else:
            with open(args.diff, "w", encoding="utf-8", newline="") as fh:
                fh.write(patch)
            print(t("fix.diff.written", path=args.diff), file=sys.stderr)
        return 0 if verdict.ok else 1

    out = system_lines(system) + [""] + plan_lines(pv, verdict)
    print("\n".join(out))
    if not plan.class_edits:
        return 0
    if not verdict.ok:
        return 1
    if not args.apply:
        print("\n" + t("fix.next"))
        return 0
    files = len(pv.result.after)
    if not args.yes:
        if not sys.stdin.isatty():
            print(t("fix.noninteractive"), file=sys.stderr)
            return 1
        answer = input("\n" + t("fix.confirm", edits=len(plan.class_edits), files=files)).strip().lower()
        if answer not in ("y", "yes", "e", "evet"):
            print(t("fix.aborted"))
            return 1
    try:
        A.write(str(root), plan)
    except A.StaleEdit as exc:
        print(f"aislopfixer: the project changed while planning ({exc}); run again.", file=sys.stderr)
        return 1
    print(t("fix.written", files=files, path=os.fspath(args.path)))
    return 0


def _undo(args) -> int:
    from .rewrite import apply as A

    root = _dir(args.path)
    if root is None:
        return 2
    touched = A.undo(str(root))
    print(t("undo.done", n=len(touched)) if touched else t("undo.none"))
    return 0
