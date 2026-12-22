"""Generate the community/launch files a star-ready repo is expected to have.

Nothing here ever overwrites an existing file.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from .audit import extract_tagline, extract_title, find_readme, read_text


@dataclass
class PlannedFile:
    relative_path: str
    content: str
    exists: bool


def _contributing(title: str) -> str:
    return f"""# Contributing to {title}

Thanks for stopping by — contributions of every size are welcome.

## Quick start

1. Fork the repo and clone your fork.
2. Create a branch: `git checkout -b fix/short-description`
3. Make your change and add or update tests for it.
4. Run the test suite and make sure everything passes.
5. Open a pull request describing **what** changed and **why**.

## Ground rules

- Keep pull requests focused: one fix or feature per PR.
- Match the existing code style; small, readable diffs win.
- If you are planning something big, open an issue first so we can agree
  on the approach before you invest hours in it.
- Be kind in reviews. We are all here to make {title} better.

## Reporting bugs

Use the bug report template and include reproduction steps, expected vs.
actual behavior, and your environment (OS, language/runtime version).
"""


def _code_of_conduct(title: str) -> str:
    return f"""# Code of Conduct

{title} is a community project. Everyone who participates — in issues,
pull requests, discussions, or anywhere the project is represented — is
expected to help keep it a welcoming place.

## The short version

- Be respectful and constructive, even when you disagree.
- Critique ideas and code, never people.
- Assume good intent; ask before accusing.
- No harassment, discrimination, personal attacks, or spam.
- Keep private information private — yours and everyone else's.

## Enforcement

Maintainers may edit, hide, or remove contributions that break these
rules, and may warn, temporarily suspend, or permanently remove anyone
whose behavior repeatedly makes the project unwelcoming. Decisions are
made to protect the community, not to win arguments.

If something feels off, contact a maintainer privately with details and
links. Reports are handled discreetly.
"""


def _bug_template() -> str:
    return """---
name: Bug report
about: Something is broken — help us fix it
title: "[Bug] "
labels: bug
---

## What happened?

A clear description of the bug.

## Steps to reproduce

1.
2.
3.

## Expected behavior

What you expected to happen instead.

## Environment

- OS:
- Version of this project:
- Runtime / language version:

## Logs or screenshots

Paste anything that helps (please use code blocks for logs).
"""


def _feature_template() -> str:
    return """---
name: Feature request
about: Suggest an idea that would make this project better
title: "[Feature] "
labels: enhancement
---

## The problem

What are you trying to do that is hard or impossible today?

## Proposed solution

What would you like to happen?

## Alternatives considered

Anything you tried or considered instead?

## Anything else?

Examples, links, or mockups that help explain the idea.
"""


def _pr_template() -> str:
    return """## What does this PR do?

<!-- One or two sentences. Link the issue it closes, if any: Fixes #123 -->

## How was it tested?

<!-- Commands you ran, cases you covered. -->

## Checklist

- [ ] Tests added or updated
- [ ] Docs/README updated if behavior changed
- [ ] No unrelated changes snuck in
"""


def _launch(title: str, tagline: str) -> str:
    pitch = tagline or f"{title} — a new open-source project."
    x_post = f"{pitch}\n\nJust open-sourced {title} ⭐\nFeedback and stars welcome!"
    if len(x_post) > 280:
        x_post = x_post[:277].rstrip() + "..."
    return f"""# Launch checklist for {title}

> {pitch}

## Before you post

- [ ] README opens with title, one-line pitch, and a demo image/GIF
- [ ] Install command works from a clean machine (test it!)
- [ ] Repo description + topics are set on GitHub
- [ ] License file present
- [ ] CI is green on the default branch
- [ ] First release tagged (v0.1.0) with short release notes
- [ ] You have 2-3 hours free to answer comments after posting

## Where to post

- [ ] X / Twitter (draft below)
- [ ] Reddit — a relevant subreddit, following its self-promo rules
- [ ] Hacker News — "Show HN" (title below)
- [ ] Dev.to / Hashnode write-up: the problem, the build, lessons learned
- [ ] Relevant awesome-list pull request
- [ ] Discord/Slack communities you are genuinely part of

## After posting

- [ ] Reply to every comment quickly and kindly
- [ ] Turn repeated questions into README FAQ entries
- [ ] File good suggestions as issues; ship one fast follow-up fix
- [ ] Thank stargazers/contributors in the next release notes

---

## Draft: X post

{x_post}

## Draft: Reddit post

**Title:** I built {title} — {pitch}

**Body:**

Hi everyone — I kept hitting this problem, so I built {title}.

{pitch}

It is open source (MIT), installs in one command, and I would genuinely
love feedback: what is missing, what is confusing, what would make you
use it weekly?

Repo: <paste GitHub link>

## Draft: Hacker News

**Title:** Show HN: {title} – {pitch.rstrip('.')}

**First comment:** Hi HN — {pitch} I built it because existing options
were too heavy for the job. Happy to answer questions about how it works
and where it is going next.
"""


def plan_fixes(path: str | Path) -> list[PlannedFile]:
    """Files `fix` would create, with existence flags. Never overwrites."""
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")
    readme_path = find_readme(root)
    readme = read_text(readme_path) if readme_path else ""
    title = extract_title(readme, root.name)
    tagline = extract_tagline(readme)

    planned = [
        ("CONTRIBUTING.md", _contributing(title)),
        ("CODE_OF_CONDUCT.md", _code_of_conduct(title)),
        (".github/ISSUE_TEMPLATE/bug_report.md", _bug_template()),
        (".github/ISSUE_TEMPLATE/feature_request.md", _feature_template()),
        (".github/pull_request_template.md", _pr_template()),
        ("LAUNCH.md", _launch(title, tagline)),
    ]
    return [
        PlannedFile(relative_path=rel, content=content, exists=(root / rel).exists())
        for rel, content in planned
    ]


def apply_fixes(path: str | Path, dry_run: bool = False) -> list[PlannedFile]:
    """Create missing files (unless dry_run). Returns the full plan."""
    root = Path(path).expanduser().resolve()
    plan = plan_fixes(root)
    if dry_run:
        return plan
    for item in plan:
        if item.exists:
            continue
        target = root / item.relative_path
        target.parent.mkdir(parents=True, exist_ok=True)
        # "x" mode: fail rather than overwrite if the file appeared meanwhile.
        with target.open("x", encoding="utf-8") as handle:
            handle.write(item.content)
    return plan
