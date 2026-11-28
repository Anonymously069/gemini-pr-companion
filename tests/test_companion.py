"""Unit tests for gemini_pr_companion (offline, mocked Gemini client)."""

from __future__ import annotations

import io
import json
import sys
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gemini_pr_companion.cli import main  # noqa: E402
from gemini_pr_companion.client import DEFAULT_MODEL, GeminiPRCompanion  # noqa: E402


class FakeInteractions:
    def __init__(self, responses: list[tuple[str, str]]) -> None:
        self._responses = list(responses)
        self.calls: list[dict] = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        interaction_id, output_text = self._responses.pop(0)
        return SimpleNamespace(id=interaction_id, output_text=output_text)


class FakeGenAIClient:
    def __init__(self, responses: list[tuple[str, str]]) -> None:
        self.interactions = FakeInteractions(responses)


class TestGeminiPRCompanion(unittest.TestCase):
    def test_review_diff_sends_structured_interactions_payload(self) -> None:
        fake_payload = json.dumps(
            {
                "summary": "Adds token validation helper.",
                "risk_level": "low",
                "findings": [
                    {
                        "severity": "medium",
                        "file_path": "auth.py",
                        "title": "Handle empty token",
                        "recommendation": "Return early when token is blank.",
                    }
                ],
                "suggested_tests": ["Test blank token input"],
            }
        )
        fake_client = FakeGenAIClient([("int_123", fake_payload)])
        companion = GeminiPRCompanion(client=fake_client)

        result = companion.review_diff("diff --git a/auth.py b/auth.py\n+def check(t): pass")

        self.assertEqual(result.interaction_id, "int_123")
        self.assertEqual(result.review.risk_level, "low")
        self.assertEqual(len(result.review.findings), 1)

        call = fake_client.interactions.calls[0]
        self.assertEqual(call["model"], DEFAULT_MODEL)
        self.assertEqual(call["response_format"]["type"], "text")
        self.assertEqual(call["response_format"]["mime_type"], "application/json")
        self.assertIn("schema", call["response_format"])
        self.assertNotIn("temperature", call)
        self.assertNotIn("top_p", call)

    def test_triage_and_follow_up_preserve_interaction_chain(self) -> None:
        triage_json = json.dumps(
            {
                "category": "bug",
                "priority": "p1",
                "suggested_labels": ["bug", "cli"],
                "summary": "CLI crashes on missing config.",
                "next_steps": ["Add fallback default config"],
            }
        )
        fake_client = FakeGenAIClient(
            [
                ("int_triage_1", triage_json),
                ("int_follow_2", "Check if the config file exists before indexing."),
            ]
        )
        companion = GeminiPRCompanion(client=fake_client)

        triage = companion.triage_issue("Crash on start", "Raises KeyError")
        self.assertEqual(triage.triage.priority, "p1")
        self.assertEqual(triage.triage.category, "bug")

        follow = companion.follow_up(
            "What check should I add?",
            previous_interaction_id=triage.interaction_id or "",
        )
        self.assertEqual(follow.interaction_id, "int_follow_2")
        self.assertIn("config", follow.text)
        follow_call = fake_client.interactions.calls[1]
        self.assertEqual(follow_call["previous_interaction_id"], "int_triage_1")
        self.assertIn("system_instruction", follow_call)

    def test_empty_inputs_raise_value_error(self) -> None:
        companion = GeminiPRCompanion(client=FakeGenAIClient([]))
        with self.assertRaises(ValueError):
            companion.review_diff("   ")
        with self.assertRaises(ValueError):
            companion.triage_issue("  ")
        with self.assertRaises(ValueError):
            companion.follow_up("hi", previous_interaction_id="")

    def test_cli_review_json_mode(self) -> None:
        fake_payload = json.dumps(
            {
                "summary": "Updates README.",
                "risk_level": "low",
                "findings": [],
                "suggested_tests": [],
            }
        )
        companion = GeminiPRCompanion(client=FakeGenAIClient([("int_cli_1", fake_payload)]))
        buf = io.StringIO()
        with patch("gemini_pr_companion.cli.read_git_diff", return_value="+hello"):
            with redirect_stdout(buf):
                code = main(["review", "--json"], companion=companion)

        self.assertEqual(code, 0)
        parsed = json.loads(buf.getvalue())
        self.assertEqual(parsed["risk_level"], "low")
        self.assertEqual(parsed["interaction_id"], "int_cli_1")


if __name__ == "__main__":
    unittest.main()
