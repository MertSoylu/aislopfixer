"""Measurement properties the score must keep, independent of the corpus bands."""

from __future__ import annotations

import time

import pytest

from aislopfixer.engine.model import Axis
from aislopfixer.engine.score import TELLS, formula, scan
from aislopfixer.i18n import FINDINGS, set_lang
from aislopfixer.output.explain import fix, title, verdict
from conftest import case


def test_empty_project_withholds_the_score(make_project):
    report, _ = scan(make_project({"README.txt": "nothing"}))
    assert not report.measured
    assert report.template == 0.0
    assert report.grade == "unmeasured"


def test_unused_axis_is_not_scored(make_project):
    root = make_project({"index.html": """
        <main><section class="py-24"><h1 class="text-[3rem] tracking-[-0.03em]">Hi</h1></section></main>"""})
    report, _ = scan(root)
    assert not report.axes[Axis.MOTION].measured
    assert not report.axes[Axis.MATERIAL].measured


def _landing(bands: int) -> str:
    band = """<section class="py-20"><div class="max-w-7xl mx-auto px-4 text-center">
      <h2 class="text-4xl font-bold text-gray-900 mb-4">Title {i}</h2>
      <div class="grid md:grid-cols-3 gap-8">
        <div class="rounded-2xl border p-6 shadow-sm"><h3 class="text-xl">A</h3><p class="text-gray-600">x y z</p></div>
        <div class="rounded-2xl border p-6 shadow-sm"><h3 class="text-xl">B</h3><p class="text-gray-600">x y z</p></div>
        <div class="rounded-2xl border p-6 shadow-sm"><h3 class="text-xl">C</h3><p class="text-gray-600">x y z</p></div>
      </div></div></section>"""
    return "<main>" + "".join(band.replace("{i}", str(i)) for i in range(bands)) + "</main>"


def test_decision_density_does_not_grow_with_size(make_project, tmp_path_factory):
    small, _ = scan(make_project({"index.html": _landing(4)}))
    big_root = tmp_path_factory.mktemp("big")
    for i in range(30):
        (big_root / f"p{i}.html").write_text(_landing(8), encoding="utf-8")
    big, _ = scan(str(big_root))
    assert big.decisions <= small.decisions + 1.0
    assert big.template >= 70


def test_twins_score_alike():
    a, _ = scan(case("slop_saas"))
    b, _ = scan(case("slop_react"))
    assert abs(a.template - b.template) <= 5


def test_formula_bounds_and_tells():
    assert formula(100, 100, []) == 0.0
    assert formula(0, 0, []) == 55.0
    assert formula(0, 100, []) == 100.0
    assert len(TELLS) == 10


def test_every_finding_fired_in_the_corpus_has_words():
    import os
    from conftest import CASES

    fired = set()
    for name in os.listdir(CASES):
        report, _ = scan(case(name))
        fired |= {f.id for f in report.findings}
        for f in report.findings:
            assert f.evidence or f.id.startswith("repeat."), f.id
    for lang in ("en", "tr"):
        set_lang(lang)
        for fid in fired:
            assert fid in FINDINGS, fid
    set_lang("en")


def test_finding_text_formats():
    report, _ = scan(case("slop_saas"))
    for f in report.findings:
        assert "{" not in title(f) and fix(f)
    assert "Template" in verdict(report)


def test_priorities_are_ordered_by_projected_drop():
    report, _ = scan(case("slop_saas"))
    drops = [f.drop for f in report.findings]
    assert drops == sorted(drops, reverse=True)
    assert any(f.fixable for f in report.findings)


def test_scope_measures_one_site(make_project):
    root = make_project({
        "app/(marketing)/page.tsx": "export default function P() { return <section className='py-20'><h1>x</h1></section>; }",
        "app/dashboard/page.tsx": "export default function D() { return <section className='p-4'><h2>y</h2></section>; }",
    })
    report, _ = scan(root, pages=("app/(marketing)",))
    assert list(report.roles) == ["app/(marketing)/page.tsx"]


def test_large_repository_is_fast(tmp_path):
    comp = """export function Card{i}({{ title }}) {{
      return <div className="rounded-xl border p-6 shadow-sm"><h3 className="text-lg font-semibold">{{title}}</h3>
      <p className="text-sm text-gray-600 mt-2">Body copy for card {i}.</p></div>; }}"""
    page = """import {{ Card{i} }} from '../../components/card{i}';
    export default function Page() {{ return <main>
      <section className="py-16"><div className="max-w-6xl mx-auto grid md:grid-cols-3 gap-6">
      <Card{i} title="a" /><Card{i} title="b" /><Card{i} title="c" /></div></section></main>; }}"""
    for i in range(500):
        (tmp_path / "components").mkdir(exist_ok=True)
        (tmp_path / "components" / f"card{i}.tsx").write_text(comp.format(i=i), encoding="utf-8")
        d = tmp_path / "app" / f"r{i}"
        d.mkdir(parents=True)
        (d / "page.tsx").write_text(page.format(i=i), encoding="utf-8")
    t0 = time.perf_counter()
    report, _ = scan(str(tmp_path))
    elapsed = time.perf_counter() - t0
    assert report.coverage.pages == 500
    assert elapsed < 20, elapsed
