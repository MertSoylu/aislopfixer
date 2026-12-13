# GitHub Action

The action measures the project on every pull request and keeps **one** comment
up to date with the template score, the per-axis numbers, the findings that move
the score most, and how the score changed against the base branch. It never
fails a build because of the score: the number is information, not a gate.

```yaml
# .github/workflows/design-slop.yml
name: design slop
on: pull_request

permissions:
  contents: read
  pull-requests: write     # to comment; without it the report goes to the job summary only

jobs:
  aislopfixer:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: MertSoylu/aislopfixer@v1   # or @main before the first v1 tag
        with:
          path: .              # the web project inside the repository
          # pages: app/(marketing)   # measure one site inside a monorepo
          # lang: tr
```

## Inputs

| input | default | |
|---|---|---|
| `path` | `.` | project directory, relative to the workspace |
| `pages` | | only measure the site under these paths (comma or newline separated) |
| `comment` | `true` | post and keep updating one pull request comment |
| `compare` | `true` | also measure the base commit and show the difference |
| `lang` | `en` | `en` or `tr` |
| `python-version` | `3.12` | Python to set up; empty to use the runner's own |
| `github-token` | `${{ github.token }}` | token used to comment |

## Outputs

| output | |
|---|---|
| `score` | template score of the head, 0–100, lower is better |
| `grade` | `template`, `near-template`, `mixed`, `designed` or `unmeasured` |
| `delta` | head minus base on a pull request |

Pull requests from forks get a read-only token, so the comment step prints a
warning and the report stays in the job summary.

If you insist on a threshold, build it yourself from the `score` output. The
tool does not offer one on purpose: a threshold on a design score rewards
gaming the measurement rather than designing the page.
