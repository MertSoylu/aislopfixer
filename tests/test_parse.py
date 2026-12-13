"""Parsers: markup trees, class expressions, utility decoding, CSS, theme."""

from __future__ import annotations

import pytest

from aislopfixer.engine.model import Axis, Origin
from aislopfixer.engine.parse.classes import collect, evaluate
from aislopfixer.engine.parse.css import normalize, parse_css, rule_decls
from aislopfixer.engine.parse.markup import parse_markup
from aislopfixer.engine.parse.tailwind import decode
from aislopfixer.engine.parse.theme import Theme, read_config, read_theme_css


def tags(text: str, lang: str) -> list[str]:
    return [e.tag for e in parse_markup(text, lang).elements]


# ------------------------------------------------------------------ markup

def test_jsx_tree_and_generics_are_not_tags():
    src = """
    function f<T>(x: Array<string>): Map<string, T> { return x.length < 3 ? null : y; }
    export default function Page() {
      return (<main className="a"><h1>Hi</h1>{cond && <p>Don't stop</p>}</main>);
    }
    """
    els = parse_markup(src, "jsx").elements
    assert [e.tag for e in els] == ["main", "h1", "p"]
    assert els[1].parent == 0 and els[2].parent == 0
    assert els[2].text == "Don't stop"


def test_jsx_map_marks_loop_root():
    src = "const X = () => <ul>{items.map((i) => (<li key={i}>{i}</li>))}</ul>;"
    els = parse_markup(src, "jsx").elements
    assert els[1].tag == "li" and els[1].loop == "items"
    assert els[0].loop == ""


def test_jsx_fragment_is_transparent_and_children_hole():
    src = "const L = ({children}) => <><header/>{children}<footer/></>;"
    assert tags(src, "jsx") == ["header", "#children", "footer"]


def test_jsx_strings_and_regex_do_not_open_tags():
    src = 'const a = "<div>"; const r = /<p>/g; const C = () => <section/>;'
    assert tags(src, "jsx") == ["section"]


def test_html_is_forgiving():
    src = "<div><p>one<p>two</div><span>x</span><br><img src=a>"
    els = parse_markup(src, "html").elements
    assert [e.tag for e in els] == ["div", "p", "p", "span", "br", "img"]
    assert els[3].parent == -1


def test_vue_template_and_v_for():
    src = """<template><section><Card v-for="f in features" :key="f.id"/></section></template>
    <script setup>const features = [{id:1},{id:2},{id:3}]</script>"""
    els = parse_markup(src, "vue").elements
    assert [e.tag for e in els] == ["section", "Card", "script"]
    assert els[1].loop == "features"


def test_svelte_each_and_render_children():
    src = "<ul>{#each rows as r}<li>{r}</li>{/each}</ul><div>{@render children()}</div>"
    els = parse_markup(src, "svelte").elements
    assert [e.tag for e in els] == ["ul", "li", "div", "#children"]
    assert els[1].loop == "rows"


def test_astro_frontmatter_and_expressions():
    src = "---\nconst xs = [1,2]\n---\n<ul>{xs.map(x => <li>{x}</li>)}</ul>"
    m = parse_markup(src, "astro")
    assert [e.tag for e in m.elements] == ["ul", "li"]
    assert m.elements[1].loop == "xs"


def test_line_numbers():
    els = parse_markup("<div>\n\n<p>x</p></div>", "html").elements
    assert els[1].line == 3


# ------------------------------------------------------------------ classes

def test_class_expression_union_and_bindings():
    expr = '`py-20 ${tone === "muted" ? "bg-gray-50" : "bg-white"}`'
    assert evaluate(expr).classes == ["py-20", "bg-gray-50", "bg-white"]
    assert evaluate(expr, {"tone": "muted"}).classes == ["py-20", "bg-gray-50"]


def test_welded_interpolation_and_comparison_operands_are_not_classes():
    assert evaluate("`p-${n} m-4`").classes == ["m-4"]
    assert evaluate('size === "lg" && "text-lg"').classes == ["text-lg"]


def test_cn_objects_and_arrays():
    v = evaluate('cn("px-4", { "opacity-50": disabled, hidden: false }, ["a", c ? "b" : null])')
    assert v.classes == ["px-4", "opacity-50", "a", "b"]


def test_slot_only_for_text_that_always_renders():
    from aislopfixer.engine.model import Attr, Element

    def el(value, kind="expr"):
        return Element("div", 0, 0, 1, attrs={"className": Attr("className", value, kind, 10, 10 + len(value))})

    assert collect(el("a b", "str"), "jsx")[1].text == "a b"
    assert collect(el('"a b"'), "jsx")[1].text == "a b"
    assert collect(el('cn("a b", x && "c")'), "jsx")[1].text == "a b"
    classes, slot, dynamic, _ = collect(el('x ? "a" : "b"'), "jsx")
    assert slot is None and dynamic and classes == ["a", "b"]


# ------------------------------------------------------------------ tailwind

@pytest.mark.parametrize("cls,axis,prop,value,origin", [
    ("py-20", Axis.SPACE, "padding-y", "20", Origin.DEFAULT),
    ("text-4xl", Axis.TYPE, "font-size", "4xl", Origin.DEFAULT),
    ("text-gray-600", Axis.COLOR, "color", "gray-600", Origin.DEFAULT),
    ("text-center", Axis.LAYOUT, "text-align", "text-center", Origin.DEFAULT),
    ("text-ink", Axis.COLOR, "color", "ink", Origin.TOKEN),
    ("text-[2.75rem]", Axis.TYPE, "font-size", "[2.75rem]", Origin.ARBITRARY),
    ("py-[2.5rem]", Axis.SPACE, "padding-y", "10", Origin.DEFAULT),
    ("border-b", Axis.SHAPE, "border-b", "", Origin.DEFAULT),
    ("border-gray-200", Axis.COLOR, "border-color", "gray-200", Origin.DEFAULT),
    ("border-rule", Axis.COLOR, "border-color", "rule", Origin.TOKEN),
    ("rounded-t-lg", Axis.SHAPE, "radius-t", "lg", Origin.DEFAULT),
    ("rounded-panel", Axis.SHAPE, "radius", "panel", Origin.TOKEN),
    ("shadow-raised", Axis.MATERIAL, "shadow", "raised", Origin.TOKEN),
    ("md:grid-cols-3", Axis.LAYOUT, "grid-cols", "3", Origin.DEFAULT),
    ("bg-(--brand)", Axis.COLOR, "background", "(--brand)", Origin.TOKEN),
    ("duration-300", Axis.MOTION, "duration", "300", Origin.DEFAULT),
])
def test_decode(cls, axis, prop, value, origin):
    d = decode(cls)
    assert d is not None
    assert (d.axis, d.prop, d.value, d.origin) == (axis, prop, value, origin)


def test_variants_and_unknowns():
    d = decode("md:hover:bg-blue-600")
    assert d.variant == "md:hover" and d.value == "blue-600"
    assert decode("my-custom-thing") is None
    assert decode("group") is None


def test_theme_redefined_key_is_a_token():
    theme = Theme()
    read_config("module.exports = { theme: { extend: { fontSize: { lg: ['1.2rem', 1.4], display: '4rem' } } } }",
                theme, "tailwind.config.js")
    assert decode("text-lg", theme).origin is Origin.TOKEN
    assert decode("text-4xl", theme).origin is Origin.DEFAULT
    d = decode("text-display", theme)
    assert d.axis is Axis.TYPE and d.origin is Origin.TOKEN


def test_v4_theme_block():
    theme = Theme()
    read_theme_css("@theme { --color-brand-500: #f60; --text-title: 2rem; --text-lg--line-height: 1.4; }",
                   theme, "app.css")
    assert theme.defines("background", "brand-500")
    assert theme.defines("font-size", "title")
    assert not theme.defines("font-size", "lg")


# ------------------------------------------------------------------ css

def test_css_shorthand_and_stock_values():
    decls = {(d.prop, d.value, d.origin) for d in normalize("padding", "5rem 0")}
    assert decls == {("padding-y", "20", Origin.DEFAULT), ("padding-x", "0", Origin.DEFAULT)}
    d = normalize("color", "#4f46e5")[0]
    assert (d.value, d.origin) == ("indigo-600", Origin.DEFAULT)
    assert normalize("max-width", "1200px")[0].origin is Origin.LITERAL
    assert normalize("color", "var(--ink)")[0].origin is Origin.TOKEN


def test_equal_side_pairs_fold_into_one_decision():
    decls = rule_decls([("padding-top", "2.5rem"), ("padding-bottom", "2.5rem")])
    assert [(d.prop, d.value) for d in decls] == [("padding-y", "10")]


def test_css_rules_media_and_custom_props():
    rules, props = parse_css(":root{--ink:#111} @media (min-width:768px){.a{gap:2rem}} .b:hover{color:red}")
    assert props == {"--ink": "#111"}
    assert any(r.selector == ".a" and r.media for r in rules)
    assert any(r.selector == ".b:hover" for r in rules)


def test_restating_the_framework_is_not_a_decision():
    from aislopfixer.engine.parse.theme import read_config
    theme = Theme()
    read_config("""module.exports = { theme: {
        fontSize: { xl: '1.25rem', '6xl': '4rem' },
        extend: { colors: { primary: { 500: '#4f46e5' }, gray: { 100: '#f7fafc' }, brand: '#c2410c' } } } }""",
        theme, "tailwind.config.js")
    assert decode("text-xl", theme).origin is Origin.DEFAULT        # the stock 1.25rem, restated
    assert decode("text-6xl", theme).origin is Origin.TOKEN         # 4rem is the project's own
    assert decode("bg-primary-500", theme).origin is Origin.DEFAULT  # indigo-600 under a new name
    assert decode("bg-gray-100", theme).origin is Origin.DEFAULT     # Tailwind 1's gray
    assert decode("bg-brand", theme).origin is Origin.TOKEN


def test_border_collapse_is_not_a_colour():
    assert decode("border-collapse").axis is Axis.LAYOUT
