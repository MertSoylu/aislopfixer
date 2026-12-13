"""Class attributes and class *expressions*: what reaches an element, and what
may be rewritten.

``className={cn("px-4", active && "bg-accent", size === "lg" ? "py-3" : "py-2")}``
is evaluated, not scraped. Without bindings every branch counts (the union);
with the props a component was called with, a decidable condition collapses to
the branch that renders. Two rules keep it honest:

* a token welded to an interpolation (`` `py-${n}` ``) yields nothing — a
  partial token is not a class;
* a comparison operand (``tone === "muted"``) is not a class either.

Only plain text that *always* reaches the element is offered to the rewriter
(:class:`ClassSlot`). Everything else is measured and counted as dynamic.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from ..model import Attr, ClassSlot, Element

CLASS_ATTRS = ("class", "className", ":class", "v-bind:class", "class:list", "classList")
_CLASS_FNS = frozenset({"cn", "clsx", "cx", "classnames", "classNames", "twMerge", "tw", "twJoin", "cva"})

_TOKEN = re.compile(r"""
    (?P<ws>\s+)
  | (?P<str>"(?:\\.|[^"\\\n])*"|'(?:\\.|[^'\\\n])*')
  | (?P<tpl>`)
  | (?P<num>\d+(?:\.\d+)?)
  | (?P<ident>[A-Za-z_$][\w$]*)
  | (?P<op>\.\.\.|===|!==|==|!=|<=|>=|&&|\|\||\?\?|\?\.|=>|[?:!.,()\[\]{}<>+\-*/%=])
""", re.X)


@dataclass
class Tok:
    kind: str           # str | tpl | num | ident | op | end
    text: str
    start: int          # offset of the body in the *source document*
    end: int
    parts: list = field(default_factory=list)   # template: [(is_expr, text, offset)]


def tokenize(expr: str, base: int = 0) -> list[Tok]:
    out: list[Tok] = []
    i, n = 0, len(expr)
    while i < n:
        m = _TOKEN.match(expr, i)
        if m is None:
            i += 1
            continue
        kind = m.lastgroup
        if kind == "ws":
            i = m.end()
            continue
        if kind == "tpl":
            parts, j = _template(expr, i, base)
            out.append(Tok("tpl", expr[i:j], base + i + 1, base + j - 1, parts))
            i = j
            continue
        text = m.group()
        if kind == "str":
            out.append(Tok("str", text[1:-1], base + m.start() + 1, base + m.end() - 1))
        else:
            out.append(Tok(kind, text, base + m.start(), base + m.end()))
        i = m.end()
    out.append(Tok("end", "", base + n, base + n))
    return out


def _template(expr: str, i: int, base: int) -> tuple[list, int]:
    parts: list = []
    n = len(expr)
    j = i + 1
    chunk_start = j
    while j < n:
        c = expr[j]
        if c == "\\":
            j += 2
            continue
        if c == "`":
            parts.append((False, expr[chunk_start:j], base + chunk_start))
            return parts, j + 1
        if c == "$" and j + 1 < n and expr[j + 1] == "{":
            parts.append((False, expr[chunk_start:j], base + chunk_start))
            depth, k = 1, j + 2
            while k < n and depth:
                if expr[k] == "{":
                    depth += 1
                elif expr[k] == "}":
                    depth -= 1
                elif expr[k] in "\"'`":
                    q = expr[k]
                    k += 1
                    while k < n and expr[k] != q:
                        k += 2 if expr[k] == "\\" else 1
                k += 1
            parts.append((True, expr[j + 2:k - 1], base + j + 2))
            j = k
            chunk_start = j
            continue
        j += 1
    parts.append((False, expr[chunk_start:n], base + chunk_start))
    return parts, n


@dataclass
class Val:
    classes: list[str] = field(default_factory=list)
    truth: bool | None = None
    literal: str | None = None
    modules: list[tuple[str, str]] = field(default_factory=list)   # (import, key)
    nullish: bool = False           # known to be undefined/null


_UNKNOWN = Val()


class _Eval:
    """A small Pratt-style evaluator over class expressions."""

    def __init__(self, toks: list[Tok], bindings: dict[str, object], modules: set[str]):
        self.t = toks
        self.i = 0
        self.b = bindings
        self.mods = modules

    def peek(self) -> Tok:
        return self.t[self.i]

    def take(self) -> Tok:
        tok = self.t[self.i]
        if tok.kind != "end":
            self.i += 1
        return tok

    def accept(self, op: str) -> bool:
        if self.peek().kind == "op" and self.peek().text == op:
            self.i += 1
            return True
        return False

    def expr(self) -> Val:
        v = self.ternary()
        while self.accept(","):
            w = self.ternary()
            v = _union(v, w)
        return v

    def ternary(self) -> Val:
        cond = self.or_()
        if self.accept("=>"):              # arrow function: evaluate its body
            return self.ternary()
        if not self.accept("?"):
            return cond
        a = self.ternary()
        self.accept(":")
        b = self.ternary()
        if cond.truth is True:
            return a
        if cond.truth is False:
            return b
        return _union(a, b, truth=None)

    def or_(self) -> Val:
        v = self.and_()
        while self.peek().kind == "op" and self.peek().text in ("||", "??"):
            self.take()
            w = self.and_()
            if v.truth is True:
                continue
            v = w if v.truth is False else _union(v, w)
        return v

    def and_(self) -> Val:
        v = self.cmp()
        while self.accept("&&"):
            w = self.cmp()
            if v.truth is False:
                continue
            v = Val(w.classes, w.truth if v.truth else None, None, w.modules)
        return v

    def add(self) -> Val:
        v = self.unary()
        while self.accept("+"):
            v = _union(v, self.unary(), truth=True)
        return v

    def cmp(self) -> Val:
        v = self.add()
        while self.peek().kind == "op" and self.peek().text in ("===", "!==", "==", "!=", "<", ">", "<=", ">="):
            op = self.take().text
            w = self.add()
            truth = None
            known = lambda x: x.literal is not None or x.nullish  # noqa: E731
            if known(v) and known(w):
                same = v.literal == w.literal and v.nullish == w.nullish
                if op in ("===", "=="):
                    truth = same
                elif op in ("!==", "!="):
                    truth = not same
            v = Val([], truth)                  # operands are never classes
        return v

    def unary(self) -> Val:
        if self.accept("!"):
            v = self.unary()
            return Val([], None if v.truth is None else not v.truth)
        if self.accept("..."):
            return self.unary()
        return self.postfix()

    def postfix(self) -> Val:
        tok = self.peek()
        name = tok.text if tok.kind == "ident" else None
        v = self.primary()
        path = name
        while True:
            if self.accept(".") or self.accept("?."):
                prop = self.take()
                if path is not None and prop.kind == "ident":
                    if path in self.mods:
                        v = Val(modules=[(path, prop.text)], truth=True)
                        path = None
                        continue
                    path = f"{path}.{prop.text}"
                    v = self._lookup(path) if path.startswith("props.") else _UNKNOWN
                else:
                    path = None
                    v = _UNKNOWN
                continue
            if self.accept("["):
                key = self.expr()
                self.accept("]")
                if path in self.mods and key.literal is not None:
                    v = Val(modules=[(path, key.literal)], truth=True)
                else:
                    v = _UNKNOWN
                path = None
                continue
            if self.accept("("):
                args = Val()
                if not self.accept(")"):
                    args = self.expr()
                    self.accept(")")
                fn = (path or "").split(".")[-1]
                v = _union(v, args, truth=True) if fn in ("join", "concat", "filter", "trim") \
                    else _union(args, Val(modules=v.modules), truth=True)
                path = None
                continue
            break
        return v

    def _lookup(self, name: str) -> Val:
        key = name[6:] if name.startswith("props.") else name
        if key in self.b:
            bound = self.b[key]
            if isinstance(bound, str):
                return Val(bound.split(), bool(bound), bound)
            if bound is True:
                return Val([], True)
            if bound is False:
                return Val([], False)
            if bound is None:
                return Val([], False, nullish=True)
        if name in ("true",):
            return Val([], True)
        if name == "false":
            return Val([], False)
        if name in ("null", "undefined"):
            return Val([], False, nullish=True)
        return Val()

    def primary(self) -> Val:
        tok = self.take()
        if tok.kind == "str":
            return Val(tok.text.split(), bool(tok.text), tok.text)
        if tok.kind == "num":
            return Val([], tok.text not in ("0", "0.0"), tok.text)
        if tok.kind == "tpl":
            return self._template(tok)
        if tok.kind == "ident":
            if tok.text in self.mods:
                return Val(truth=True)
            return self._lookup(tok.text)
        if tok.kind == "op":
            if tok.text == "(":
                if self.accept(")"):
                    return Val()
                v = self.expr()
                self.accept(")")
                return v
            if tok.text == "[":
                v = Val(truth=True)
                while not self.accept("]"):
                    if self.peek().kind == "end":
                        break
                    v = _union(v, self.ternary(), truth=True)
                    self.accept(",")
                return v
            if tok.text == "{":
                return self._object()
        return Val()

    def _object(self) -> Val:
        v = Val(truth=True)
        while not self.accept("}"):
            if self.peek().kind == "end":
                break
            key = self.take()
            if key.kind == "op" and key.text == "[":
                self.expr()
                self.accept("]")
                key = Tok("ident", "", 0, 0)
            value = Val(truth=None)
            if self.accept(":"):
                value = self.ternary()
            if key.kind in ("str", "ident") and key.text and value.truth is not False:
                v.classes.extend(key.text.split())
            self.accept(",")
        return v

    def _template(self, tok: Tok) -> Val:
        out: list[str] = []
        mods: list[tuple[str, str]] = []
        parts = tok.parts
        for k, (is_expr, text, off) in enumerate(parts):
            if is_expr:
                inner = evaluate(text, self.b, self.mods, base=off)
                out.extend(inner.classes)
                mods.extend(inner.modules)
                continue
            words = text.split()
            if not words:
                continue
            # drop tokens welded to an interpolation on either side
            if k > 0 and parts[k - 1][0] and text and not text[0].isspace():
                words = words[1:]
            if k + 1 < len(parts) and parts[k + 1][0] and text and not text[-1].isspace():
                words = words[:-1]
            out.extend(words)
        return Val(out, True, None, mods)


def _union(a: Val, b: Val, truth: bool | None = None) -> Val:
    return Val(a.classes + b.classes, truth, None, a.modules + b.modules)


def evaluate(expr: str, bindings: dict[str, object] | None = None,
             modules: set[str] | None = None, base: int = 0) -> Val:
    """Every class an expression may produce, given what is known."""
    try:
        return _Eval(tokenize(expr, base), bindings or {}, modules or set()).expr()
    except (IndexError, RecursionError):
        return Val()


# ------------------------------------------------------------ per element


def _slot_of(attr: Attr, source: str) -> ClassSlot | None:
    """The span of an attribute that may be rewritten, if any."""
    if attr.kind == "str":
        if "{{" in attr.value or "{" in attr.value and source in ("svelte", "astro"):
            return None
        return ClassSlot(attr.start, attr.end, attr.value)
    if attr.kind != "expr":
        return None
    toks = tokenize(attr.value, attr.start)
    body = [t for t in toks if t.kind != "end"]
    if len(body) == 1 and body[0].kind == "str":
        t = body[0]
        return ClassSlot(t.start, t.end, t.text)
    if len(body) == 1 and body[0].kind == "tpl" and len(body[0].parts) == 1:
        t = body[0]
        return ClassSlot(t.start, t.end, t.parts[0][1])
    # cn("static …", …): the first argument always renders
    if (len(body) >= 4 and body[0].kind == "ident" and body[0].text in _CLASS_FNS
            and body[1].text == "(" and body[2].kind == "str"
            and body[3].kind == "op" and body[3].text in (",", ")")):
        t = body[2]
        return ClassSlot(t.start, t.end, t.text)
    return None


def collect(el: Element, lang: str, bindings: dict[str, object] | None = None,
            modules: set[str] | None = None) -> tuple[list[str], ClassSlot | None, bool, list[str]]:
    """``(classes, rewritable slot, dynamic, css-module refs)`` for one element."""
    classes: list[str] = []
    module_refs: list[str] = []
    slot: ClassSlot | None = None
    dynamic = False
    for name, attr in el.attrs.items():
        if name in CLASS_ATTRS:
            if attr.kind == "str" and name not in (":class", "v-bind:class"):
                classes.extend(attr.value.split())
            else:
                v = evaluate(attr.value, bindings, modules, attr.start)
                classes.extend(v.classes)
                module_refs.extend(f"{imp}.{key}" for imp, key in v.modules)
            if name in ("class", "className") and slot is None:
                slot = _slot_of(attr, lang)
                if slot is None and attr.kind == "expr":
                    dynamic = True
            elif name in (":class", "v-bind:class", "class:list"):
                dynamic = True
        elif name.startswith("class:") and name != "class:list":
            classes.append(name[6:])               # svelte directive
    return _dedupe(classes), slot, dynamic and slot is None, module_refs


def has_expression(el: Element) -> bool:
    return any(n in CLASS_ATTRS and a.kind == "expr" for n, a in el.attrs.items())


def element_classes(el: Element, lang: str, bindings: dict[str, object] | None = None,
                    modules: set[str] | None = None) -> None:
    """Fill ``classes``, ``slot``, ``dynamic_class`` and ``module_classes``."""
    el.classes, el.slot, el.dynamic_class, el.module_classes = collect(el, lang, bindings, modules)


def _dedupe(items: list[str]) -> list[str]:
    seen: set[str] = set()
    out = []
    for c in items:
        if c and c not in seen and not c.startswith(("${", "{")):
            seen.add(c)
            out.append(c)
    return out
