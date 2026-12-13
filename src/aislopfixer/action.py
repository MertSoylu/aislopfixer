"""The GitHub Action's last step: summary, outputs and one sticky PR comment.

Run by ``action.yml`` after the head (and, on a pull request, the base) were
scored to JSON. The comment is found by its marker and edited in place, so a
pull request carries one comment however many times it is pushed. Nothing here
fails the build because of a score: the number is information, not a gate. A
token that may not comment (a fork's pull request) is a warning, not an error.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

from .i18n import LANGS, set_lang
from .output.markdown import MARKER, render


def _load(path: str | None) -> dict | None:
    if not path or not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return None


def _append(env: str, text: str) -> None:
    target = os.environ.get(env)
    if target:
        with open(target, "a", encoding="utf-8") as fh:
            fh.write(text)


def _request(method: str, url: str, token: str, body: dict | None = None):
    data = json.dumps(body).encode() if body is not None else None
    req = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28", "User-Agent": "aislopfixer-action",
        **({"Content-Type": "application/json"} if data else {})})
    with urllib.request.urlopen(req, timeout=30) as resp:
        raw = resp.read()
        return json.loads(raw) if raw else None


def _pull_number() -> int | None:
    path = os.environ.get("GITHUB_EVENT_PATH")
    if not path or not os.path.exists(path):
        return None
    with open(path, encoding="utf-8") as fh:
        event = json.load(fh)
    pr = event.get("pull_request") or {}
    return pr.get("number")


def comment(body: str, token: str) -> str:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    api = os.environ.get("GITHUB_API_URL", "https://api.github.com")
    number = _pull_number()
    if not (repo and number and token):
        return "skipped (not a pull request)"
    base = f"{api}/repos/{repo}/issues/{number}/comments"
    try:
        page = 1
        while True:
            found = _request("GET", f"{base}?per_page=100&page={page}", token) or []
            for c in found:
                if MARKER in (c.get("body") or ""):
                    _request("PATCH", f"{api}/repos/{repo}/issues/comments/{c['id']}", token, {"body": body})
                    return "updated"
            if len(found) < 100:
                break
            page += 1
        _request("POST", base, token, {"body": body})
        return "created"
    except urllib.error.HTTPError as exc:
        print(f"::warning title=aislopfixer::could not comment on the pull request "
              f"(HTTP {exc.code}); give the job 'pull-requests: write'. The report is in the job summary.")
        return f"failed ({exc.code})"
    except urllib.error.URLError as exc:
        print(f"::warning title=aislopfixer::could not reach the GitHub API ({exc.reason}).")
        return "failed"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="python -m aislopfixer.action")
    p.add_argument("--head", required=True)
    p.add_argument("--base")
    p.add_argument("--comment", default="true")
    p.add_argument("--lang", default="en", choices=LANGS)
    args = p.parse_args(argv)
    set_lang(args.lang)
    head = _load(args.head)
    if head is None:
        print("::error title=aislopfixer::the scan produced no report")
        return 1
    base = _load(args.base)
    body = render(head, base=base, marker=True, limit=5)
    _append("GITHUB_STEP_SUMMARY", body.replace(MARKER + "\n", "") + "\n")
    score = head.get("template_score", 0.0)
    delta = ""
    if base and base.get("measured") and head.get("measured"):
        delta = f"{score - base['template_score']:+.1f}"
    _append("GITHUB_OUTPUT", f"score={score}\ngrade={head.get('grade', '')}\ndelta={delta}\n")
    if args.comment.lower() in ("true", "1", "yes"):
        state = comment(body, os.environ.get("GITHUB_TOKEN", ""))
        print(f"aislopfixer: pull request comment {state}")
    print(f"aislopfixer: template score {score} ({head.get('grade', '')})"
          + (f", {delta} vs base" if delta else ""))
    return 0


if __name__ == "__main__":
    sys.exit(main())
