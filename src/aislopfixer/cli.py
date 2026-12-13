"""Command line entry point."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from . import __version__
from .i18n import LANGS, set_lang


def _parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="aislopfixer",
        description="Measure how templated a web project's design is. Offline and deterministic.")
    p.add_argument("--version", action="version", version=f"aislopfixer {__version__}")
    p.add_argument("--lang", choices=LANGS, help="output language (default: en, or $AISLOPFIXER_LANG)")
    sub = p.add_subparsers(dest="cmd")
    s = sub.add_parser("score", help="print the template score of a project")
    s.add_argument("path", nargs="?", default=".")
    s.add_argument("--pages", action="append", default=[],
                   help="measure only the site under this path (repeatable)")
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
        from .engine.score import scan
        from .output.text import render
        root = Path(args.path)
        if not root.is_dir():
            print(f"aislopfixer: not a directory: {root}", file=sys.stderr)
            return 2
        report, project = scan(root, pages=tuple(args.pages))
        sys.stdout.write(render(report, project.config.error))
        return 0
    return 2
