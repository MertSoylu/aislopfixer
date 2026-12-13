"""Every output format: JSON, markdown, badge, brief, and the Action's report step."""

from __future__ import annotations

import json

import pytest

from aislopfixer import action
from aislopfixer.cli import main
from aislopfixer.engine.score import scan
from aislopfixer.i18n import set_lang
from aislopfixer.output.badge import svg
from aislopfixer.output.brief import render as brief
from aislopfixer.output.data import report_data
from aislopfixer.output.markdown import MARKER, render
from aislopfixer.system.derive import derive
from conftest import case


@pytest.fixture(autouse=True)
def english():
    set_lang("en")
    yield
    set_lang("en")


def test_json_is_complete(capsys):
    assert main(["score", case("slop_saas"), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["schema"] == 1 and data["grade"] == "template"
    assert data["template_score"] > 70
    assert set(data["axes"]) >= {"type", "color", "space", "layout"}
    f = data["findings"][0]
    assert f["title"] and f["fix"] and f["evidence"][0]["line"] > 0


def test_json_of_an_empty_folder(tmp_path, capsys):
    assert main(["score", str(tmp_path), "--json"]) == 0
    data = json.loads(capsys.readouterr().out)
    assert data["measured"] is False and data["template_score"] == 0


def test_markdown_with_a_delta():
    r, _ = scan(case("slop_saas"))
    head = report_data(r)
    base = dict(head, template_score=head["template_score"] - 10)
    md = render(head, base=base, marker=True)
    assert md.startswith(MARKER)
    assert "▲ +10.0 vs base" in md
    assert "| Typography |" in md


def test_badge_colours_by_grade():
    r, _ = scan(case("slop_saas"))
    s = svg(r)
    assert s.startswith("<svg") and "#e05d44" in s and "template" in s
    r, _ = scan(case("clean_studio"))
    assert "#3fb950" in svg(r)


def test_brief_lists_the_system_and_the_work():
    r, p = scan(case("slop_vue"))
    text = brief(r, derive(p.root, r))
    assert "## What `aislopfixer fix` does by itself" in text
    assert "--color-accent:" in text
    assert "`src/" in text


def test_brief_in_turkish(capsys):
    assert main(["--lang", "tr", "brief", case("slop_react"), "--no-system"]) == 0
    out = capsys.readouterr().out
    assert "Tasarım brifi" in out and "--color-accent" not in out


def test_badge_command_writes_svg(tmp_path, capsys):
    out = tmp_path / "b.svg"
    assert main(["badge", case("slop_saas"), "-o", str(out)]) == 0
    assert out.read_text(encoding="utf-8").startswith("<svg")


# ------------------------------------------------------------------ action


def _scores(tmp_path, name="slop_saas"):
    r, _ = scan(case(name))
    head = tmp_path / "head.json"
    head.write_text(json.dumps(report_data(r)), encoding="utf-8")
    return head


def test_action_writes_summary_and_outputs(tmp_path, monkeypatch, capsys):
    head = _scores(tmp_path)
    summary, outputs = tmp_path / "summary.md", tmp_path / "out.txt"
    monkeypatch.setenv("GITHUB_STEP_SUMMARY", str(summary))
    monkeypatch.setenv("GITHUB_OUTPUT", str(outputs))
    monkeypatch.delenv("GITHUB_EVENT_PATH", raising=False)
    assert action.main(["--head", str(head), "--base", str(tmp_path / "missing.json")]) == 0
    assert "template score" in summary.read_text(encoding="utf-8")
    assert "grade=template" in outputs.read_text(encoding="utf-8")
    assert "skipped" in capsys.readouterr().out


def test_action_updates_its_own_comment(tmp_path, monkeypatch):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7}}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    calls = []

    def fake(method, url, token, body=None):
        calls.append((method, url))
        if method == "GET":
            return [{"id": 1, "body": "unrelated"}, {"id": 2, "body": MARKER + "\nold"}]
        return {}

    monkeypatch.setattr(action, "_request", fake)
    assert action.comment(MARKER + "\nnew", "tok") == "updated"
    assert calls[-1] == ("PATCH", "https://api.github.com/repos/o/r/issues/comments/2")


def test_action_creates_a_comment_once(tmp_path, monkeypatch):
    event = tmp_path / "event.json"
    event.write_text(json.dumps({"pull_request": {"number": 7}}), encoding="utf-8")
    monkeypatch.setenv("GITHUB_EVENT_PATH", str(event))
    monkeypatch.setenv("GITHUB_REPOSITORY", "o/r")
    calls = []
    monkeypatch.setattr(action, "_request", lambda m, u, t, b=None: calls.append(m) or [])
    assert action.comment("x", "tok") == "created"
    assert calls == ["GET", "POST"]
