"""A unified diff of a plan that ``git apply`` accepts as is."""

from __future__ import annotations

import difflib

from .apply import Raw, Result


def _lines(text: str, crlf: bool) -> list[str]:
    if crlf:
        text = text.replace("\n", "\r\n")
    return text.splitlines(keepends=True)


def unified(result: Result, context: int = 3) -> str:
    out: list[str] = []
    for path in sorted(result.after):
        raw: Raw | None = result.before.get(path)
        new_text = result.after[path]
        crlf = raw.crlf if raw else False
        bom = "\ufeff" if raw and raw.bom else ""
        old = _lines(bom + raw.text, crlf) if raw else []
        new = _lines(bom + new_text, crlf)
        if raw is not None and old == new:
            continue
        out.append(f"diff --git a/{path} b/{path}\n")
        if raw is None:
            out.append("new file mode 100644\n")
        body = list(difflib.unified_diff(old, new, "/dev/null" if raw is None else f"a/{path}",
                                         f"b/{path}", n=context))
        for line in body:
            if line.startswith(("---", "+++")):
                out.append(line.rstrip("\r\n") + "\n")
                continue
            if line.endswith("\n"):
                out.append(line)
            else:
                out.append(line + "\n\\ No newline at end of file\n")
    return "".join(out)


def stat(result: Result) -> list[tuple[str, int, int]]:
    """``(path, added, removed)`` per file."""
    rows = []
    for path in sorted(result.after):
        raw = result.before.get(path)
        old = raw.text.splitlines() if raw else []
        new = result.after[path].splitlines()
        added = removed = 0
        for line in difflib.unified_diff(old, new, n=0, lineterm=""):
            if line.startswith("+") and not line.startswith("+++"):
                added += 1
            elif line.startswith("-") and not line.startswith("---"):
                removed += 1
        if added or removed:
            rows.append((path, added, removed))
    return rows
