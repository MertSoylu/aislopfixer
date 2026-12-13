# CLAUDE.md

Guidance for Claude Code when working in this repository.

## What this is

A Python tool, with a CLI and a [Textual](https://textual.textualize.io/) TUI,
that answers one question about a local web project: **how many independent design
decisions does it contain, and how much of it is a copy of itself?** It then
derives a project-specific design system and rewrites class lists onto it. It is
fully offline and deterministic, and needs no API keys.

The application is `src/aislopfixer/`. `bin/cli.js` is only an npm launcher that
builds a private venv under `~/.aislopfixer/venv-<version>/` and runs
`python -m aislopfixer`. `action.yml` plus `src/aislopfixer/action.py` is the
GitHub Action.

**This is not a linter.** It does not look for broken code, security holes or
hallucinated imports; ESLint does that. It detects *design* slop: the template
that current models converge on even when every individual line is correct.

## Commands

```bash
pip install -e ".[dev]"                    # textual + pytest + pytest-asyncio
aislopfixer bench/cases/slop_saas          # TUI (a bare directory opens it)
aislopfixer score bench/cases/slop_saas    # text; --json / --markdown / -o FILE
aislopfixer fix bench/cases/slop_saas      # preview; --diff -, --apply --yes, --axis, --archetype
aislopfixer undo DIR | badge DIR | brief DIR
aislopfixer score ./repo --pages "app/(marketing)"   # one site inside a repo
pytest                                     # full suite
python -m bench.run                        # corpus bands, twin gaps, separation margin
python -m bench.field                      # clone 15 public repos → bench/field.md
python -m bench.field --no-fetch --transform   # re-scan the cache, also rewrite + verify
VHS_NO_SANDBOX=true vhs docs/media/demo.tape   # re-record the README GIF
```

pytest config lives in `pyproject.toml` (`asyncio_mode = "auto"`, `pythonpath =
["src", ".", "tests"]`). TUI tests drive the app with Textual's pilot. CI
(`.github/workflows/ci.yml`) runs the suite on Linux, macOS and Windows ×
Python 3.11/3.13, the corpus calibration, and the Action against itself.
`field.yml` re-runs the field table weekly; it is a calibration table, not a gate.

## Layout

```
src/aislopfixer/
├── cli.py, __main__.py    argparse; bare dir / bare tty → TUI
├── i18n.py                EVERY user-visible sentence, en + tr (finding texts too)
├── action.py              the Action's report step: summary, outputs, sticky comment
├── engine/
│   ├── files.py           discovery: what is read, and a census of what is not and why
│   ├── config.py          .aislopfixer.toml: ignore / pages / disable
│   ├── parse/             lexer · markup · classes (expressions) · tailwind · values ·
│   │                      theme (config + @theme) · css · components (imports, modules, styled)
│   ├── project.py         load(): discover → parse → wire everything that crosses files
│   ├── render.py          authored tree → rendered tree (components, slots, layouts, loops)
│   ├── sections.py        bands and their roles (hero, features, … gallery, prose)
│   ├── measure/           vocabulary · structure · rhythm · layout · repetition ·
│   │                      palette · surface · copy · states   (measure(ctx) -> Result)
│   ├── model.py           Axis, Origin, Decl, Element, Document, Finding, Report, Coverage
│   └── score.py           analyze(), the formula, TELLS, SELF_FIXABLE, projected()
├── system/                archetypes · color (chroma ramps) · derive · emit
├── rewrite/               classmap · plan · apply · diff · verify · preview
├── output/                data (JSON, schema 1) · text · markdown · badge · brief ·
│                          explain · fixtext
└── tui/                   app · screens (scan → report → fix) · widgets · app.tcss
bench/   cases.py (labelled corpus + bands + twins) · run.py · field.py · field.md · cases/
```

## The central idea

```html
<section class="py-20 bg-white">
  <div class="max-w-7xl mx-auto px-4 text-center">
    <h2 class="text-4xl font-bold text-gray-900 mb-4">Features</h2>
```

That is seven classes and roughly one and a half decisions. No token is forbidden;
the slop is in the *distribution*, so the engine counts distributions, not matches.

Every utility and CSS declaration decodes to a `Decl` with an axis and an
`Origin`: DEFAULT 0.25 (the framework chose), LITERAL / ARBITRARY 1.0, TOKEN 1.5
(someone built a system). **Unknown utilities are dropped, never guessed at.**

```
template = (100 − decisions) × (0.55 + 0.45 × repetition/100) + min(12, 2 × tells with severity ≥ 0.6)
```

Both axes are needed. A real design system repeats on purpose, and a small, honest
page makes few decisions. The template is the combination.

## Rules the measurement keeps (each one was a real bug)

- **Two trees.** `render.py` builds a rendered tree per page: component usages
  are expanded, `{children}`/`<slot>` filled, Next.js `layout.*` chains joined,
  and a loop over an array whose length can be read from the source is repeated.
  *Structure* (rhythm, layout, repetition, contrast, band roles) reads the
  rendered pages. *Anything that counts what a person wrote* (vocabulary,
  palette, copy, states) reads the authored documents. Getting this backwards
  makes a componentised project measure as a small one. Nothing in the expansion
  guesses: an unreadable array repeats once, and the caps under-report.
- **Class expressions are evaluated, not scraped** (`parse/classes.py`). A token
  welded to an interpolation (`` `py-${n}` ``) yields nothing, a condition's
  operand is not a class, and with known props a decidable branch collapses.
- **The target is the vocabulary, not the page.** An axis scores weighted
  decisions over distinct entries, so using more of the framework never helps,
  and a redefined scale (a ten-step ramp) folds into one decision worth more than one.
- **The project's config decides what "default" means.** Keys the project's
  Tailwind config or `@theme` *redefines* are TOKEN; restating a stock value is not
  a redefinition.
- **Two dialects, one vocabulary.** `padding: 5rem 0` is `py-20` DEFAULT and
  `#4f46e5` is `indigo-600`, but only *exact* matches convert. `py-[2.5rem]` is
  `py-10`. External stylesheets, CSS Modules and styled-components are wired to
  the elements they style.
- **An unused axis is excluded, not scored zero.** Declining shadows is a decision.
- **Provenance is not repetition.** Stock-palette share costs decisions, not repetition.
- **Repetition must cross a boundary** (sections or files) to count. Three
  identical cards side by side are a list.
- **A coverage measure only speaks about a claim**: a half-finished dark mode,
  never the absence of one.
- **An empty measurement withholds the score.** Zero decisions and zero
  repetition would otherwise read as 55/100. A scan that never read a page end to
  end says it is partial.
- When a measure has a cap or a sample limit, **say so in the finding**.

## The rewrite

- **Only class lists change.** No tag is added, removed, wrapped or reordered.
  The asymmetric grid is a grid template on the grid itself, and the full-bleed
  break is the container's `max-w-none`. `verify.class_only` checks this byte for byte;
  `verify.nonsense` catches duplicate or contradictory classes.
- Context (band role, grid, container) comes from the rendered page, and the edit
  lands in the authored element. A shared component takes its majority role.
- Expressions it cannot rewrite are skipped **and counted**.
- Edits apply right to left; files are read LF-normalised and written back with
  their original line endings and BOM; a stale span refuses to write.
- It is idempotent (a second pass makes zero edits, which is tested) and has an
  undo snapshot in `.aislopfixer/undo/`.
- **Forecast by running, not modelling.** `preview` applies the plan in memory
  and re-measures with the same `load` path (overrides can add the token file).
  The emitted system file (marker "aislopfixer: derived design system") counts for
  theme keys only, never as a document.
- The archetype is seeded by CRC32 of the project's name and package name, avalanched.
  Same project, same system. A hue the project authored wins over the seed.

## Adding a metric

1. Add a module in `engine/measure/` with `measure(ctx) -> Result` (findings plus
   per-axis repetition). Metrics never mutate the project and never read each other.
2. Decide which tree it reads (see above) and wire it into `score.analyze`.
3. Every finding needs a stable `id`, a `stat`, `params`, real evidence
   positions, and **title / detail / fix text in both languages in
   `i18n.py`**. A finding with no fix is noise.
4. Add a labelled case to `bench/cases/` and its band to `bench/cases.py`.
   **Write the clean twin too**, because a metric that cannot separate its slop
   case from the closest honest page is not a detector. Use `family="probe"` for a
   case that only pins one finding. Use `twin_of` for pairs that must land within
   `TWIN_MARGIN`.
5. If it is a signature tell of the template, add its id to `score.TELLS`; if
   the rewrite closes it, add it to `score.SELF_FIXABLE`.

## Calibration

- `bench.run` must stay green: every case in its band, twins together, and a
  separation margin of at least 10 between the lowest template and the highest
  of everything else.
- `mid_human_tailwind` is the most important case: a real person's page built
  from Tailwind defaults. It must land in the middle. A change that pushes it up
  is a false positive, even if everything else passes.
- `bench/field.md` has three sides: template, designed, and **crafted**
  (commercial kits by design houses, judged against the band the corpus pins for
  `crafted_kit`). A repository on the wrong side either fixes the measurement or
  joins the corpus. **Never hand-tune a score to make the field table look better.**

## Notes

- The UI speaks English by default and Turkish with `--lang tr` /
  `AISLOPFIXER_LANG`. Code, identifiers and comments are English.
- There is no CI gate and no exit-code threshold on the score, on purpose.
- A TUI screen can be current before its widgets are mounted, so tests wait for
  the widget, not the screen (`tests/test_tui.py::_on`).
- Deliberate non-goals: LLM calls, CI thresholds, DOM restructuring, browser
  rendering or pixel diffing, and code-error rules.

## Media

`docs/media/` holds what the README shows. `demo.tape` re-records the GIF from
the repo root (`VHS_NO_SANDBOX=true vhs docs/media/demo.tape`, needs `ttyd` and
a Chromium). The TUI PNGs are `app.save_screenshot()` SVGs rendered with
Playwright. The before/after page is `slop_saas` compiled with Tailwind v4 (the
case's CDN script cannot load offline) before and after `fix --apply`.

**The archetype is seeded from the directory name.** A copy rewritten under
another name (`demo/after`) gets a different system than the TUI screenshot of
`slop_saas`. Keep the copy's directory named `slop_saas` so every picture shows
the same archetype (Editorial, 88 → 21).

## Release checklist

1. Bump `version` in `package.json`, `pyproject.toml` and
   `src/aislopfixer/__init__.py`, plus the "Current version" line in `README.md`
   and "Güncel sürüm" in `README.tr.md`. `tests/test_cli.py::test_versions_agree`
   fails until all five match.
2. **The owner tags and publishes. Never push tags, create releases or publish
   from a session.** For the owner:
   - `git tag vX.Y.Z && git tag -f v1 && git push origin vX.Y.Z && git push -f origin v1`.
     The README's Action example uses `@v1`, so the moving `v1` tag must follow
     every 1.x release.
   - PyPI: `python -m build && twine upload dist/*` (setuptools ≥ 77, SPDX license).
   - npm: `npm publish` (`@mertsoylu/aislopfixer`, public). The `files` list
     excludes bytecode; CI's `package` job checks the tarball.
   - 1.0 is a breaking change from 0.7 (subcommands; a bare `aislopfixer <dir>`
     still opens the TUI). The 0.7 code lives on the `legacy` branch.

## Not verified yet

Things 1.0 shipped without proving. Close one, then delete its line.

- Installing from the real registries (`pipx install aislopfixer`, `npx
  @mertsoylu/aislopfixer`). CI only installs from the checkout.
- The Action through a `@v1` tag. CI only runs it as `uses: ./`.
- The TUI by hand in a real Windows terminal (only the pilot tests and screenshots).
- The rewrite's *visual* result anywhere but `slop_saas`. The field repos are
  checked only by score, `class_only` and idempotence. Asymmetric grids can leave
  a narrow column cramped (visible in the before/after picture).
- `field.yml` has never run on GitHub. It has only been run locally.
