"""The interface, driven by Textual's pilot."""

from __future__ import annotations

import shutil

from textual.css.query import NoMatches
from textual.widgets import Digits, OptionList, Static

from aislopfixer.i18n import set_lang
from aislopfixer.tui.app import SlopApp
from aislopfixer.tui.screens import FixScreen, ReportScreen, ScanScreen
from conftest import CASES, case

SIZE = (150, 46)


async def _until(pilot, predicate, tries: int = 200):
    """Wait for `predicate`. A screen can be current before its children are
    mounted, so a query that finds nothing yet is "not yet", not a failure."""
    for _ in range(tries):
        await pilot.pause(0.02)
        try:
            if predicate():
                return True
        except NoMatches:
            pass
    return False


def _on(app, screen_type, widget: str = "#score") -> bool:
    """`app` shows `screen_type` and the screen's widgets are in the DOM."""
    screen = app.screen
    return isinstance(screen, screen_type) and bool(screen.query(widget))


async def test_report_shows_the_score():
    set_lang("en")
    app = SlopApp(case("slop_saas"))
    async with app.run_test(size=SIZE) as pilot:
        assert await _until(pilot, lambda: _on(app, ReportScreen))
        screen = app.screen
        assert screen.query_one("#score", Digits).value == "88"
        options = screen.query_one("#findings", OptionList)
        assert options.option_count == len(app.report.findings) > 5
        await pilot.pause()
        detail = str(screen.query_one("#detail", Static).render())
        assert detail.strip()


async def test_empty_folder_is_not_clean(tmp_path):
    set_lang("en")
    app = SlopApp(str(tmp_path))
    async with app.run_test(size=SIZE) as pilot:
        assert await _until(pilot, lambda: _on(app, ReportScreen))
        assert app.screen.query_one("#score", Digits).value == "--"


async def test_language_toggle():
    set_lang("en")
    app = SlopApp(case("clean_studio"))
    async with app.run_test(size=SIZE) as pilot:
        assert await _until(pilot, lambda: _on(app, ReportScreen))
        await pilot.press("l")
        assert await _until(pilot, lambda: "Tasarlanmış" in str(app.screen.query_one("#verdict", Static).render()))
    set_lang("en")


async def test_rewrite_apply_and_undo(tmp_path):
    set_lang("en")
    root = tmp_path / "site"
    shutil.copytree(CASES / "slop_saas", root)
    original = (root / "index.html").read_bytes()
    app = SlopApp(str(root))
    async with app.run_test(size=SIZE) as pilot:
        assert await _until(pilot, lambda: _on(app, ReportScreen))
        await pilot.press("f")
        assert await _until(pilot, lambda: _on(app, FixScreen, "#score-after") and app.screen.pv is not None)
        fix = app.screen
        assert fix.query_one("#score-after", Digits).value == f"{fix.pv.after.template:.0f}"
        await pilot.press("a")                       # arms
        assert (root / "index.html").read_bytes() == original
        await pilot.press("a")                       # writes
        assert await _until(pilot, lambda: _on(app, ReportScreen)
                            and app.screen.previous is not None)
        assert (root / "index.html").read_bytes() != original
        assert app.report.template < 40
        await pilot.press("f")
        assert await _until(pilot, lambda: _on(app, FixScreen, "#score-after") and app.screen.pv is not None)
        await pilot.press("u")
        assert await _until(pilot, lambda: _on(app, ReportScreen)
                            and app.report.template > 80)
    assert (root / "index.html").read_bytes() == original


async def test_axis_toggle_limits_the_plan(tmp_path):
    set_lang("en")
    root = tmp_path / "site"
    shutil.copytree(CASES / "slop_saas", root)
    app = SlopApp(str(root))
    async with app.run_test(size=SIZE) as pilot:
        assert await _until(pilot, lambda: _on(app, ReportScreen))
        await pilot.press("f")
        assert await _until(pilot, lambda: _on(app, FixScreen, "#score-after") and app.screen.pv is not None)
        fix = app.screen
        full = len(fix.pv.plan.class_edits)
        for key in "134567":                      # leave only colour on
            await pilot.press(key)
        assert await _until(pilot, lambda: fix.pv is not None and fix.pv.plan.axes is not None
                            and len(fix.pv.plan.axes) == 1)
        assert len(fix.pv.plan.class_edits) <= full
        assert all(e.axes <= {fix.pv.plan.axes and next(iter(fix.pv.plan.axes))} for e in fix.pv.plan.class_edits)


async def test_failed_scan_stays_on_scan_screen(monkeypatch):
    set_lang("en")
    import aislopfixer.tui.screens as screens

    def boom(*a, **k):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr(screens, "scan", boom)
    app = SlopApp(case("slop_saas"))
    async with app.run_test(size=SIZE) as pilot:
        assert await _until(pilot, lambda: "disk on fire" in str(
            app.screen.query_one("#scan-status", Static).render()) if isinstance(app.screen, ScanScreen) else False)
        assert isinstance(app.screen, ScanScreen)
