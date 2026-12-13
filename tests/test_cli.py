"""The command line, end to end."""

from __future__ import annotations

from aislopfixer.cli import main
from conftest import CASES


def test_score_prints_the_number(capsys):
    assert main(["score", str(CASES / "slop_saas")]) == 0
    out = capsys.readouterr().out
    assert "template score" in out and "/100" in out


def test_score_in_turkish(capsys):
    assert main(["--lang", "tr", "score", str(CASES / "clean_studio")]) == 0
    assert "şablon skoru" in capsys.readouterr().out
    main(["--lang", "en", "score", str(CASES / "clean_studio")])


def test_missing_directory(tmp_path, capsys):
    assert main(["score", str(tmp_path / "nope")]) == 2


def _copy(tmp_path, name="slop_saas"):
    import shutil
    dest = tmp_path / name
    shutil.copytree(CASES / name, dest)
    return dest


def test_fix_previews_without_writing(tmp_path, capsys):
    root = _copy(tmp_path)
    before = (root / "index.html").read_bytes()
    assert main(["fix", str(root)]) == 0
    out = capsys.readouterr().out
    assert "template score" in out and "→" in out and "verified" in out
    assert (root / "index.html").read_bytes() == before
    assert not (root / "design-system.css").exists()


def test_fix_apply_needs_a_yes_off_a_terminal(tmp_path, monkeypatch, capsys):
    import io
    root = _copy(tmp_path)
    monkeypatch.setattr("sys.stdin", io.StringIO(""))
    assert main(["fix", str(root), "--apply"]) == 1
    assert not (root / "design-system.css").exists()


def test_fix_apply_and_undo(tmp_path, capsys):
    root = _copy(tmp_path)
    before = (root / "index.html").read_bytes()
    assert main(["fix", str(root), "--apply", "--yes"]) == 0
    assert (root / "index.html").read_bytes() != before
    assert (root / "design-system.css").exists()
    assert main(["undo", str(root)]) == 0
    assert (root / "index.html").read_bytes() == before
    assert not (root / "design-system.css").exists()


def test_fix_diff_to_file(tmp_path, capsys):
    root = _copy(tmp_path)
    out = tmp_path / "plan.diff"
    assert main(["fix", str(root), "--diff", str(out), "--axis", "color"]) == 0
    patch = out.read_text(encoding="utf-8")
    html = patch.split("diff --git a/index.html")[1]
    assert "bg-paper" in html and "text-display" not in html


def test_versions_agree():
    """The three version strings and both README lines move together."""
    import json
    import pathlib
    import re
    import tomllib

    import aislopfixer

    root = pathlib.Path(__file__).resolve().parent.parent
    v = aislopfixer.__version__
    assert json.loads((root / "package.json").read_text("utf-8"))["version"] == v
    assert tomllib.loads((root / "pyproject.toml").read_text("utf-8"))["project"]["version"] == v
    assert re.search(rf"Current version: {re.escape(v)}\b", (root / "README.md").read_text("utf-8"))
    assert re.search(rf"Güncel sürüm: {re.escape(v)}\b", (root / "README.tr.md").read_text("utf-8"))
