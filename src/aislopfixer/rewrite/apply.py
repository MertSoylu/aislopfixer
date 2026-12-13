"""Apply a plan: in memory for the preview and the diff, on disk for real.

Files are edited in their LF-normalised form (the offsets the parser produced)
and written back with their **original line endings and BOM**, so a rewrite on
Windows does not convert a repository to LF or the reverse. A file the tool
cannot round-trip byte for byte — not valid UTF-8, or mixed line endings — is
refused rather than "fixed".

Before anything is written, every original is copied under
``.aislopfixer/undo/``; ``undo`` restores them exactly and deletes the files the
apply created.
"""

from __future__ import annotations

import json
import os
import shutil
import time
from dataclasses import dataclass, field

from .plan import Edit, Plan

STATE_DIR = ".aislopfixer"
UNDO_DIR = "undo"


class StaleEdit(Exception):
    """The file no longer says what the plan read: re-scan before writing."""


@dataclass
class Raw:
    """A file's bytes, split into what the edits see and how to restore it."""

    text: str                 # LF-normalised
    bom: bool = False
    crlf: bool = False

    def encode(self, text: str) -> bytes:
        if self.crlf:
            text = text.replace("\n", "\r\n")
        data = text.encode("utf-8")
        return (b"\xef\xbb\xbf" + data) if self.bom else data


def read_raw(path: str) -> Raw | None:
    try:
        with open(path, "rb") as fh:
            data = fh.read()
    except OSError:
        return None
    bom = data.startswith(b"\xef\xbb\xbf")
    if bom:
        data = data[3:]
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        return None
    crlf = "\r\n" in text
    if crlf:
        normal = text.replace("\r\n", "\n")
        if "\r" in normal or normal.count("\n") != text.count("\r\n"):
            return None            # mixed line endings: cannot restore faithfully
        text = normal
    elif "\r" in text:
        return None
    return Raw(text, bom, crlf)


def apply_edits(text: str, edits: list[Edit]) -> str:
    """Right to left, so earlier offsets stay valid; refuse a stale span."""
    for e in sorted(edits, key=lambda e: (e.start, e.end), reverse=True):
        if text[e.start:e.end] != e.old:
            raise StaleEdit(f"{e.path}:{e.line}")
        text = text[:e.start] + e.new + text[e.end:]
    return text


@dataclass
class Result:
    before: dict[str, Raw] = field(default_factory=dict)    # files that existed
    after: dict[str, str] = field(default_factory=dict)     # LF text after the plan
    refused: list[str] = field(default_factory=list)        # could not round-trip


def render(root: str, plan: Plan) -> Result:
    """Every file the plan touches, before and after, without writing."""
    out = Result()
    for path, edits in plan.by_file().items():
        raw = read_raw(os.path.join(root, path))
        if raw is None:
            out.refused.append(path)
            continue
        out.before[path] = raw
        out.after[path] = apply_edits(raw.text, edits)
    for path, text in plan.created.items():
        raw = read_raw(os.path.join(root, path))
        if raw is not None:
            out.before[path] = raw
        out.after[path] = text
    return out


def write(root: str, plan: Plan) -> Result:
    """Apply the plan to disk, keeping an undo snapshot. Returns what changed."""
    result = render(root, plan)
    undo = os.path.join(root, STATE_DIR, UNDO_DIR)
    if os.path.isdir(undo):
        shutil.rmtree(undo)
    os.makedirs(os.path.join(undo, "files"), exist_ok=True)
    _ignore_state(root)
    manifest = {"time": time.time(), "restored": [], "created": []}
    for path in result.after:
        full = os.path.join(root, path)
        if path in result.before:
            dest = os.path.join(undo, "files", path)
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            shutil.copyfile(full, dest)
            manifest["restored"].append(path)
        else:
            manifest["created"].append(path)
    with open(os.path.join(undo, "manifest.json"), "w", encoding="utf-8") as fh:
        json.dump(manifest, fh, indent=2)
    for path, text in result.after.items():
        full = os.path.join(root, path)
        raw = result.before.get(path) or Raw(text)
        os.makedirs(os.path.dirname(full) or ".", exist_ok=True)
        with open(full, "wb") as fh:
            fh.write(raw.encode(text))
    return result


def _ignore_state(root: str) -> None:
    """The state folder is the tool's, not the project's: keep it out of git."""
    path = os.path.join(root, STATE_DIR, ".gitignore")
    if not os.path.exists(path):
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as fh:
            fh.write("*\n")


def can_undo(root: str) -> bool:
    return os.path.exists(os.path.join(root, STATE_DIR, UNDO_DIR, "manifest.json"))


def undo(root: str) -> list[str]:
    """Restore the last apply exactly. Returns the paths touched."""
    base = os.path.join(root, STATE_DIR, UNDO_DIR)
    try:
        with open(os.path.join(base, "manifest.json"), encoding="utf-8") as fh:
            manifest = json.load(fh)
    except (OSError, ValueError):
        return []
    touched = []
    for path in manifest.get("restored", []):
        shutil.copyfile(os.path.join(base, "files", path), os.path.join(root, path))
        touched.append(path)
    for path in manifest.get("created", []):
        try:
            os.remove(os.path.join(root, path))
            touched.append(path)
        except OSError:
            pass
    shutil.rmtree(base, ignore_errors=True)
    return touched
