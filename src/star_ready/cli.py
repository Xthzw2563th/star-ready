"""Command-line interface: `star-ready audit|fix|badge [path]`."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .audit import AuditReport, audit_repo
from .fix import apply_fixes

_RESET = "\033[0m"
_BOLD = "\033[1m"
_GREEN = "\033[32m"
_YELLOW = "\033[33m"
_RED = "\033[31m"
_CYAN = "\033[36m"
_DIM = "\033[2m"


class _Painter:
    def __init__(self, enabled: bool) -> None:
        self.enabled = enabled

    def paint(self, text: str, *codes: str) -> str:
        if not self.enabled:
            return text
        return "".join(codes) + text + _RESET


def _score_color(score: int) -> str:
    if score >= 80:
        return _GREEN
    if score >= 60:
        return _YELLOW
    return _RED


def _bar(points: float, max_points: float, width: int = 20) -> str:
    filled = int(round(width * points / max_points)) if max_points else 0
    return "█" * filled + "░" * (width - filled)


def render_report(report: AuditReport, painter: _Painter) -> str:
    lines: list[str] = []
    color = _score_color(report.score)
    lines.append(painter.paint(f"⭐ star-ready audit — {report.title}", _BOLD))
    if report.tagline:
        lines.append(painter.paint(f"   {report.tagline}", _DIM))
    lines.append(
        "   Score: "
        + painter.paint(f"{report.score}/100  (grade {report.grade})", _BOLD, color)
        + f"   {_bar(report.score, 100)}"
    )
    lines.append("")
    lines.append(painter.paint("Category breakdown", _BOLD, _CYAN))
    for category, bucket in report.categories.items():
        pct = int(round(100 * bucket["points"] / bucket["max_points"]))
        lines.append(
            f"  {category:<18} {_bar(bucket['points'], bucket['max_points'])} "
            f"{bucket['points']:.0f}/{bucket['max_points']:.0f} ({pct}%)"
        )
    lines.append("")
    lines.append(painter.paint("Checks", _BOLD, _CYAN))
    for check in report.checks:
        mark = painter.paint("✓", _GREEN) if check.passed else painter.paint("✗", _RED)
        detail = f"  {painter.paint(check.detail, _DIM)}" if check.detail else ""
        lines.append(
            f"  {mark} {check.label} "
            f"({check.points:.0f}/{check.max_points:.0f}){detail}"
        )
    if report.fixes:
        lines.append("")
        lines.append(painter.paint("Fix these first (impact ÷ effort)", _BOLD, _CYAN))
        for i, check in enumerate(report.fixes, 1):
            lines.append(
                f"  {i}. [+{check.lost:.0f} pts · {check.effort} effort] {check.fix}"
            )
    else:
        lines.append("")
        lines.append(painter.paint("Nothing to fix — this repo is star-ready. 🚀", _GREEN))
    lines.append("")
    lines.append(painter.paint("Discoverability suggestions", _BOLD, _CYAN))
    lines.append(f"  Description: {report.suggested_description}")
    if report.suggested_topics:
        lines.append(f"  Topics:      {', '.join(report.suggested_topics)}")
    if report.suggested_keywords:
        lines.append(f"  Keywords:    {', '.join(report.suggested_keywords)}")
    return "\n".join(lines)


def badge_markdown(report: AuditReport) -> str:
    if report.score >= 90:
        color = "brightgreen"
    elif report.score >= 80:
        color = "green"
    elif report.score >= 70:
        color = "yellowgreen"
    elif report.score >= 60:
        color = "yellow"
    else:
        color = "red"
    return (
        f"[![Star-Ready Score](https://img.shields.io/badge/"
        f"star--ready-{report.score}%2F100-{color})]"
        f"(https://github.com/Xthzw2563th/star-ready)"
    )


def _add_path(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("path", nargs="?", default=".",
                        help="Path to the repo folder (default: current directory)")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="star-ready",
        description="Make any GitHub repo star-ready in 60 seconds.",
    )
    parser.add_argument("--version", action="version", version=f"star-ready {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    audit = sub.add_parser("audit", help="Score a repo's launch presentation")
    _add_path(audit)
    audit.add_argument("--json", action="store_true", help="Machine-readable JSON output")
    audit.add_argument("--min-score", type=int, default=None, metavar="N",
                       help="Exit 1 if the score is below N (for CI)")
    audit.add_argument("--no-color", action="store_true", help="Disable colored output")

    fix = sub.add_parser("fix", help="Generate missing community/launch files")
    _add_path(fix)
    fix.add_argument("--dry-run", action="store_true",
                     help="Print what would be created, write nothing")

    badge = sub.add_parser("badge", help="Print a shields.io badge with the current score")
    _add_path(badge)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    path = Path(args.path)
    try:
        if args.command == "audit":
            report = audit_repo(path)
            if args.json:
                print(json.dumps(report.to_dict(), indent=2, ensure_ascii=False))
            else:
                use_color = not args.no_color and sys.stdout.isatty()
                print(render_report(report, _Painter(use_color)))
            if args.min_score is not None and report.score < args.min_score:
                print(f"star-ready: score {report.score} is below --min-score "
                      f"{args.min_score}", file=sys.stderr)
                return 1
            return 0

        if args.command == "fix":
            plan = apply_fixes(path, dry_run=args.dry_run)
            verb = "Would create" if args.dry_run else "Created"
            created = 0
            for item in plan:
                if item.exists:
                    print(f"  skip (exists)  {item.relative_path}")
                else:
                    print(f"  {verb.lower()}  {item.relative_path}")
                    created += 1
            if created == 0:
                print("Nothing to do — all community/launch files already exist.")
            elif args.dry_run:
                print(f"{created} file(s) would be created. Re-run without --dry-run to write them.")
            else:
                print(f"{created} file(s) created. Run `star-ready audit` to see your new score.")
            return 0

        if args.command == "badge":
            print(badge_markdown(audit_repo(path)))
            return 0
    except NotADirectoryError as exc:
        print(f"star-ready: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
