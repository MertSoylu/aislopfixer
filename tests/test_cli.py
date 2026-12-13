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
