from __future__ import annotations

import os
import textwrap
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
CASES = ROOT / "bench" / "cases"


@pytest.fixture
def make_project(tmp_path):
    """Write a dict of ``path → text`` into a fresh directory and return it."""

    def make(files: dict[str, str]) -> str:
        for rel, text in files.items():
            p = tmp_path / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(textwrap.dedent(text), encoding="utf-8")
        return str(tmp_path)

    return make


def case(name: str) -> str:
    return os.fspath(CASES / name)
