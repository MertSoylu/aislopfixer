"""Low-level scanning helpers shared by the markup, class and CSS parsers.

Every function takes the text and an offset and returns an offset; none of them
raises on malformed input. A tolerant scanner that stops early under-reports,
which is the safe direction for a measurement.
"""

from __future__ import annotations

import re

IDENT_START = re.compile(r"[A-Za-z_$]")
IDENT = re.compile(r"[A-Za-z_$][\w$]*")


def skip_string(text: str, i: int) -> int:
    """``text[i]`` is a quote; return the offset just past its closing quote."""
    q = text[i]
    n = len(text)
    i += 1
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == q:
            return i + 1
        if c == "\n" and q != "`":
            return i          # unterminated: stop at the line end
        i += 1
    return n


def skip_line_comment(text: str, i: int) -> int:
    j = text.find("\n", i)
    return len(text) if j < 0 else j


def skip_block_comment(text: str, i: int, close: str = "*/") -> int:
    j = text.find(close, i + 2)
    return len(text) if j < 0 else j + len(close)


def skip_template(text: str, i: int) -> int:
    """``text[i]`` is a backtick; skip the template literal, ``${}`` included."""
    n = len(text)
    i += 1
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "`":
            return i + 1
        if c == "$" and i + 1 < n and text[i + 1] == "{":
            i = skip_balanced(text, i + 1)
            continue
        i += 1
    return n


def skip_regex(text: str, i: int) -> int:
    """``text[i]`` is the ``/`` opening a regex literal."""
    n = len(text)
    i += 1
    in_class = False
    while i < n:
        c = text[i]
        if c == "\\":
            i += 2
            continue
        if c == "\n":
            return i
        if in_class:
            if c == "]":
                in_class = False
        elif c == "[":
            in_class = True
        elif c == "/":
            i += 1
            while i < n and text[i].isalpha():
                i += 1
            return i
        i += 1
    return n


def skip_balanced(text: str, i: int) -> int:
    """``text[i]`` is ``{``, ``(`` or ``[``; return just past its partner.

    String, template and comment aware. Does not understand JSX text, so a
    lone apostrophe inside JSX inside the expression can run it long — callers
    that may hold JSX use the markup scanner instead.
    """
    pairs = {"{": "}", "(": ")", "[": "]"}
    stack = [pairs[text[i]]]
    n = len(text)
    i += 1
    while i < n and stack:
        c = text[i]
        if c in "\"'":
            i = skip_string(text, i)
            continue
        if c == "`":
            i = skip_template(text, i)
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "/":
            i = skip_line_comment(text, i)
            continue
        if c == "/" and i + 1 < n and text[i + 1] == "*":
            i = skip_block_comment(text, i)
            continue
        if c in pairs:
            stack.append(pairs[c])
        elif c == stack[-1]:
            stack.pop()
        i += 1
    return i


def mask(text: str, start: int, end: int) -> str:
    """Blank ``text[start:end]`` while keeping offsets and line numbers."""
    chunk = text[start:end]
    blank = "".join("\n" if c == "\n" else " " for c in chunk)
    return text[:start] + blank + text[end:]


_ARRAY_DECL = re.compile(
    r"(?:const|let|var)\s+([A-Za-z_$][\w$]*)\s*(?::[^=]{0,120})?=\s*\[", re.M)
_OBJECT_ARRAY = re.compile(r"\b([A-Za-z_$][\w$]*)\s*:\s*\[")


def array_lengths(text: str) -> dict[str, int]:
    """Literal arrays whose length can be read: ``const items = [a, b, c]``.

    Used to repeat a ``.map`` body as many times as the page really renders it.
    Also reads ``key: [ … ]`` inside objects (``data() { return { items: [..] } }``
    in Vue, ``export const site = { features: [..] }``). An array that cannot be
    read is simply absent, and the caller repeats once.
    """
    out: dict[str, int] = {}
    for pattern in (_ARRAY_DECL, _OBJECT_ARRAY):
        for m in pattern.finditer(text):
            name = m.group(1)
            if name in out:
                continue
            start = m.end() - 1
            n = count_items(text, start)
            if n:
                out[name] = n
    return out


def count_items(text: str, i: int) -> int:
    """Top-level entries of the array literal starting at ``text[i] == '['``."""
    end = skip_balanced(text, i)
    body = text[i + 1:end - 1]
    if not body.strip():
        return 0
    count = 1
    j = 0
    n = len(body)
    last_sig = ""
    while j < n:
        c = body[j]
        if c in "\"'":
            j = skip_string(body, j)
            last_sig = "v"
            continue
        if c == "`":
            j = skip_template(body, j)
            last_sig = "v"
            continue
        if c in "{([":
            j = skip_balanced(body, j)
            last_sig = "v"
            continue
        if c == "/" and j + 1 < n and body[j + 1] in "/*":
            j = (skip_line_comment if body[j + 1] == "/" else skip_block_comment)(body, j)
            continue
        if c == ",":
            count += 1
            last_sig = ","
        elif not c.isspace():
            last_sig = "v"
        j += 1
    if last_sig == ",":
        count -= 1          # trailing comma
    return count
