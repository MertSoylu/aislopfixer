"""Project loading and the rendered tree."""

from __future__ import annotations

from aislopfixer.engine.project import load
from aislopfixer.engine.render import render_pages
from aislopfixer.engine.sections import canonical_run, page_bands


def tags(page):
    return [n.tag for n in page.walk()]


def test_component_expansion_with_loop_through_props(make_project):
    root = make_project({"app/page.tsx": """
        const ITEMS = [{t: 1}, {t: 2}, {t: 3}];
        function Card({ t }) { return <div className="p-6 rounded-lg"><h3>{t}</h3></div>; }
        function Grid({ items }) { return <div className="grid grid-cols-3">{items.map(i => <Card {...i} />)}</div>; }
        export default function Page() { return <main><section><Grid items={ITEMS} /></section></main>; }
    """})
    pages = render_pages(load(root))
    assert len(pages) == 1
    assert tags(pages[0]).count("h3") == 3


def test_props_collapse_class_branches(make_project):
    root = make_project({"app/page.jsx": """
        function Band({ tone, children }) {
          return <section className={`py-20 ${tone === "muted" ? "bg-gray-50" : "bg-white"}`}>{children}</section>;
        }
        export default function Page() { return <main><Band tone="muted"><p>a</p></Band><Band><p>b</p></Band></main>; }
    """})
    page = render_pages(load(root))[0]
    bands = [n for n in page.walk() if n.tag == "section"]
    assert bands[0].classes == ["py-20", "bg-gray-50"]
    assert bands[1].classes == ["py-20", "bg-white"]


def test_app_router_layout_chain(make_project):
    root = make_project({
        "app/layout.tsx": "export default function RootLayout({ children }) { return <body><nav>n</nav>{children}<footer>f</footer></body>; }",
        "app/page.tsx": "export default function Page() { return <section><h1>Hi</h1><a>go</a></section>; }",
    })
    pages = render_pages(load(root))
    assert [p.path for p in pages] == ["app/page.tsx"]
    assert [b.role for b in page_bands(pages[0])] == ["nav", "hero", "footer"]


def test_vue_sfc_slot_and_imports(make_project):
    root = make_project({
        "src/App.vue": """<template><main><Section><h1>Hello</h1><a href="#">x</a></Section></main></template>
            <script setup>import Section from './Section.vue'</script>""",
        "src/Section.vue": '<template><section class="py-20"><div class="max-w-7xl"><slot /></div></section></template>',
    })
    pages = render_pages(load(root))
    assert [p.path for p in pages] == ["src/App.vue"]
    assert tags(pages[0]) == ["main", "section", "div", "h1", "a"]


def test_styled_components_render_their_host_tag(make_project):
    root = make_project({"src/App.jsx": """
        import styled from 'styled-components'
        const Section = styled.section`padding: 80px 0; background: #ffffff;`
        export default function App() { return <main><Section><h1>x</h1></Section></main>; }
    """})
    page = render_pages(load(root))[0]
    section = next(n for n in page.walk() if n.tag == "section")
    assert ("padding-y", "20") in {(d.prop, d.value) for d in section.decls}


def test_external_stylesheet_reaches_elements(make_project):
    root = make_project({
        "index.html": '<link rel="stylesheet" href="site.css"><section class="band"><h2>x</h2></section>',
        "site.css": ".band { padding: 4rem 0 } section h2 { font-size: 2.75rem }",
    })
    project = load(root)
    doc = project.doc("index.html")
    section = next(e for e in doc.elements if e.tag == "section")
    h2 = next(e for e in doc.elements if e.tag == "h2")
    assert ("padding-y", "16") in {(d.prop, d.value) for d in section.decls}
    assert any(d.prop == "font-size" and d.value == "2.75rem" for d in h2.decls)


def test_css_modules(make_project):
    root = make_project({
        "app/page.jsx": "import styles from './page.module.css'\nexport default function P() { return <section className={styles.hero}>x</section>; }",
        "app/page.module.css": ".hero { padding: 7.5rem 0; color: var(--ink); }",
    })
    project = load(root)
    el = project.doc("app/page.jsx").elements[0]
    assert el.module_classes == ["styles.hero"]
    assert {d.prop for d in el.decls} >= {"padding-y", "color"}


def test_canonical_run_ignores_shape_roles():
    assert canonical_run(["nav", "hero", "gallery", "features", "content", "pricing", "footer"]) == \
        ["nav", "hero", "features", "pricing", "footer"]


def test_skipped_files_are_counted(make_project):
    root = make_project({"a.erb": "<p>x</p>", "b.md": "# x", "c.min.js": "x", "index.html": "<p>x</p>",
                         "node_modules/x/index.html": "<p>x</p>"})
    project = load(root)
    assert project.skipped == {"template:.erb": 1, "prose:.md": 1, "minified": 1}
    assert [d.path for d in project.docs] == ["index.html"]


def test_div_bands_beside_a_tagged_band(make_project):
    """A hero in <header> and every other band in a <div> is still five bands."""
    body = "".join(f'<div class="py-16"><h2>Band {i}</h2><p>Some words about band {i}.</p><a>More</a></div>'
                   for i in range(4))
    root = make_project({"index.html": f'<div><header class="py-24"><h1>Hi</h1><a>Go</a></header>{body}</div>'})
    page = render_pages(load(root))[0]
    assert len(page_bands(page)) == 5


def test_a_router_names_the_pages(make_project):
    root = make_project({
        "app/page.tsx": "export default function P() { return <main><section><h1>Hi</h1></section></main>; }",
        "app/opengraph-image.tsx": "export default function I() { return <div>og</div>; }",
        "components/icons/arrow.tsx": "export default function Arrow() { return <svg><path/></svg>; }",
    })
    assert [p.path for p in render_pages(load(root))] == ["app/page.tsx"]
