"""Derive a concrete design system for one project.

Two requirements pull against each other. The system must be *specific* — if
every project got the same replacement the tool would swap one template for
another — and *deterministic*, because the rewrite writes these values into
source files and a diff that changes between runs cannot be reviewed.

Both hold by seeding from the project's identity: directory name and package
name through CRC32 (stable across processes, unlike ``hash()``), avalanched
before the modulo. The seed picks an archetype and rotates its hue; the rest is
arithmetic. Where the project already authored a colour of its own, that hue
wins over the seed: a studio that chose its red keeps its red.
"""

from __future__ import annotations

import json
import os
import zlib
from dataclasses import dataclass, field

from ..engine.model import Report
from . import color as C
from .archetypes import ARCHETYPES, BY_KEY, Archetype

# Type-scale exponents per role, clamped so a steep ratio (1.5) and a gentle
# one (1.2) both land on usable sizes.
ROLE_STEPS: dict[str, tuple[float, float, float]] = {
    "display": (4.5, 2.75, 5.0),
    "section": (2.6, 1.75, 3.0),
    "title": (1.6, 1.2, 2.0),
    "lead": (0.9, 1.05, 1.5),
    "body": (0.0, 0.9, 1.15),
    "meta": (-0.8, 0.75, 0.95),
}


@dataclass
class System:
    archetype: Archetype
    seed: int
    accent_hue: float
    inherited_hue: bool
    colors: dict[str, str] = field(default_factory=dict)
    sizes: dict[str, str] = field(default_factory=dict)
    leading: dict[str, str] = field(default_factory=dict)
    tracking: dict[str, str] = field(default_factory=dict)
    families: dict[str, str] = field(default_factory=dict)
    bands: dict[str, str] = field(default_factory=dict)
    measures: dict[str, str] = field(default_factory=dict)
    radii: dict[str, str] = field(default_factory=dict)
    shadows: dict[str, str] = field(default_factory=dict)
    durations: dict[str, str] = field(default_factory=dict)
    easings: dict[str, str] = field(default_factory=dict)

    @property
    def key(self) -> str:
        return self.archetype.key

    @property
    def name(self) -> str:
        return self.archetype.name

    def doctrine(self, lang: str = "en") -> list[str]:
        i = 1 if lang == "tr" else 0
        return [pair[i] for pair in self.archetype.doctrine]

    def as_dict(self) -> dict:
        return {
            "archetype": self.archetype.key, "name": self.archetype.name,
            "note": self.archetype.note, "accent_hue": round(self.accent_hue, 1),
            "inherited_hue": self.inherited_hue,
            "colors": self.colors, "sizes": self.sizes, "leading": self.leading,
            "tracking": self.tracking, "families": self.families, "bands": self.bands,
            "measures": self.measures, "radii": self.radii, "shadows": self.shadows,
            "durations": self.durations, "easings": self.easings,
            "doctrine": self.doctrine("en"),
        }


def first_family(stack: str) -> str:
    return stack.split(",")[0].strip().strip('"')


def project_seed(root: str) -> int:
    """A stable integer identity for a project directory."""
    name = os.path.basename(os.path.abspath(root)) or "project"
    pkg = ""
    try:
        with open(os.path.join(root, "package.json"), encoding="utf-8") as fh:
            pkg = str(json.load(fh).get("name", ""))
    except (OSError, ValueError, AttributeError):
        pkg = ""
    return zlib.crc32(f"{name}|{pkg}".encode())


def inherited_hue(report: Report) -> float | None:
    """The project's own accent hue, if it authored one.

    Only authored values count. A shipped ``indigo-600`` is the thing being
    replaced; inheriting from it would leave the page where it started.
    """
    hues: list[float] = []
    for value in report.palette:
        hsl = C.hsl_of(value)
        if hsl and hsl[1] >= 0.25 and 0.15 <= hsl[2] <= 0.85:
            hues.append(hsl[0])
    if not hues:
        return None
    return hues[0]          # the palette is ordered by use: the most used wins


def _darker(ramp: dict[int, str], chosen: str) -> str:
    steps = sorted(ramp)
    at = next(i for i, step in enumerate(steps) if ramp[step] == chosen)
    return ramp[steps[min(at + 1, len(steps) - 1)]]


def pick_archetype(seed: int, offset: int = 0) -> Archetype:
    mixed = seed ^ (seed >> 13)
    mixed = (mixed * 0x9E3779B1) & 0xFFFFFFFF
    return ARCHETYPES[((mixed >> 11) + offset) % len(ARCHETYPES)]


def derive(root: str, report: Report, *, archetype: str | None = None,
           offset: int = 0) -> System:
    """Build the system this project should have."""
    seed = project_seed(root)
    arch = BY_KEY[archetype] if archetype in BY_KEY else pick_archetype(seed, offset)

    own = inherited_hue(report)
    if own is not None:
        hue, inherited = own, True
    else:
        hue, inherited = (arch.accent_hue + (seed % 47) - 23) % 360, False

    accent = C.ramp(hue, arch.accent_chroma)
    support = C.ramp((hue + arch.support_offset) % 360, arch.accent_chroma * 0.7)
    neutral = C.neutral_ramp(arch.neutral_hue, arch.neutral_tint)

    paper, ink = neutral[50], neutral[950]
    accent_main = C.readable_on(paper, [accent[600], accent[700], accent[800]], 4.5)
    colors = {
        "paper": paper,
        "shell": neutral[100],
        "sink": neutral[200],
        "rule": neutral[200],
        "ink": ink,
        "ink-muted": C.readable_on(paper, [neutral[700], neutral[800]], 4.5),
        "ink-faint": C.readable_on(paper, [neutral[500], neutral[600]], 3.0),
        "accent": accent_main,
        # One step darker than the accent actually chosen: a light hue can
        # step the accent itself down to 800, and a fixed 800 made the hover
        # state the same colour as the rest state.
        "accent-strong": _darker(accent, accent_main),
        "accent-soft": accent[100],
        # Measured against the accent actually chosen, which may have stepped
        # down to 700 or 800 to clear its own contrast target.
        "on-accent": C.readable_on(accent_main, [neutral[50], neutral[950]], 4.5),
        "support": C.readable_on(paper, [support[700], support[800]], 4.5),
        "support-soft": support[100],
    }
    sizes = {role: f"{_clamp(arch.base_size * arch.ratio ** exp, lo, hi):.4g}rem"
             for role, (exp, lo, hi) in ROLE_STEPS.items()}
    return System(
        archetype=arch, seed=seed, accent_hue=hue, inherited_hue=inherited,
        colors=colors, sizes=sizes,
        leading={"display": f"{arch.display_leading}",
                 "title": f"{(arch.display_leading + arch.body_leading) / 2:.2f}",
                 "body": f"{arch.body_leading}"},
        tracking={"display": arch.display_tracking, "body": arch.body_tracking},
        families={"display": arch.display_family, "body": arch.body_family,
                  "mono": arch.mono_family},
        bands=dict(arch.bands), measures=dict(arch.measures), radii=dict(arch.radii),
        shadows=dict(arch.shadows), durations=dict(arch.durations), easings=dict(arch.easings),
    )


def _clamp(value: float, lo: float, hi: float) -> float:
    return max(lo, min(hi, value))
