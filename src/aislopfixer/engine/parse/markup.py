"""Tolerant element-tree builder for HTML, JSX/TSX, Vue, Svelte, Astro and MDX.

Two dialects share one builder:

* **JSX** is entered from JavaScript. The code scanner skips strings,
  comments, template literals and regex literals, and starts an element only
  where an expression can begin (after ``(``, ``=``, ``return``, ``=>`` …), so
  ``a < b`` and ``Array<string>`` stay code. A JSX element either parses
  completely — every tag closed by its own name — or is rolled back and the
  ``<`` is read as an operator. Expressions inside JSX are scanned as code
  again, which is how ``{items.map(i => <Card/>)}`` yields a ``Card`` marked as
  repeated over ``items``.
* **HTML** (and the template half of the single-file formats) is parsed the
  forgiving way browsers do: unknown closers are ignored, a closer pops to its
  opener, void elements never open. Svelte ``{#each}`` blocks and Vue
  ``v-for`` mark loop roots; Astro and MDX ``{…}`` expressions are scanned as
  code, so the JSX inside them is found too.

The builder never raises. Malformed input yields fewer elements.
"""

from __future__ import annotations

import bisect
import html
import re
import sys
from dataclasses import dataclass, field

from ..model import Attr, Element
from .lexer import (IDENT, skip_balanced, skip_block_comment, skip_line_comment,
                    skip_regex, skip_string)

sys.setrecursionlimit(max(sys.getrecursionlimit(), 6000))

VOID = frozenset({
    "area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta",
    "param", "source", "track", "wbr",
})
RAW_TEXT = frozenset({"script", "style", "textarea"})
# Wrappers that render nothing of their own. Their children are re-parented.
TRANSPARENT = frozenset({"template", "Fragment", "React.Fragment"})

_TAG = re.compile(r"[A-Za-z][\w.\-:]*")
_JSX_TAG = re.compile(r"[A-Za-z_$][\w$.\-:]*")
_ATTR_NAME = re.compile(r"[^\s=/>{\"']+")
_HTML_ATTR = re.compile(r"[^\s=/>\"']+")
_WS = " \t\r\n"
# A JSX element may start after one of these, or after one of the words below.
_JSX_PREV = frozenset("(,=:?[{;!&|>")
_JSX_WORDS = frozenset({"return", "yield", "default", "case", "await", "else", "do"})
_REGEX_PREV = frozenset("(,=:?[{;!&|+-*%<>~^")
_EACH = re.compile(r"#each\s+(.+?)\s+as\b", re.S)
_V_FOR = re.compile(r"\bin\s+([\w$.]+)|\bof\s+([\w$.]+)")
_HOLE = re.compile(r"\{\s*(?:this\.)?(?:props\.)?children\s*\}")
_MAP_RECEIVER = re.compile(r"([A-Za-z_$][\w$]*(?:\??\.[A-Za-z_$][\w$]*)*)\s*\??\.\s*$")


@dataclass
class Markup:
    elements: list[Element] = field(default_factory=list)
    styles: list[tuple[int, int]] = field(default_factory=list)   # css bodies
    scripts: list[tuple[int, int]] = field(default_factory=list)  # code bodies


class _Builder:
    def __init__(self, text: str):
        self.text = text
        self.n = len(text)
        self.els: list[Element] = []
        self._nl = [i for i, c in enumerate(text) if c == "\n"]
        self.styles: list[tuple[int, int]] = []
        self.scripts: list[tuple[int, int]] = []

    def line(self, offset: int) -> int:
        return bisect.bisect_right(self._nl, offset - 1) + 1

    def new(self, tag: str, start: int, parent: int, loop: str = "") -> int:
        self.els.append(Element(tag=tag, start=start, end=start, line=self.line(start),
                                parent=parent, loop=loop))
        return len(self.els) - 1

    def add_text(self, idx: int, chunk: str) -> None:
        if idx < 0:
            return
        chunk = " ".join(chunk.split())
        if "&" in chunk:
            chunk = html.unescape(chunk)
        if chunk:
            el = self.els[idx]
            el.text = f"{el.text} {chunk}" if el.text else chunk

    # ------------------------------------------------------------ JS / JSX

    def code(self, i: int, parent: int, stop: str | None = None) -> int:
        """Scan JavaScript from ``i``; return the offset of ``stop`` (or end).

        JSX found on the way is added under ``parent``.
        """
        text, n = self.text, self.n
        prev = ""
        word = ""
        brackets: list[tuple[str, str | None]] = []
        pending_map: str | None = None
        while i < n:
            c = text[i]
            if c in _WS:
                i += 1
                continue
            if stop is not None and not brackets and c == stop:
                return i
            if c in "\"'":
                i = skip_string(text, i)
                prev, word = "v", ""
                continue
            if c == "`":
                i = self._template(i, parent)
                prev, word = "v", ""
                continue
            if c == "/":
                nxt = text[i + 1] if i + 1 < n else ""
                if nxt == "/":
                    i = skip_line_comment(text, i)
                    continue
                if nxt == "*":
                    i = skip_block_comment(text, i)
                    continue
                if prev == "" or prev in _REGEX_PREV or word in _JSX_WORDS:
                    i = skip_regex(text, i)
                    prev, word = "v", ""
                    continue
                prev, word = "/", ""
                i += 1
                continue
            if c in "([{":
                src = pending_map if c == "(" else None
                brackets.append((")]}"["([{".index(c)], src))
                pending_map = None
                prev, word = c, ""
                i += 1
                continue
            if c in ")]}":
                if brackets:
                    brackets.pop()
                elif stop is not None:
                    return i
                prev, word = c, ""
                i += 1
                continue
            if c == "<" and (prev == "" or prev in _JSX_PREV or word in _JSX_WORDS):
                loop = next((s for _, s in reversed(brackets) if s is not None), "")
                j = self.jsx(i, parent, loop)
                if j is not None:
                    i = j
                    prev, word = ")", ""
                    continue
                prev, word = "<", ""
                i += 1
                continue
            m = IDENT.match(text, i)
            if m is not None:
                w = m.group()
                end = m.end()
                pending_map = None
                if w in ("map", "flatMap") and m.start() > 0:
                    k = end
                    while k < n and text[k] in _WS:
                        k += 1
                    if k < n and text[k] == "(":
                        rm = _MAP_RECEIVER.search(text, max(0, m.start() - 120), m.start())
                        pending_map = rm.group(1).replace("?", "") if rm else "?"
                word, prev = w, "w"
                i = end
                continue
            if c.isdigit():
                while i < n and (text[i].isalnum() or text[i] in "._"):
                    i += 1
                prev, word = "v", ""
                continue
            prev, word = c, ""
            i += 1
        return i

    def _template(self, i: int, parent: int) -> int:
        text, n = self.text, self.n
        i += 1
        while i < n:
            c = text[i]
            if c == "\\":
                i += 2
                continue
            if c == "`":
                return i + 1
            if c == "$" and i + 1 < n and text[i + 1] == "{":
                i = self.code(i + 2, parent, stop="}") + 1
                continue
            i += 1
        return n

    def jsx(self, i: int, parent: int, loop: str) -> int | None:
        """Parse one JSX element at ``text[i] == '<'``; ``None`` rolls back."""
        text, n = self.text, self.n
        mark = len(self.els)
        j = i + 1
        if j < n and text[j] == ">":
            tag = ""
            j += 1
        else:
            m = _JSX_TAG.match(text, j)
            if m is None:
                return None
            tag = m.group()
            j = m.end()
            if j < n and text[j] not in _WS + "/>{":
                return None
        fragment = tag == "" or tag in TRANSPARENT
        if fragment:
            idx = parent
        else:
            idx = self.new(tag, i, parent, loop)
        if tag:
            j = self._jsx_attrs(j, idx if not fragment else parent, None if fragment else self.els[idx])
            if j is None:
                del self.els[mark:]
                return None
            if text.startswith("/>", j):
                if not fragment:
                    self.els[idx].end = j + 2
                return j + 2
            j += 1                       # past '>'
            if not fragment:
                self.els[idx].end = j
        # children: loop roots carry the loop only at the top
        while j < n:
            c = text[j]
            if c == "{":
                hole = _HOLE.match(text, j)
                if hole is not None:
                    h = self.new("#children", j, idx)
                    self.els[h].end = hole.end()
                    j = hole.end()
                    continue
                k = self.code(j + 1, idx, stop="}")
                if k >= n:
                    break
                j = k + 1
                continue
            if c == "<":
                if text.startswith("</", j):
                    k = text.find(">", j)
                    if k < 0:
                        break
                    if text[j + 2:k].strip() != tag:
                        break
                    return k + 1
                k = self.jsx(j, idx, loop if fragment else "")
                if k is None:
                    break
                j = k
                continue
            k = j
            while k < n and text[k] not in "{<":
                k += 1
            self.add_text(idx, text[j:k])
            j = k
        del self.els[mark:]
        return None

    def _jsx_attrs(self, j: int, owner: int, el: Element | None) -> int | None:
        text, n = self.text, self.n
        while j < n:
            while j < n and text[j] in _WS:
                j += 1
            if j >= n:
                return None
            if text.startswith("/>", j) or text[j] == ">":
                return j
            if text[j] == "{":                               # {...spread}
                k = self.code(j + 1, owner, stop="}")
                if k >= n:
                    return None
                if el is not None:
                    el.attrs.setdefault("{...}", Attr("{...}", text[j + 1:k], "expr", j + 1, k))
                j = k + 1
                continue
            m = _ATTR_NAME.match(text, j)
            if m is None:
                return None
            name = m.group()
            j = m.end()
            while j < n and text[j] in _WS:
                j += 1
            attr = Attr(name, "", "bare", j, j)
            if j < n and text[j] == "=":
                j += 1
                while j < n and text[j] in _WS:
                    j += 1
                if j >= n:
                    return None
                q = text[j]
                if q in "\"'":
                    k = text.find(q, j + 1)
                    if k < 0:
                        return None
                    attr = Attr(name, text[j + 1:k], "str", j + 1, k)
                    j = k + 1
                elif q == "{":
                    k = self.code(j + 1, owner, stop="}")
                    if k >= n:
                        return None
                    attr = Attr(name, text[j + 1:k], "expr", j + 1, k)
                    j = k + 1
                elif q == "<":
                    k = self.jsx(j, owner, "")
                    if k is None:
                        return None
                    attr = Attr(name, "", "expr", j, k)
                    j = k
                else:
                    return None
            if el is not None:
                el.attrs[name] = attr
        return None

    # ------------------------------------------------------------ HTML-like

    def html(self, lang: str, start: int = 0) -> None:
        text, n = self.text, self.n
        stack: list[int] = []
        # Svelte {#each} contexts: (stack depth at open, array expression)
        each: list[tuple[int, str]] = []
        braces = lang in ("svelte", "astro", "mdx")
        i = start
        while i < n:
            lt = text.find("<", i)
            br = text.find("{", i) if braces else -1
            j = min(x for x in (lt, br, n) if x >= 0)
            if j > i:
                self.add_text(stack[-1] if stack else -1, _strip_mustache(text[i:j]))
            if j >= n:
                break
            if text[j] == "{":
                if lang == "svelte":
                    k = skip_balanced(text, j)
                    block = text[j + 1:k - 1].strip()
                    if block.startswith("#each"):
                        m = _EACH.match(block)
                        each.append((len(stack), _loop_name(m.group(1)) if m else "?"))
                    elif block.startswith("/each") and each:
                        each.pop()
                    elif block.startswith("@render children"):
                        h = self.new("#children", j, stack[-1] if stack else -1)
                        self.els[h].end = k
                    i = k
                else:
                    parent = stack[-1] if stack else -1
                    i = self.code(j + 1, parent, stop="}") + 1
                continue
            # '<'
            if text.startswith("<!--", j):
                k = text.find("-->", j + 4)
                i = n if k < 0 else k + 3
                continue
            if text.startswith("<!", j) or text.startswith("<?", j):
                k = text.find(">", j)
                i = n if k < 0 else k + 1
                continue
            if text.startswith("</", j):
                m = _TAG.match(text, j + 2)
                k = text.find(">", j)
                if m is not None:
                    name = _norm_tag(m.group(), lang)
                    for depth in range(len(stack) - 1, -1, -1):
                        if self.els[stack[depth]].tag == name:
                            del stack[depth:]
                            break
                i = n if k < 0 else k + 1
                continue
            m = _TAG.match(text, j + 1)
            if m is None:
                self.add_text(stack[-1] if stack else -1, "<")
                i = j + 1
                continue
            tag = _norm_tag(m.group(), lang)
            parent = stack[-1] if stack else -1
            loop = each[-1][1] if each and each[-1][0] == len(stack) else ""
            idx = self.new(tag, j, parent, loop)
            k, closed = self._html_attrs(m.end(), idx, lang)
            el = self.els[idx]
            el.end = k
            vfor = el.attr("v-for")
            if vfor is not None:
                fm = _V_FOR.search(vfor)
                el.loop = (fm.group(1) or fm.group(2)) if fm else "?"
            low = tag.lower()
            if low in RAW_TEXT and not closed:
                close = text.lower().find(f"</{low}", k)
                body_end = n if close < 0 else close
                if low == "style":
                    self.styles.append((k, body_end))
                elif low == "script":
                    self.scripts.append((k, body_end))
                gt = text.find(">", body_end)
                i = n if gt < 0 else gt + 1
                continue
            if not closed and low not in VOID:
                stack.append(idx)
            i = k

    def _html_attrs(self, j: int, idx: int, lang: str) -> tuple[int, bool]:
        text, n = self.text, self.n
        el = self.els[idx]
        while j < n:
            while j < n and text[j] in _WS:
                j += 1
            if j >= n:
                return n, True
            if text.startswith("/>", j):
                return j + 2, True
            if text[j] == ">":
                return j + 1, False
            if text[j] == "{" and lang in ("svelte", "astro"):
                k = skip_balanced(text, j)
                inner = text[j + 1:k - 1].strip()
                if inner.startswith("..."):
                    el.attrs.setdefault("{...}", Attr("{...}", inner[3:], "expr", j + 1, k - 1))
                elif IDENT.fullmatch(inner):                 # {class} shorthand
                    el.attrs[inner] = Attr(inner, inner, "expr", j + 1, k - 1)
                j = k
                continue
            m = _HTML_ATTR.match(text, j)
            if m is None:
                j += 1
                continue
            name = m.group()
            j = m.end()
            while j < n and text[j] in _WS:
                j += 1
            if j < n and text[j] == "=":
                j += 1
                while j < n and text[j] in _WS:
                    j += 1
                if j >= n:
                    return n, True
                q = text[j]
                if q in "\"'":
                    k = text.find(q, j + 1)
                    if k < 0:
                        k = n
                    kind = "expr" if (name.startswith((":", "v-bind:", "@", "v-on:"))
                                      or name in ("v-if", "v-for", "v-show")) else "str"
                    el.attrs[name] = Attr(name, text[j + 1:k], kind, j + 1, k)
                    j = k + 1
                elif q == "{":
                    k = skip_balanced(text, j)
                    el.attrs[name] = Attr(name, text[j + 1:k - 1], "expr", j + 1, k - 1)
                    j = k
                else:
                    mv = re.compile(r"[^\s>]+").match(text, j)
                    val = mv.group() if mv else ""
                    if val.endswith("/") and text[j + len(val):j + len(val) + 1] == ">":
                        val = val[:-1]
                    el.attrs[name] = Attr(name, val, "str", j, j + len(val))
                    j += len(val)
            else:
                el.attrs[name] = Attr(name, "", "bare", j, j)
        return n, True

    # ------------------------------------------------------------ finish

    def finish(self) -> list[Element]:
        """Drop transparent wrappers, then fill children and depth."""
        els = self.els
        keep = [i for i, e in enumerate(els) if e.tag not in TRANSPARENT]
        if len(keep) != len(els):
            remap: dict[int, int] = {old: new for new, old in enumerate(keep)}

            def lift(p: int) -> int:
                while p >= 0 and p not in remap:
                    p = els[p].parent
                return remap.get(p, -1)

            out = []
            for old in keep:
                e = els[old]
                e.parent = lift(e.parent)
                out.append(e)
            els = out
        for e in els:
            e.children = []
        for i, e in enumerate(els):
            if e.parent >= 0:
                els[e.parent].children.append(i)
                e.depth = els[e.parent].depth + 1
            else:
                e.depth = 0
        return els


def _norm_tag(tag: str, lang: str) -> str:
    if lang == "html":
        return tag.lower()
    return tag if (tag[0].isupper() or "." in tag or "-" in tag) else tag.lower()


def _strip_mustache(chunk: str) -> str:
    if "{{" not in chunk:
        return chunk
    return re.sub(r"\{\{.*?\}\}", " ", chunk, flags=re.S)


def _loop_name(expr: str) -> str:
    expr = expr.strip()
    return expr if re.fullmatch(r"[\w$.]+", expr) else "?"


_FRONTMATTER = re.compile(r"\A\s*---\r?\n.*?\r?\n---", re.S)
_FENCE = re.compile(r"^(```|~~~).*?^\1", re.S | re.M)


def parse_markup(text: str, lang: str) -> Markup:
    """Build the element tree of one file."""
    b = _Builder(text)
    if lang == "jsx":
        b.code(0, -1)
    elif lang == "astro":
        fm = _FRONTMATTER.match(text)
        start = 0
        if fm is not None:
            b.scripts.append((0, fm.end()))
            start = fm.end()
        b.html(lang, start)
    elif lang == "mdx":
        masked = _FENCE.sub(lambda m: "".join("\n" if c == "\n" else " " for c in m.group()), text)
        b.text = masked
        b.html(lang)
        b.text = text
    else:
        b.html(lang)
    return Markup(elements=b.finish(), styles=b.styles, scripts=b.scripts)
