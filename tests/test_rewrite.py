"""The derived system and the class-only rewrite."""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from aislopfixer.engine.model import Axis
from aislopfixer.engine.score import scan
from aislopfixer.rewrite import apply as A
from aislopfixer.rewrite import diff as D
from aislopfixer.rewrite.preview import prepare, preview
from aislopfixer.rewrite.verify import check, nonsense_of
from aislopfixer.system.derive import derive
from aislopfixer.system.emit import token_css
from conftest import CASES

REWRITTEN = ["slop_saas", "slop_react", "slop_vue", "slop_kit", "mid_human_tailwind", "clean_config"]


def copy(name: str, tmp_path) -> str:
    dest = tmp_path / name
    shutil.copytree(CASES / name, dest)
    return str(dest)


def run(path: str, **kw):
    report, project = scan(path)
    system, plan = prepare(report, project, **kw)
    return report, project, system, plan


# ------------------------------------------------------------------ system


def test_same_project_same_system(tmp_path):
    a = copy("slop_saas", tmp_path)
    r, p = scan(a)
    assert derive(a, r).as_dict() == derive(a, r).as_dict()


def test_different_projects_get_different_systems(tmp_path):
    keys = set()
    for name in ("alpha", "bravo", "charlie", "delta", "echo", "foxtrot", "golf", "hotel"):
        dest = tmp_path / name
        shutil.copytree(CASES / "slop_saas", dest)
        r, _ = scan(str(dest))
        keys.add((derive(str(dest), r).key, round(derive(str(dest), r).accent_hue)))
    assert len(keys) >= 4


def test_an_authored_hue_is_kept(make_project):
    root = make_project({"index.html": """
        <main><section class="py-20"><h1 class="text-[#c2410c] text-5xl">Hi</h1>
        <a class="bg-[#c2410c] text-white px-4">Go</a></section></main>"""})
    r, _ = scan(root)
    system = derive(root, r)
    assert system.inherited_hue
    assert 15 <= system.accent_hue <= 30


def test_token_file_has_both_dialects(tmp_path):
    r, _ = scan(copy("slop_saas", tmp_path))
    css = token_css(derive(str(tmp_path / "slop_saas"), r))
    assert "@theme {" in css and ":root {" in css
    assert "--color-accent:" in css and "--spacing-band-open:" in css


def test_the_token_file_is_not_credited_by_itself(tmp_path):
    root = copy("slop_styled", tmp_path)
    report, project, system, plan = run(root)
    assert not plan.class_edits           # nothing it can rewrite …
    assert preview(report, project, plan).after.template == report.template   # … so nothing moves


# ---------------------------------------------------------------- rewrite


@pytest.mark.parametrize("name", REWRITTEN)
def test_only_class_lists_change(name, tmp_path):
    report, project, system, plan = run(copy(name, tmp_path))
    result = A.render(project.root, plan)
    verdict = check(plan, result)
    assert plan.class_edits
    assert verdict.structural == [] and verdict.unsafe == [] and verdict.nonsense == []


@pytest.mark.parametrize("name", REWRITTEN)
def test_preview_is_what_the_next_scan_reports(name, tmp_path):
    root = copy(name, tmp_path)
    report, project, system, plan = run(root)
    forecast = preview(report, project, plan).after.template
    A.write(root, plan)
    assert scan(root)[0].template == forecast


@pytest.mark.parametrize("name", REWRITTEN)
def test_second_pass_is_empty(name, tmp_path):
    root = copy(name, tmp_path)
    *_, plan = run(root)
    A.write(root, plan)
    *_, again = run(root)
    assert again.edits == [] and again.created == {}


@pytest.mark.parametrize("name", ["slop_saas", "slop_react", "slop_vue"])
def test_the_template_score_falls(name, tmp_path):
    report, project, system, plan = run(copy(name, tmp_path))
    assert preview(report, project, plan).after.template < report.template - 30


def test_axis_filter(tmp_path):
    root = copy("slop_saas", tmp_path)
    *_, plan = run(root, axes=frozenset({Axis.COLOR}))
    assert plan.class_edits
    assert all(e.axes == {Axis.COLOR} for e in plan.class_edits)
    A.write(root, plan)
    *_, again = run(root, axes=frozenset({Axis.COLOR}))
    assert again.class_edits == []


def test_undo_restores_bytes(tmp_path):
    root = copy("slop_saas", tmp_path)
    before = {f: open(os.path.join(root, f), "rb").read() for f in os.listdir(root)
              if os.path.isfile(os.path.join(root, f))}
    *_, plan = run(root)
    A.write(root, plan)
    assert os.path.exists(os.path.join(root, plan.target.css_path))
    assert A.can_undo(root)
    A.undo(root)
    after = {f: open(os.path.join(root, f), "rb").read() for f in os.listdir(root)
             if os.path.isfile(os.path.join(root, f))}
    assert after == before
    assert not A.can_undo(root)


def test_line_endings_and_bom_survive(tmp_path):
    src = (CASES / "slop_saas" / "index.html").read_text(encoding="utf-8")
    root = tmp_path / "crlf"
    root.mkdir()
    (root / "index.html").write_bytes(b"\xef\xbb\xbf" + src.replace("\n", "\r\n").encode("utf-8"))
    *_, plan = run(str(root))
    A.write(str(root), plan)
    data = (root / "index.html").read_bytes()
    assert data.startswith(b"\xef\xbb\xbf")
    body = data[3:].decode("utf-8")
    assert body.count("\r\n") == body.count("\n")
    assert "bg-paper" in body


def test_a_stale_plan_refuses_to_write(tmp_path):
    root = copy("slop_saas", tmp_path)
    *_, plan = run(root)
    path = os.path.join(root, "index.html")
    text = open(path, encoding="utf-8").read()
    open(path, "w", encoding="utf-8").write(text.replace("py-20", "py-24", 1))
    with pytest.raises(A.StaleEdit):
        A.write(root, plan)


@pytest.mark.skipif(shutil.which("git") is None, reason="git not installed")
@pytest.mark.parametrize("name", ["slop_saas", "slop_vue", "clean_config"])
def test_the_diff_is_git_apply_clean(name, tmp_path):
    root = copy(name, tmp_path)
    report, project, system, plan = run(root)
    patch = D.unified(A.render(root, plan))
    assert patch.startswith("diff --git")
    p = tmp_path / "plan.diff"
    p.write_bytes(patch.encode("utf-8"))
    done = subprocess.run(["git", "apply", "--check", str(p)], cwd=root, capture_output=True, text=True)
    assert done.returncode == 0, done.stderr


def test_a_shared_component_is_not_bled(make_project):
    root = make_project({"app/page.jsx": """
        function Band({ children }) {
          return <section className="py-20"><div className="max-w-7xl mx-auto px-4">{children}</div></section>;
        }
        export default function Page() {
          return <main>
            <Band><h1 className="text-5xl">Ship</h1><a className="bg-blue-600">Go</a></Band>
            <Band><h2 className="text-3xl">Gallery</h2><img src="a.png"/><img src="b.png"/><img src="c.png"/></Band>
            <Band><h2 className="text-3xl">Stats</h2><p>1</p></Band>
          </main>;
        }"""})
    *_, plan = run(root)
    assert not any("max-w-none" in e.new for e in plan.edits)


def test_nonsense_detector():
    assert nonsense_of(["p-4", "p-4"]) == ["duplicate p-4"]
    assert any("vs" in x for x in nonsense_of(["text-left", "text-right"]))
    assert any("repeats" in x for x in nonsense_of(["py-8", "md:py-8"]))
    assert nonsense_of(["text-ink", "hover:text-accent", "md:py-band-open", "py-band-dense"]) == []


def test_accent_strong_is_darker_than_the_accent_on_every_hue():
    """A light hue steps the accent down to clear contrast; the hover state
    must still move, or `hover:bg-accent-strong` is a no-op."""
    from aislopfixer.system import color as C
    from aislopfixer.system.archetypes import ARCHETYPES
    from aislopfixer.system.derive import _darker

    for arch in ARCHETYPES:
        for hue in range(0, 360, 15):
            ramp = C.ramp(hue, arch.accent_chroma)
            paper = C.neutral_ramp(arch.neutral_hue, arch.neutral_tint)[50]
            accent = C.readable_on(paper, [ramp[600], ramp[700], ramp[800]], 4.5)
            strong = _darker(ramp, accent)
            assert strong != accent, (arch.key, hue)
            assert C.contrast_ratio(paper, strong) > C.contrast_ratio(paper, accent), (arch.key, hue)
