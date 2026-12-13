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
    fmt = s.add_mutually_exclusive_group()
    fmt.add_argument("--json", action="store_true", help="machine-readable report")
    fmt.add_argument("--markdown", action="store_true", help="GitHub-flavoured markdown")
    s.add_argument("-o", "--output", metavar="FILE", help="write to FILE instead of stdout")

    b = sub.add_parser("badge", help="write an SVG badge with the score")
    common(b)
    b.add_argument("-o", "--output", metavar="FILE", default="aislopfixer-badge.svg",
                   help="where to write the SVG (default: aislopfixer-badge.svg, '-' for stdout)")

    br = sub.add_parser("brief", help="markdown brief for a person or a coding agent")
    common(br)
    br.add_argument("-o", "--output", metavar="FILE", help="write to FILE instead of stdout")
    br.add_argument("--no-system", action="store_true", help="leave the derived system out")

    f = sub.add_parser("fix", help="derive a design system and preview (or apply) the rewrite")
    common(f)
    f.add_argument("--axis", action="append", choices=AXES, default=[],
                   help="limit the rewrite to these axes (repeatable; default: all)")
    f.add_argument("--archetype", choices=sorted(BY_KEY), help="override the seeded archetype")
    f.add_argument("--diff", metavar="FILE", help="write the patch to FILE ('-' for stdout) instead of applying")
    f.add_argument("--apply", action="store_true", help="write the rewrite (asks first)")
    f.add_argument("--yes", "-y", action="store_true", help="do not ask before writing")

    ui = sub.add_parser("tui", help="open the interactive interface (the default for a bare directory)")
    common(ui)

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


COMMANDS = ("score", "fix", "undo", "badge", "brief", "tui")


def _default_command(argv: list[str]) -> list[str]:
    """``aislopfixer ./site`` opens the interface; so does a bare ``aislopfixer``
    in a terminal. Anything else is left to argparse."""
    positional = [a for a in argv if not a.startswith("-")]
    if any(a in COMMANDS for a in positional):
        return argv
    if any(a in ("-h", "--help", "--version") for a in argv):
        return argv
    if positional and os.path.isdir(positional[0]):
        return _insert_command(argv, "tui")
    if not positional and sys.stdin.isatty() and sys.stdout.isatty():
        return _insert_command(argv, "tui")
    return argv


def _insert_command(argv: list[str], cmd: str) -> list[str]:
    out = list(argv)
    i = 0
    while i < len(out) and out[i].startswith("-"):
        i += 2 if out[i] == "--lang" else 1
    out.insert(i, cmd)
    return out


def _dir(path: str) -> Path | None:
    root = Path(path)
    if not root.is_dir():
        print(f"aislopfixer: not a directory: {root}", file=sys.stderr)
        return None
    return root


def main(argv: list[str] | None = None) -> int:
    _utf8_stdio()
    argv = list(sys.argv[1:] if argv is None else argv)
    argv = _default_command(argv)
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
    if args.cmd == "tui":
        root = _dir(args.path)
        if root is None:
            return 2
        from .tui.app import run
        return run(str(root), tuple(args.pages))
    if args.cmd == "badge":
        return _badge(args)
    if args.cmd == "brief":
        return _brief(args)
    return 2


def _emit(text: str, output: str | None) -> None:
    if not output or output == "-":
        sys.stdout.write(text)
        return
    with open(output, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)


def _score(args) -> int:
    from .engine.score import scan
    from .output.text import render

    root = _dir(args.path)
    if root is None:
        return 2
    report, project = scan(str(root), pages=tuple(args.pages))
    if args.json:
        import json

        from .output.data import report_data
        text = json.dumps(report_data(report, project.config.error), ensure_ascii=False, indent=2) + "\n"
    elif args.markdown:
        from .output.markdown import render_report
        text = render_report(report, project.config.error)
    else:
        text = render(report, project.config.error, path=args.path)
    _emit(text, args.output)
    return 0


def _badge(args) -> int:
    from .engine.score import scan
    from .output.badge import svg

    root = _dir(args.path)
    if root is None:
        return 2
    report, _ = scan(str(root), pages=tuple(args.pages))
    _emit(svg(report), args.output)
    if args.output != "-":
        print(t("badge.written", path=args.output))
        print(f"![{t('badge.label')}]({args.output})")
    return 0


def _brief(args) -> int:
    from .engine.score import scan
    from .output.brief import render
    from .system.derive import derive

    root = _dir(args.path)
    if root is None:
        return 2
    report, project = scan(str(root), pages=tuple(args.pages))
    system = None if args.no_system or not report.measured else derive(str(root), report)
    _emit(render(report, system), args.output)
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
