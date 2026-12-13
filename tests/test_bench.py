"""The labelled corpus: every case in its band, twins together, families apart."""

from __future__ import annotations

import pytest

from bench.cases import CASES, TWIN_MARGIN
from bench.run import MIN_MARGIN, evaluate, margin, twin_gaps

OUTCOMES = {c.name: evaluate(c) for c in CASES}


@pytest.mark.parametrize("name", [c.name for c in CASES])
def test_case_in_band(name):
    o = OUTCOMES[name]
    assert o.in_band, (o.template, o.decisions, o.case.template, o.case.decisions)
    assert not o.missing, o.missing
    assert not o.spurious, o.spurious


def test_twins():
    for a, b, gap in twin_gaps(list(OUTCOMES.values())):
        assert gap <= TWIN_MARGIN, (a, b, gap)


def test_separation_margin():
    m, lo, hi = margin(list(OUTCOMES.values()))
    assert m >= MIN_MARGIN, (lo, hi)


def test_mid_human_tailwind_stays_in_the_middle():
    o = OUTCOMES["mid_human_tailwind"]
    assert 18 <= o.template <= 50
