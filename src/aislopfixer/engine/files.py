"""Find the files a scan reads, and say why the others were left out.

The walk is sorted and the reads keep that order even though they run on a
thread pool: a scan whose output depends on disk timing cannot be diffed
between runs.
"""

from __future__ import annotations

import fnmatch
import os
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

MARKUP_EXT = {".html": "html", ".htm": "html", ".jsx": "jsx", ".tsx": "jsx", ".js": "jsx",
              ".mjs": "jsx", ".vue": "vue", ".svelte": "svelte", ".astro": "astro", ".mdx": "mdx"}
STYLE_EXT = {".css", ".scss", ".pcss", ".postcss", ".less"}
CODE_EXT = {".ts", ".mts", ".cts"}
CONFIG_NAMES = ("tailwind.config.js", "tailwind.config.ts", "tailwind.config.mjs",
                "tailwind.config.cjs")
TEMPLATE_EXT = (".erb", ".njk", ".liquid", ".hbs", ".handlebars", ".ejs", ".pug", ".twig",
                ".blade.php", ".jinja", ".j2", ".jinja2", ".haml", ".slim", ".razor", ".cshtml")
PROSE_EXT = (".md", ".markdown")

IGNORE_DIRS = frozenset({
    "node_modules", "bower_components", "dist", "build", "out", "coverage", "vendor",
    "__pycache__", "venv", "target", "tmp", "temp", "storybook-static", "_site",
    "public/build", "test-results", "playwright-report",
})
# Dot directories that hold source, not caches. `.vitepress/theme` is a whole
# site's design; skipping every dot directory read such a site as four files.
SOURCE_DOT_DIRS = frozenset({".vitepress", ".storybook", ".vuepress"})
NESTED_IGNORE = frozenset({"cache", "dist", ".temp", ".cache"})
TEST_MARKERS = (".test.", ".spec.", ".stories.", ".story.", ".cy.", ".e2e.")
MAX_BYTES = 1_500_000


@dataclass
class SourceFile:
    path: str          # relative, forward slashes
    abs: str
    kind: str          # markup | style | code | config
    lang: str
    text: str = ""


@dataclass
class Discovery:
    files: list[SourceFile] = field(default_factory=list)
    skipped: dict[str, int] = field(default_factory=dict)

    def skip(self, reason: str) -> None:
        self.skipped[reason] = self.skipped.get(reason, 0) + 1


# The header of the token file the rewrite emits. That file *names* the system;
# it is read for its theme keys, never as a document, so a project is credited
# for the tokens it uses and not for the stylesheet that defines them.
SYSTEM_MARKER = "aislopfixer: derived design system"


def is_system_file(text: str) -> bool:
    return SYSTEM_MARKER in text[:300]


def classify(name: str) -> tuple[str, str] | str:
    low = name.lower()
    if low in CONFIG_NAMES:
        return "config", "js"
    for ext in TEMPLATE_EXT:
        if low.endswith(ext):
            return f"template:{ext}"
    for ext in PROSE_EXT:
        if low.endswith(ext):
            return f"prose:{ext}"
    if any(m in low for m in TEST_MARKERS) or low.endswith(".d.ts"):
        return "test"
    if ".min." in low:
        return "minified"
    ext = os.path.splitext(low)[1]
    if ext in MARKUP_EXT:
        return "markup", MARKUP_EXT[ext]
    if ext in STYLE_EXT:
        return "style", "css"
    if ext in CODE_EXT:
        return "code", "js"
    return ""


def _minified(text: str) -> bool:
    if len(text) < 4000:
        return False
    lines = text.count("\n") + 1
    return len(text) / lines > 400


def _generated_css(text: str) -> bool:
    head = text[:6000]
    return "--tw-" in head and ("*, ::before, ::after" in head or "tailwindcss v" in head) \
        or head.lstrip().startswith("/*! tailwindcss")


def discover(root: str, ignore: tuple[str, ...] = ()) -> Discovery:
    root = os.path.abspath(root)
    out = Discovery()
    pending: list[SourceFile] = []
    for dirpath, dirnames, filenames in os.walk(root):
        rel_dir = os.path.relpath(dirpath, root).replace("\\", "/")
        rel_dir = "" if rel_dir == "." else rel_dir
        inside_dot = any(p in SOURCE_DOT_DIRS for p in rel_dir.split("/"))
        keep = []
        for d in sorted(dirnames):
            rel = f"{rel_dir}/{d}" if rel_dir else d
            if d in IGNORE_DIRS or rel in IGNORE_DIRS:
                continue
            if d.startswith(".") and d not in SOURCE_DOT_DIRS:
                continue
            if inside_dot and d in NESTED_IGNORE:
                continue
            if any(fnmatch.fnmatch(rel, g) or fnmatch.fnmatch(rel + "/", g) for g in ignore):
                continue
            keep.append(d)
        dirnames[:] = keep
        for name in sorted(filenames):
            rel = f"{rel_dir}/{name}" if rel_dir else name
            if any(fnmatch.fnmatch(rel, g) for g in ignore):
                out.skip("ignored")
                continue
            kind = classify(name)
            if not kind:
                continue
            if isinstance(kind, str):
                out.skip(kind)
                continue
            full = os.path.join(dirpath, name)
            try:
                if os.path.getsize(full) > MAX_BYTES:
                    out.skip("large")
                    continue
            except OSError:
                continue
            pending.append(SourceFile(rel, full, kind[0], kind[1]))

    def read(f: SourceFile) -> SourceFile:
        try:
            with open(f.abs, "rb") as fh:
                raw = fh.read()
            f.text = raw.decode("utf-8-sig", errors="replace").replace("\r\n", "\n").replace("\r", "\n")
        except OSError:
            f.text = ""
        return f

    with ThreadPoolExecutor(max_workers=8) as pool:
        loaded = list(pool.map(read, pending))
    for f in loaded:
        if not f.text.strip():
            continue
        if f.kind in ("markup", "style", "code") and _minified(f.text):
            out.skip("minified")
            continue
        if f.kind == "style" and _generated_css(f.text):
            out.skip("generated")
            continue
        out.files.append(f)
    return out
