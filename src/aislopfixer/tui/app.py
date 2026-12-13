"""The Textual application."""

from __future__ import annotations

from textual.app import App

from ..engine.model import Report
from ..engine.project import Project
from ..i18n import lang, set_lang
from .screens import ReportScreen, ScanScreen


class SlopApp(App):
    CSS_PATH = "app.tcss"
    TITLE = "aislopfixer"

    def __init__(self, path: str, pages: tuple[str, ...] = ()) -> None:
        super().__init__()
        self.path = path
        self.pages = pages
        self.report: Report | None = None
        self.project: Project | None = None

    def on_mount(self) -> None:
        self.push_screen(ScanScreen(self.path, self.pages))

    def show_report(self, report: Report, project: Project, previous: float | None = None) -> None:
        self.report, self.project = report, project
        while len(self.screen_stack) > 1:
            self.pop_screen()
        self.push_screen(ReportScreen(report, project, previous))

    def rescan(self, previous: float | None = None) -> None:
        from ..engine.score import scan

        def run() -> None:
            report, project = scan(self.path, self.pages)
            self.call_from_thread(self.show_report, report, project, previous)

        self.run_worker(run, thread=True, exclusive=True, group="scan")

    def toggle_lang(self) -> None:
        set_lang("tr" if lang() == "en" else "en")
        if self.report is not None and self.project is not None:
            self.show_report(self.report, self.project)


def run(path: str, pages: tuple[str, ...] = ()) -> int:
    SlopApp(path, pages).run()
    return 0
