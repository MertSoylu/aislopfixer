# aislopfixer

**How many design decisions does your landing page actually contain?**

`aislopfixer` measures how much of a web project's design is the template every
model converges on, and how much of it somebody actually decided. Then it
derives a design system that belongs to *this* project and rewrites the class
lists onto it. It works offline and deterministically, with no API keys and no LLM.

[![CI](https://github.com/MertSoylu/aislopfixer/actions/workflows/ci.yml/badge.svg)](https://github.com/MertSoylu/aislopfixer/actions/workflows/ci.yml)
[![npm](https://img.shields.io/npm/v/@mertsoylu/aislopfixer.svg)](https://www.npmjs.com/package/@mertsoylu/aislopfixer)
[![Python](https://img.shields.io/badge/python-%E2%89%A53.11-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/license-MIT-green.svg)](https://github.com/MertSoylu/aislopfixer/blob/main/LICENSE)

**Current version: 1.0.0** · [Türkçe](https://github.com/MertSoylu/aislopfixer/blob/main/README.tr.md)

![aislopfixer scoring a generated landing page, then rewriting it](https://raw.githubusercontent.com/MertSoylu/aislopfixer/main/docs/media/demo.gif)

---

## The problem

AI slop is no longer typos. Current models write clean, accessible, semantic
markup. It all still looks the same:

```html
<section class="py-20 bg-white">
  <div class="max-w-7xl mx-auto px-4 text-center">
    <h2 class="text-4xl font-bold text-gray-900 mb-4">Features</h2>
    <p class="text-lg text-gray-600 mb-12">Everything you need</p>
    <div class="grid md:grid-cols-3 gap-8">
      <div class="rounded-2xl border p-6 shadow-sm">…</div>
```

No class in that block is wrong, and a linter has nothing to say about it. It
is still the template, because:

- `py-20` is on nine bands out of nine, so the page has **one rhythm, not a rhythm**
- `max-w-7xl mx-auto px-4` is everywhere, so there is **one container decision**
- every section heading is `text-center`
- `grid-cols-3` appears three times, always with equal cards
- four type sizes, all straight off Tailwind's ramp, untouched: **zero type decisions**
- the same `rounded-2xl border shadow-sm` on every card

The slop is not in any single token. It is in the **distribution**, so this tool
counts distributions, not matches.

## What it measures

Every utility class and every CSS declaration is decoded into an *axis*
(type, color, space, layout, shape, material, motion) and an *origin*:

| origin | example | weight | meaning |
|---|---|---:|---|
| default | `py-20`, `text-xl`, `bg-gray-100`, `padding: 5rem 0` | 0.25 | the framework chose |
| literal | a raw value in a stylesheet | 1.0 | someone typed it |
| arbitrary | `text-[2.75rem]`, `bg-(--brand)` | 1.0 | someone looked at the screen |
| token | `bg-surface`, `rounded-panel`, keys your config redefined | 1.5 | someone built a system |

From that come two numbers:

- **Decisions**: the share of the project's own vocabulary that was *chosen*,
  plus structural decisions that no value table can see (band rhythm variety, a
  broken container, asymmetric columns, alignment variety). It is normalized
  against the vocabulary, not the page size, so using *more* of the framework
  never helps.
- **Repetition**: how much of the project is a copy of itself, for example one
  rhythm on every band, one card shape playing feature, price *and* quote, or
  the canonical hero → features → testimonials → pricing → CTA sequence.

```
template score = (100 − decisions) × (0.55 + 0.45 × repetition/100) + template tells (≤ 12)
```

Repetition alone is not slop, because a real design system repeats on purpose.
Few decisions alone is not slop either, because a small, plain, honest page
makes few of them. The template is the combination.

It reads HTML, JSX/TSX, Vue, Svelte, Astro and MDX, plus Tailwind (v3 config and
v4 `@theme`), plain CSS, CSS Modules and styled-components. Components are
expanded into the page that renders them, and Next.js layouts are joined with
their pages, so a componentised template scores the same as its copy-pasted twin.

## Install

```bash
pipx install aislopfixer           # recommended
pip install aislopfixer            # into an environment you manage
npx @mertsoylu/aislopfixer .       # no Python setup: builds a private venv on first run
```

It needs Python 3.11 or newer. The npm launcher finds a Python on your machine
and keeps its own virtualenv under `~/.aislopfixer/`.

## Use

```bash
aislopfixer ./my-site                    # interactive interface
aislopfixer score ./my-site              # the number and what drives it
aislopfixer score ./my-site --json       # machine-readable (schema 1)
aislopfixer fix ./my-site                # derive a system, preview the rewrite and its score
aislopfixer fix ./my-site --diff out.patch   # git-apply-clean patch, writes nothing else
aislopfixer fix ./my-site --apply        # write it (asks first); --axis color to limit it
aislopfixer undo ./my-site               # put every file back
aislopfixer brief ./my-site -o BRIEF.md  # hand the creative part to a person or a coding agent
aislopfixer badge ./my-site              # an SVG badge for your README
aislopfixer score ./monorepo --pages "apps/web/app/(marketing)"   # one site inside a repo
```

Add `--lang tr` (or `AISLOPFIXER_LANG=tr`) for Turkish output.

| report | rewrite |
|---|---|
| ![report screen](https://raw.githubusercontent.com/MertSoylu/aislopfixer/main/docs/media/tui-report.png) | ![rewrite screen](https://raw.githubusercontent.com/MertSoylu/aislopfixer/main/docs/media/tui-fix.png) |

In the interface, `f` opens the rewrite, `1`–`7` limit it to one axis, `n`
tries another archetype, `d` writes the patch, `a` applies it, and `u` undoes it.
`b` writes the brief. `a` never writes on the first press: the first press says
how many edits will land in how many files, and when the measured gain is small
it says that too. The second press writes.

### Per-project settings

```toml
# .aislopfixer.toml
ignore  = ["legacy/**", "src/stories/**"]
pages   = ["app/(marketing)"]
disable = ["copy.stock_headings"]
```

## The rewrite

`fix` picks one of six archetypes (editorial, swiss, terminal, warmcraft,
contrast, archive). The choice is seeded from the project's own name, so **the
same project always gets the same system**, and a hue you authored wins over the
seed. From the archetype it derives a type scale, chroma-based color ramps, a
band rhythm, radii, shadows and motion. It writes them as one `design-system.css`
(Tailwind v4 `@theme` plus plain `:root`), then rewrites class lists onto those tokens.

![the same generated page before and after aislopfixer fix](https://raw.githubusercontent.com/MertSoylu/aislopfixer/main/docs/media/before-after.png)

It is deliberately narrow:

- **Only class lists change.** No tag is added, removed, wrapped or reordered,
  so the result always parses, and the worst case is a page that looks wrong,
  not a build that breaks. Every rewrite is checked byte for byte: everything
  outside the class attributes must be identical.
- The score it shows before you apply is **measured, not modelled**. The rewrite is
  applied in memory and the project is scanned again.
- It is idempotent (a second pass makes zero edits), keeps your line endings and
  BOM, and leaves expressions like `className={cn(…)}` alone, *counting* them
  instead of guessing.
- It is a starting point, not a finished design. In the picture above, the
  doctrine says "separate blocks with a rule instead of cards", and the cards
  are still cards, because removing a card is a markup change. The brief lists
  what the tool will never do, so a person or an agent can.

## GitHub Action

One comment per pull request, kept up to date, showing the score, the axes,
what to fix first, and the change against the base branch.

```yaml
# .github/workflows/design-slop.yml
on: pull_request
permissions: { contents: read, pull-requests: write }
jobs:
  aislopfixer:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: MertSoylu/aislopfixer@v1
        with:
          path: .
```

It never fails a build because of the score. See [docs/github-action.md](https://github.com/MertSoylu/aislopfixer/blob/main/docs/github-action.md)
for the inputs and outputs. Badge: ![template](https://raw.githubusercontent.com/MertSoylu/aislopfixer/main/docs/media/badge-template.svg) ![designed](https://raw.githubusercontent.com/MertSoylu/aislopfixer/main/docs/media/badge-designed.svg)

## Does it work?

There are two circuits. The **corpus** (`bench/cases/`, 17 pages written for
this) checks that the measurement is consistent: generated pages land at
81.5–88, the hand-made ones at 5.8–46.0, so the **separation margin is 35.5
points**. Each generated page has twins in other stacks (HTML, React, Vue,
styled-components, Turkish copy) that must land within 5 points of each other,
and they do. CI fails if any of that moves.

The **field** (`python -m bench.field`) is the open circuit: fifteen public
repositories nobody wrote for this tool, each pinned to a commit.

| repository | expected | score | |
|---|---|---:|---|
| [tailwindtoolbox/Landing-Page](https://github.com/tailwindtoolbox/Landing-Page) | template | 70.3 | ✓ |
| [ixartz/Next-js-Landing-Page-Starter-Template](https://github.com/ixartz/Next-js-Landing-Page-Starter-Template) | template | 61.0 | ✓ |
| [themesberg/landwind](https://github.com/themesberg/landwind) | template | 57.0 | ✓ |
| [cruip/open-react-template](https://github.com/cruip/open-react-template) | crafted | 53.9 | ✓ |
| [steven-tey/precedent](https://github.com/steven-tey/precedent) | crafted | 48.0 | ✓ |
| [Blazity/next-enterprise](https://github.com/Blazity/next-enterprise) | crafted | 48.0 | ✓ |
| [cruip/tailwind-landing-page-template](https://github.com/cruip/tailwind-landing-page-template) | crafted | 47.1 | ✓ |
| [mickasmt/next-saas-stripe-starter](https://github.com/mickasmt/next-saas-stripe-starter) | crafted | 30.7 | ✓ |
| [tholman/tholman.com](https://github.com/tholman/tholman.com) | designed | 27.1 | ✓ |
| [nuxt/nuxt.com](https://github.com/nuxt/nuxt.com) | designed | 25.6 | ✓ |
| [saadeghi/daisyui](https://github.com/saadeghi/daisyui) | designed | 17.0 | ✓ |
| [bchiang7/v4](https://github.com/bchiang7/v4) | designed | 15.5 | ✓ |
| [solidjs/solid-site](https://github.com/solidjs/solid-site) | designed | 7.4 | ✓ |
| [leerob/site](https://github.com/leerob/site) | designed | 44.3 | too little markup to judge |
| [honojs/website](https://github.com/honojs/website) | designed | 19.7 | too little markup to judge |

That is 13 of 13 on the right side, with 2 withheld. `crafted` is a third side on
purpose: commercial kits made by design houses *are* designed (an authored type
ramp, real motion), and what makes them templates is how many sites will copy them,
which no scan of the source can see. The [full table](https://github.com/MertSoylu/aislopfixer/blob/main/bench/field.md) has the
commit hashes, the rewrite result per repository (all verified, all idempotent)
and the reason each repository is on its side. daisyui's 10 342 elements scan in
1.5 seconds.

## What it is not

It is not a linter: ESLint finds broken code, and this finds code that works and
looks like everybody else's. It has no CI gate or threshold, because a threshold on a design
score rewards gaming the measurement. It makes no LLM calls, does no browser
rendering and no pixel diffing, and never changes your DOM structure.

## Develop

```bash
pip install -e ".[dev]"
pytest                    # the suite
python -m bench.run       # corpus calibration and separation margin
python -m bench.field     # clone the field repos into ~/.cache and rebuild bench/field.md
```

The application is Python ([Textual](https://textual.textualize.io/) for the
interface). `bin/cli.js` is only the npm launcher. The architecture is in
[CLAUDE.md](https://github.com/MertSoylu/aislopfixer/blob/main/CLAUDE.md).

## License

MIT
