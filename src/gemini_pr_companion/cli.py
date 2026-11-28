"""Command-line interface for gemini-pr-companion."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Optional, Sequence

from .client import DEFAULT_MODEL, GeminiPRCompanion
from .models import DiffReview, IssueTriage


def read_git_diff(staged: bool = False, cwd: Optional[str] = None) -> str:
    """Read staged or unstaged git diff from the current repository."""
    cmd = ["git", "diff"]
    if staged:
        cmd.append("--cached")
    proc = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise RuntimeError(proc.stderr.strip() or "Failed to run git diff.")
    return proc.stdout


def format_review_markdown(review: DiffReview, interaction_id: Optional[str]) -> str:
    """Format a structured DiffReview as readable Markdown."""
    lines = [
        f"## PR Review (Risk: {review.risk_level.upper()})",
        "",
        review.summary,
    ]
    if review.findings:
        lines.extend(["", "### Findings"])
        for finding in review.findings:
            loc = f" (`{finding.file_path}`)" if finding.file_path else ""
            lines.append(
                f"- **[{finding.severity.upper()}] {finding.title}**{loc}: {finding.recommendation}"
            )
    if review.suggested_tests:
        lines.extend(["", "### Suggested Tests"])
        for test_idea in review.suggested_tests:
            lines.append(f"- {test_idea}")
    if interaction_id:
        lines.extend(["", f"_Interaction ID: `{interaction_id}`_"])
    return "\n".join(lines)


def format_triage_markdown(triage: IssueTriage, interaction_id: Optional[str]) -> str:
    """Format a structured IssueTriage as readable Markdown."""
    labels = ", ".join(triage.suggested_labels) if triage.suggested_labels else "none"
    lines = [
        f"## Issue Triage ({triage.category} | {triage.priority.upper()})",
        "",
        triage.summary,
        "",
        f"**Suggested Labels:** {labels}",
    ]
    if triage.next_steps:
        lines.extend(["", "### Next Steps"])
        for step in triage.next_steps:
            lines.append(f"- {step}")
    if interaction_id:
        lines.extend(["", f"_Interaction ID: `{interaction_id}`_"])
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gemini-pr",
        description="Review git diffs and triage issues with the Gemini Interactions API.",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"Gemini model ID (default: {DEFAULT_MODEL}).",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    review_p = sub.add_parser("review", help="Review a git diff.")
    review_p.add_argument("--staged", action="store_true", help="Inspect staged diff.")
    review_p.add_argument("--file", type=Path, help="Read diff from a file instead of git.")
    review_p.add_argument("--json", action="store_true", help="Output raw JSON.")

    triage_p = sub.add_parser("triage", help="Triage a GitHub issue.")
    triage_p.add_argument("--title", required=True, help="Issue title.")
    triage_p.add_argument("--body", default="", help="Issue body text.")
    triage_p.add_argument("--json", action="store_true", help="Output raw JSON.")

    ask_p = sub.add_parser("ask", help="Ask a follow-up question on an interaction.")
    ask_p.add_argument("--interaction-id", required=True, help="Previous interaction ID.")
    ask_p.add_argument("question", help="Follow-up question.")

    return parser


def main(
    argv: Optional[Sequence[str]] = None,
    companion: Optional[GeminiPRCompanion] = None,
) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    client = companion or GeminiPRCompanion(model=args.model)

    if args.command == "review":
        diff_text = args.file.read_text(encoding="utf-8") if args.file else read_git_diff(staged=args.staged)
        if not diff_text.strip():
            print("No diff changes found.", file=sys.stderr)
            return 1
        result = client.review_diff(diff_text)
        if args.json:
            payload = result.review.to_dict()
            payload["interaction_id"] = result.interaction_id
            print(json.dumps(payload, indent=2))
        else:
            print(format_review_markdown(result.review, result.interaction_id))
        return 0

    if args.command == "triage":
        result = client.triage_issue(args.title, args.body)
        if args.json:
            payload = result.triage.to_dict()
            payload["interaction_id"] = result.interaction_id
            print(json.dumps(payload, indent=2))
        else:
            print(format_triage_markdown(result.triage, result.interaction_id))
        return 0

    if args.command == "ask":
        result = client.follow_up(
            args.question, previous_interaction_id=args.interaction_id
        )
        print(result.text)
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
