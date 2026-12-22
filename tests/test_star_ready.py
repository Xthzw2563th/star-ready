"""Thorough unittest suite for star-ready (temp dirs only, no network)."""

from __future__ import annotations

import io
import json
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from star_ready.audit import (  # noqa: E402
    audit_repo,
    detect_stack,
    extract_tagline,
    extract_title,
    grade_for,
    suggest_topics,
)
from star_ready.cli import badge_markdown, main  # noqa: E402
from star_ready.fix import apply_fixes, plan_fixes  # noqa: E402

RICH_README = """# demo-tool

[![CI](https://img.shields.io/badge/ci-passing-green)](https://example.com)

Turn messy folders into clean demos in one command, for busy developers.

![demo](assets/demo.gif)

## Install

```bash
pip install demo-tool
```

## Usage

```bash
demo-tool run ./folder
```

## Features

- Fast, zero dependencies, works offline.
- Friendly CLI with JSON output for automation and CI pipelines.

## How it works

It scans, scores, and reports. """ + ("Detailed explanation sentence. " * 120) + """

## FAQ

**Does it need an account?** No.

## License

MIT
"""


def make_rich_repo(root: Path) -> Path:
    (root / "README.md").write_text(RICH_README, encoding="utf-8")
    (root / "LICENSE").write_text("MIT License\n", encoding="utf-8")
    (root / "CONTRIBUTING.md").write_text("# Contributing\n", encoding="utf-8")
    (root / "CODE_OF_CONDUCT.md").write_text("# Code of Conduct\n", encoding="utf-8")
    (root / "CHANGELOG.md").write_text("# Changelog\n", encoding="utf-8")
    (root / ".gitignore").write_text("__pycache__/\n", encoding="utf-8")
    (root / "pyproject.toml").write_text("[project]\nname='demo-tool'\n", encoding="utf-8")
    (root / "tests").mkdir()
    (root / "tests" / "test_demo.py").write_text("def test_ok():\n    assert True\n")
    (root / "examples").mkdir()
    (root / "examples" / "basic.md").write_text("# Example\n")
    workflows = root / ".github" / "workflows"
    workflows.mkdir(parents=True)
    (workflows / "ci.yml").write_text("name: CI\non: [push]\n")
    templates = root / ".github" / "ISSUE_TEMPLATE"
    templates.mkdir(parents=True)
    (templates / "bug_report.md").write_text("bug\n")
    (templates / "feature_request.md").write_text("feature\n")
    (root / ".github" / "pull_request_template.md").write_text("## What\n")
    return root


def run_cli(argv: list[str]) -> tuple[int, str, str]:
    out, err = io.StringIO(), io.StringIO()
    with redirect_stdout(out), redirect_stderr(err):
        code = main(argv)
    return code, out.getvalue(), err.getvalue()


class AuditTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_empty_folder_scores_near_zero(self) -> None:
        report = audit_repo(self.root)
        self.assertLessEqual(report.score, 5)
        self.assertEqual(report.grade, "F")
        self.assertTrue(report.fixes)

    def test_rich_repo_scores_high(self) -> None:
        make_rich_repo(self.root)
        report = audit_repo(self.root)
        self.assertGreaterEqual(report.score, 95)
        self.assertEqual(report.grade, "A")
        self.assertEqual(report.title, "demo-tool")
        self.assertIn("clean demos", report.tagline)

    def test_weights_total_100(self) -> None:
        report = audit_repo(self.root)
        self.assertEqual(sum(c.max_points for c in report.checks), 100)

    def test_category_breakdown_sums_to_score(self) -> None:
        make_rich_repo(self.root)
        report = audit_repo(self.root)
        total = sum(b["points"] for b in report.categories.values())
        self.assertAlmostEqual(total, report.score, delta=1)

    def test_partial_readme_gets_partial_credit(self) -> None:
        (self.root / "README.md").write_text("# tiny\n\nShort.\n", encoding="utf-8")
        report = audit_repo(self.root)
        by_id = {c.id: c for c in report.checks}
        self.assertTrue(by_id["readme_exists"].passed)
        self.assertFalse(by_id["readme_length"].passed)
        self.assertGreater(by_id["readme_length"].points, 0)

    def test_fixes_prioritized_by_impact_per_effort(self) -> None:
        report = audit_repo(self.root)
        priorities = [c.priority for c in report.fixes]
        self.assertEqual(priorities, sorted(priorities, reverse=True))

    def test_suggestions_from_readme_and_stack(self) -> None:
        make_rich_repo(self.root)
        report = audit_repo(self.root)
        self.assertIn("python", report.detected_stack)
        self.assertIn("python", report.suggested_topics)
        self.assertLessEqual(len(report.suggested_description), 160)
        self.assertTrue(report.suggested_keywords)

    def test_missing_directory_raises(self) -> None:
        with self.assertRaises(NotADirectoryError):
            audit_repo(self.root / "does-not-exist")

    def test_grade_boundaries(self) -> None:
        self.assertEqual([grade_for(s) for s in (100, 90, 89, 80, 70, 60, 59)],
                         ["A", "A", "B", "B", "C", "D", "F"])


class ParsingTests(unittest.TestCase):
    def test_title_and_tagline_skip_badges(self) -> None:
        readme = "# my-tool\n\n[![CI](https://img.shields.io/badge/x-y-green)](u)\n\n" \
                 "Does one useful thing really well for developers.\n"
        self.assertEqual(extract_title(readme, "fallback"), "my-tool")
        self.assertTrue(extract_tagline(readme).startswith("Does one useful"))

    def test_title_fallback(self) -> None:
        self.assertEqual(extract_title("no heading here", "folder-name"), "folder-name")
        self.assertEqual(extract_tagline(""), "")

    def test_stack_detection_multiple_manifests(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "package.json").write_text("{}")
            (root / "tsconfig.json").write_text("{}")
            (root / "Dockerfile").write_text("FROM scratch\n")
            stack = detect_stack(root)
            self.assertIn("typescript", stack)
            self.assertIn("docker", stack)
            topics = suggest_topics(stack, ["cli", "agent", "unknownword"])
            self.assertIn("cli", topics)
            self.assertIn("ai-agent", topics)


class CliTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_audit_text_output_no_color_when_piped(self) -> None:
        make_rich_repo(self.root)
        code, out, _ = run_cli(["audit", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("Score:", out)
        self.assertIn("Category breakdown", out)
        self.assertNotIn("\033[", out)  # not a tty -> no ANSI codes

    def test_audit_json_output(self) -> None:
        make_rich_repo(self.root)
        code, out, _ = run_cli(["audit", str(self.root), "--json"])
        self.assertEqual(code, 0)
        data = json.loads(out)
        self.assertGreaterEqual(data["score"], 95)
        self.assertIn("checks", data)
        self.assertIn("fixes", data)
        self.assertIn("suggested_topics", data)

    def test_min_score_exit_codes_for_ci(self) -> None:
        code, _, err = run_cli(["audit", str(self.root), "--min-score", "80"])
        self.assertEqual(code, 1)
        self.assertIn("below --min-score", err)
        make_rich_repo(self.root)
        code, _, _ = run_cli(["audit", str(self.root), "--min-score", "80"])
        self.assertEqual(code, 0)

    def test_audit_bad_path_exit_2(self) -> None:
        code, _, err = run_cli(["audit", str(self.root / "nope")])
        self.assertEqual(code, 2)
        self.assertIn("Not a directory", err)

    def test_badge_markdown_contains_score(self) -> None:
        make_rich_repo(self.root)
        code, out, _ = run_cli(["badge", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("img.shields.io/badge/star--ready-", out)
        self.assertIn("%2F100", out)
        report = audit_repo(self.root)
        self.assertIn(str(report.score), badge_markdown(report))


class FixTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        (self.root / "README.md").write_text(
            "# widget-factory\n\nBuilds tiny widgets from plain text files, fast.\n",
            encoding="utf-8",
        )

    def tearDown(self) -> None:
        self.tmp.cleanup()

    def test_dry_run_writes_nothing(self) -> None:
        code, out, _ = run_cli(["fix", str(self.root), "--dry-run"])
        self.assertEqual(code, 0)
        self.assertIn("would be created", out)
        self.assertFalse((self.root / "CONTRIBUTING.md").exists())
        self.assertFalse((self.root / "LAUNCH.md").exists())

    def test_fix_creates_all_files_with_project_name(self) -> None:
        plan = apply_fixes(self.root)
        self.assertTrue(all(not item.exists for item in plan))
        for rel in ("CONTRIBUTING.md", "CODE_OF_CONDUCT.md", "LAUNCH.md",
                    ".github/ISSUE_TEMPLATE/bug_report.md",
                    ".github/ISSUE_TEMPLATE/feature_request.md",
                    ".github/pull_request_template.md"):
            self.assertTrue((self.root / rel).is_file(), rel)
        launch = (self.root / "LAUNCH.md").read_text(encoding="utf-8")
        self.assertIn("widget-factory", launch)
        self.assertIn("Builds tiny widgets", launch)
        self.assertIn("Show HN", launch)
        self.assertIn("Draft: X post", launch)
        self.assertIn("Draft: Reddit post", launch)

    def test_fix_never_overwrites(self) -> None:
        sentinel = self.root / "CONTRIBUTING.md"
        sentinel.write_text("MY OWN WORDS\n", encoding="utf-8")
        code, out, _ = run_cli(["fix", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("skip (exists)", out)
        self.assertEqual(sentinel.read_text(encoding="utf-8"), "MY OWN WORDS\n")

    def test_fix_is_idempotent_and_raises_score(self) -> None:
        before = audit_repo(self.root).score
        apply_fixes(self.root)
        after = audit_repo(self.root).score
        self.assertGreater(after, before)
        plan = plan_fixes(self.root)
        self.assertTrue(all(item.exists for item in plan))
        code, out, _ = run_cli(["fix", str(self.root)])
        self.assertEqual(code, 0)
        self.assertIn("Nothing to do", out)


class DemoFixtureTests(unittest.TestCase):
    """The demo from the README: audit a bare fixture, fix it, re-audit."""

    def test_demo_flow(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "README.md").write_text("# my-thing\n\nIt does stuff.\n")
            (root / "main.py").write_text("print('hi')\n")
            before = audit_repo(root)
            self.assertLess(before.score, 40)
            apply_fixes(root)
            after = audit_repo(root)
            self.assertGreater(after.score, before.score + 10)


if __name__ == "__main__":
    unittest.main()
