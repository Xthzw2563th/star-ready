"""Audit logic for star-ready: score how launch-ready a repo folder looks."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path

# ---------------------------------------------------------------------------
# Data model
# ---------------------------------------------------------------------------


@dataclass
class CheckResult:
    """One scored check."""

    id: str
    category: str
    label: str
    passed: bool
    points: float
    max_points: float
    fix: str
    effort: str  # "low" | "medium" | "high"
    detail: str = ""

    @property
    def lost(self) -> float:
        return round(self.max_points - self.points, 2)

    @property
    def priority(self) -> float:
        """Impact-per-effort ranking used for the fix list."""
        effort_weight = {"low": 1.0, "medium": 2.0, "high": 3.5}[self.effort]
        return self.lost / effort_weight


@dataclass
class AuditReport:
    path: str
    title: str
    tagline: str
    score: int
    grade: str
    checks: list[CheckResult] = field(default_factory=list)
    categories: dict[str, dict[str, float]] = field(default_factory=dict)
    suggested_description: str = ""
    suggested_keywords: list[str] = field(default_factory=list)
    suggested_topics: list[str] = field(default_factory=list)
    detected_stack: list[str] = field(default_factory=list)

    @property
    def fixes(self) -> list[CheckResult]:
        """Failed/partial checks, best impact-per-effort first."""
        failing = [c for c in self.checks if not c.passed]
        return sorted(failing, key=lambda c: (-c.priority, -c.lost, c.id))

    def to_dict(self) -> dict:
        data = asdict(self)
        data["fixes"] = [
            {
                "id": c.id,
                "label": c.label,
                "fix": c.fix,
                "impact_points": c.lost,
                "effort": c.effort,
            }
            for c in self.fixes
        ]
        for check in data["checks"]:
            check["lost"] = round(check["max_points"] - check["points"], 2)
        return data


def grade_for(score: int) -> str:
    if score >= 90:
        return "A"
    if score >= 80:
        return "B"
    if score >= 70:
        return "C"
    if score >= 60:
        return "D"
    return "F"


# ---------------------------------------------------------------------------
# README parsing helpers
# ---------------------------------------------------------------------------

_BADGE_RE = re.compile(r"(!\[.*?\]\(.*?\)|\[.*?\]\(https?://[^)]*badge[^)]*\))", re.I)
_IMAGE_RE = re.compile(r"!\[[^\]]*\]\(([^)]+)\)|<img\s[^>]*src=[\"']([^\"']+)", re.I)
_HEADING_RE = re.compile(r"^(#{1,6})\s+(.+?)\s*#*\s*$", re.M)
_STOPWORDS = {
    "the", "a", "an", "and", "or", "of", "to", "for", "with", "your", "you",
    "how", "what", "why", "this", "that", "from", "into", "using", "use",
    "getting", "started", "guide", "overview", "about", "more", "all",
}


def find_readme(root: Path) -> Path | None:
    for name in ("README.md", "README.rst", "README.txt", "README", "readme.md"):
        candidate = root / name
        if candidate.is_file():
            return candidate
    return None


def read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8", errors="replace")
    except OSError:
        return ""


def extract_title(readme: str, fallback: str) -> str:
    match = re.search(r"^#\s+(.+?)\s*#*\s*$", readme, re.M)
    if match:
        title = re.sub(r"[*_`\[\]()]", "", match.group(1)).strip()
        if title:
            return title
    return fallback


def _is_decoration(line: str) -> bool:
    stripped = line.strip()
    if not stripped:
        return True
    if stripped.startswith(("#", "!", "<", "|", "---", "===", "[!")):
        return True
    if _BADGE_RE.fullmatch(stripped):
        return True
    if re.fullmatch(r"\[.*?\]\(.*?\)", stripped):
        return True
    return False


def extract_tagline(readme: str) -> str:
    """First real sentence near the top, ideally right after the H1."""
    lines = readme.splitlines()
    start = 0
    for i, line in enumerate(lines[:40]):
        if re.match(r"^#\s+", line):
            start = i + 1
            break
    for line in lines[start : start + 25]:
        if _is_decoration(line):
            continue
        text = re.sub(r"[*_`>]", "", line).strip()
        text = re.sub(r"\[([^\]]+)\]\([^)]*\)", r"\1", text)
        if 15 <= len(text) <= 220:
            return text
        if len(text) > 220:
            return text[:217].rstrip() + "..."
    return ""


def extract_headings(readme: str) -> list[str]:
    return [m.group(2).strip() for m in _HEADING_RE.finditer(readme)]


def suggest_keywords(headings: list[str], title: str, limit: int = 8) -> list[str]:
    words: Counter[str] = Counter()
    for text in [title, *headings]:
        for word in re.findall(r"[a-zA-Z][a-zA-Z0-9+-]{2,}", text.lower()):
            if word not in _STOPWORDS:
                words[word] += 1
    return [word for word, _ in words.most_common(limit)]


# ---------------------------------------------------------------------------
# Stack / topic detection
# ---------------------------------------------------------------------------

_MANIFEST_TOPICS: list[tuple[str, list[str]]] = [
    ("pyproject.toml", ["python"]),
    ("setup.py", ["python"]),
    ("requirements.txt", ["python"]),
    ("package.json", ["javascript", "nodejs"]),
    ("tsconfig.json", ["typescript"]),
    ("go.mod", ["go", "golang"]),
    ("Cargo.toml", ["rust"]),
    ("Gemfile", ["ruby"]),
    ("composer.json", ["php"]),
    ("pom.xml", ["java"]),
    ("build.gradle", ["java", "gradle"]),
    ("Dockerfile", ["docker"]),
    ("deno.json", ["deno", "typescript"]),
    ("mix.exs", ["elixir"]),
    ("pubspec.yaml", ["dart", "flutter"]),
]

_KEYWORD_TOPICS = {
    "cli": "cli",
    "api": "api",
    "agent": "ai-agent",
    "agents": "ai-agents",
    "mcp": "mcp",
    "llm": "llm",
    "arabic": "arabic",
    "github": "github",
    "automation": "automation",
    "developer": "developer-tools",
    "markdown": "markdown",
    "testing": "testing",
    "data": "data",
    "web": "web",
}


def detect_stack(root: Path) -> list[str]:
    stack: list[str] = []
    for filename, topics in _MANIFEST_TOPICS:
        if (root / filename).is_file():
            for topic in topics:
                if topic not in stack:
                    stack.append(topic)
    if (root / ".github" / "workflows").is_dir():
        if "github-actions" not in stack:
            stack.append("github-actions")
    if not stack:
        # Fall back to dominant source extension (shallow scan only).
        ext_topics = {".py": "python", ".js": "javascript", ".ts": "typescript",
                      ".go": "go", ".rs": "rust", ".rb": "ruby", ".java": "java"}
        counts: Counter[str] = Counter()
        for path in root.rglob("*"):
            if path.is_file() and path.suffix in ext_topics:
                if ".git" not in path.parts:
                    counts[ext_topics[path.suffix]] += 1
        if counts:
            stack.append(counts.most_common(1)[0][0])
    return stack


def suggest_topics(stack: list[str], keywords: list[str], limit: int = 10) -> list[str]:
    topics = list(stack)
    for keyword in keywords:
        topic = _KEYWORD_TOPICS.get(keyword)
        if topic and topic not in topics:
            topics.append(topic)
    return topics[:limit]


# ---------------------------------------------------------------------------
# Filesystem probes
# ---------------------------------------------------------------------------


def _exists_any(root: Path, names: list[str]) -> bool:
    return any((root / name).exists() for name in names)


def _has_issue_templates(root: Path) -> tuple[bool, bool]:
    """Return (any_template, both_bug_and_feature)."""
    template_dir = root / ".github" / "ISSUE_TEMPLATE"
    names: list[str] = []
    if template_dir.is_dir():
        names = [p.name.lower() for p in template_dir.iterdir() if p.is_file()]
    if (root / ".github" / "ISSUE_TEMPLATE.md").is_file():
        names.append("issue_template.md")
    if not names:
        return False, False
    has_bug = any("bug" in n for n in names)
    has_feature = any("feature" in n for n in names)
    return True, has_bug and has_feature


def _has_ci(root: Path) -> bool:
    workflows = root / ".github" / "workflows"
    if workflows.is_dir():
        return any(p.suffix in {".yml", ".yaml"} for p in workflows.iterdir() if p.is_file())
    return _exists_any(root, [".gitlab-ci.yml", ".travis.yml", "azure-pipelines.yml",
                               ".circleci/config.yml"])


def _has_tests(root: Path) -> bool:
    if _exists_any(root, ["tests", "test", "__tests__", "spec"]):
        return True
    for pattern in ("test_*.py", "*_test.py", "*_test.go", "*.test.js", "*.test.ts"):
        if any(".git" not in p.parts for p in root.rglob(pattern)):
            return True
    return False


# ---------------------------------------------------------------------------
# The audit
# ---------------------------------------------------------------------------

# (id, category, label, max_points, effort, fix)
_CHECK_DEFS = [
    ("readme_exists", "README & pitch", "README file exists", 8, "low",
     "Add a README.md — it is your repo's landing page."),
    ("readme_length", "README & pitch", "README has real substance (3k+ chars)", 6, "medium",
     "Grow the README past ~3,000 characters: problem, features, install, usage, FAQ."),
    ("h1_title", "README & pitch", "Clear H1 title", 5, "low",
     "Start the README with a single `# Project Name` heading."),
    ("tagline", "README & pitch", "One-line tagline near the top", 6, "low",
     "Put a one-sentence pitch directly under the title: what it does and for whom."),
    ("demo_media", "README & pitch", "Demo image / GIF / video / live link", 9, "medium",
     "Add a screenshot, GIF, demo video, or live-demo link near the top of the README."),
    ("install", "Getting started", "Install instructions", 7, "low",
     "Add an Install section with a copy-pasteable command."),
    ("usage", "Getting started", "Usage / quickstart section", 7, "low",
     "Add a Usage or Quickstart section showing the first successful run."),
    ("code_examples", "Getting started", "Code examples in README", 5, "low",
     "Include at least one fenced code block with a real example."),
    ("badges", "Trust & polish", "Status badges", 3, "low",
     "Add CI / license / version badges under the title (shields.io)."),
    ("license", "Trust & polish", "License file", 6, "low",
     "Add a LICENSE file (MIT is the default choice for star-friendly projects)."),
    ("contributing", "Community", "Contributing guide", 4, "low",
     "Add CONTRIBUTING.md — run `star-ready fix` to generate one."),
    ("code_of_conduct", "Community", "Code of conduct", 3, "low",
     "Add CODE_OF_CONDUCT.md — run `star-ready fix` to generate one."),
    ("issue_templates", "Community", "Issue templates (bug + feature)", 4, "low",
     "Add .github/ISSUE_TEMPLATE/ bug + feature templates — `star-ready fix` does it."),
    ("pr_template", "Community", "Pull request template", 3, "low",
     "Add .github/pull_request_template.md — `star-ready fix` does it."),
    ("ci", "Trust & polish", "CI workflows", 5, "medium",
     "Add a GitHub Actions workflow that runs your tests on every push."),
    ("tests", "Trust & polish", "Tests present", 5, "high",
     "Add a tests/ folder with real tests; CI green + tests = trust."),
    ("examples", "Getting started", "Examples folder", 3, "medium",
     "Add an examples/ folder people can copy from."),
    ("changelog", "Trust & polish", "Changelog / release notes", 3, "low",
     "Add CHANGELOG.md so visitors see the project is alive and versioned."),
    ("gitignore", "Trust & polish", ".gitignore present", 2, "low",
     "Add a .gitignore for your stack so the repo stays clean."),
    ("description_keywords", "Discoverability", "Headings carry searchable keywords", 3, "low",
     "Use descriptive section headings; GitHub search indexes README text."),
    ("topics_stack", "Discoverability", "Stack detectable for topic suggestions", 3, "low",
     "Commit your manifest (pyproject.toml / package.json / go.mod ...) and set repo topics."),
]

assert sum(d[3] for d in _CHECK_DEFS) == 100, "check weights must total 100"


def audit_repo(path: str | Path) -> AuditReport:
    root = Path(path).expanduser().resolve()
    if not root.is_dir():
        raise NotADirectoryError(f"Not a directory: {root}")

    readme_path = find_readme(root)
    readme = read_text(readme_path) if readme_path else ""
    title = extract_title(readme, root.name)
    tagline = extract_tagline(readme)
    headings = extract_headings(readme)
    lower = readme.lower()

    has_media = bool(_IMAGE_RE.search(readme)) or bool(
        re.search(r"\.(gif|mp4|webm|mov)\b|youtube\.com|youtu\.be|demo[:\s]", lower)
    )
    has_install = bool(re.search(r"^#{1,6}\s+.*(install|setup|getting started)", readme, re.M | re.I)) or bool(
        re.search(r"\b(pip install|pipx install|npm install|yarn add|pnpm add|brew install|"
                  r"cargo install|go install|gem install|docker (run|pull)|apt install)\b", lower)
    )
    has_usage = bool(re.search(r"^#{1,6}\s+.*(usage|quickstart|quick start|how to use|examples?)",
                               readme, re.M | re.I))
    has_code = "```" in readme
    has_badges = "shields.io" in lower or "badge" in lower
    issue_any, issue_both = _has_issue_templates(root)
    stack = detect_stack(root)
    keywords = suggest_keywords(headings, title)

    length = len(readme)
    if length >= 3000:
        length_points = 6.0
    elif length >= 1500:
        length_points = 4.0
    elif length >= 600:
        length_points = 2.0
    elif length > 0:
        length_points = 1.0
    else:
        length_points = 0.0

    # id -> (points, detail)
    outcomes: dict[str, tuple[float, str]] = {
        "readme_exists": (8.0 if readme_path else 0.0,
                          readme_path.name if readme_path else "no README found"),
        "readme_length": (length_points, f"{length} characters"),
        "h1_title": (5.0 if re.search(r"^#\s+\S", readme, re.M) else 0.0, title),
        "tagline": (6.0 if tagline else 0.0, tagline[:80]),
        "demo_media": (9.0 if has_media else 0.0, "media/demo found" if has_media else "none found"),
        "install": (7.0 if has_install else 0.0, ""),
        "usage": (7.0 if has_usage else 0.0, ""),
        "code_examples": (5.0 if has_code else 0.0, f"{readme.count('```') // 2} code block(s)"),
        "badges": (3.0 if has_badges else 0.0, ""),
        "license": (6.0 if _exists_any(root, ["LICENSE", "LICENSE.md", "LICENSE.txt", "LICENCE"]) else 0.0, ""),
        "contributing": (4.0 if _exists_any(root, ["CONTRIBUTING.md", ".github/CONTRIBUTING.md",
                                                    "docs/CONTRIBUTING.md"]) else 0.0, ""),
        "code_of_conduct": (3.0 if _exists_any(root, ["CODE_OF_CONDUCT.md",
                                                       ".github/CODE_OF_CONDUCT.md"]) else 0.0, ""),
        "issue_templates": ((4.0 if issue_both else 2.0) if issue_any else 0.0,
                            "bug + feature" if issue_both else ("partial" if issue_any else "none")),
        "pr_template": (3.0 if _exists_any(root, [".github/pull_request_template.md",
                                                   ".github/PULL_REQUEST_TEMPLATE.md",
                                                   "pull_request_template.md",
                                                   "docs/pull_request_template.md"]) else 0.0, ""),
        "ci": (5.0 if _has_ci(root) else 0.0, ""),
        "tests": (5.0 if _has_tests(root) else 0.0, ""),
        "examples": (3.0 if _exists_any(root, ["examples", "example", "samples", "demo"]) else 0.0, ""),
        "changelog": (3.0 if _exists_any(root, ["CHANGELOG.md", "CHANGELOG", "HISTORY.md",
                                                 "RELEASES.md"]) else 0.0, ""),
        "gitignore": (2.0 if (root / ".gitignore").is_file() else 0.0, ""),
        "description_keywords": (3.0 if len(headings) >= 4 and keywords else
                                 (1.5 if headings else 0.0),
                                 ", ".join(keywords[:5])),
        "topics_stack": (3.0 if stack else 0.0, ", ".join(stack)),
    }

    checks: list[CheckResult] = []
    categories: dict[str, dict[str, float]] = {}
    for check_id, category, label, max_points, effort, fix in _CHECK_DEFS:
        points, detail = outcomes[check_id]
        checks.append(CheckResult(
            id=check_id, category=category, label=label,
            passed=points >= max_points, points=points,
            max_points=float(max_points), fix=fix, effort=effort, detail=detail,
        ))
        bucket = categories.setdefault(category, {"points": 0.0, "max_points": 0.0})
        bucket["points"] += points
        bucket["max_points"] += float(max_points)

    score = int(round(sum(c.points for c in checks)))
    description = tagline or f"{title} — see README for details."
    if len(description) > 160:
        description = description[:157].rstrip() + "..."

    return AuditReport(
        path=str(root),
        title=title,
        tagline=tagline,
        score=score,
        grade=grade_for(score),
        checks=checks,
        categories=categories,
        suggested_description=description,
        suggested_keywords=keywords,
        suggested_topics=suggest_topics(stack, keywords),
        detected_stack=stack,
    )
