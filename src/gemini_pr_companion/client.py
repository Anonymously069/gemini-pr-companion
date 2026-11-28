"""Client wrapper built on the Gemini Interactions API (`google-genai`)."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Optional, Tuple, Type, TypeVar, Union

from .models import DiffReview, IssueTriage

DEFAULT_MODEL = "gemini-4-hydrogen"

REVIEW_SYSTEM_INSTRUCTION = (
    "You are a senior open-source maintainer reviewing a git diff. "
    "Focus on correctness, security, edge cases, and maintainability. "
    "Only cite files and symbols present in the provided diff."
)

TRIAGE_SYSTEM_INSTRUCTION = (
    "You are an open-source maintainer triaging incoming GitHub issues. "
    "Classify accurately, suggest concise labels, and propose actionable next steps."
)

FOLLOW_UP_SYSTEM_INSTRUCTION = (
    "You are a senior open-source maintainer answering follow-up questions "
    "about an earlier code review or issue triage."
)

TSchema = TypeVar("TSchema", DiffReview, IssueTriage)


@dataclass(frozen=True)
class ReviewResult:
    """Structured diff review paired with its server interaction ID."""

    interaction_id: Optional[str]
    review: DiffReview


@dataclass(frozen=True)
class TriageResult:
    """Structured issue triage paired with its server interaction ID."""

    interaction_id: Optional[str]
    triage: IssueTriage


@dataclass(frozen=True)
class FollowUpResult:
    """Plain-text follow-up answer paired with its server interaction ID."""

    interaction_id: Optional[str]
    text: str


class GeminiPRCompanion:
    """High-level helper around `client.interactions.create` for maintainers."""

    def __init__(
        self,
        client: Optional[Any] = None,
        model: str = DEFAULT_MODEL,
    ) -> None:
        if client is None:
            from google import genai

            client = genai.Client()
        self.client = client
        self.model = model

    def _create_structured(
        self,
        *,
        prompt: str,
        system_instruction: str,
        schema_model: Type[TSchema],
    ) -> Tuple[Optional[str], TSchema]:
        interaction = self.client.interactions.create(
            model=self.model,
            system_instruction=system_instruction,
            input=prompt,
            response_format={
                "type": "text",
                "mime_type": "application/json",
                "schema": schema_model.json_schema(),
            },
        )
        raw_text = interaction.output_text or ""
        parsed = schema_model.from_json(raw_text)
        return getattr(interaction, "id", None), parsed

    def review_diff(self, diff_text: str) -> ReviewResult:
        """Analyze a unified git diff and return structured review findings."""
        if not diff_text.strip():
            raise ValueError("Diff text must not be empty.")
        prompt = f"Review the following git diff:\n\n```diff\n{diff_text}\n```"
        interaction_id, review = self._create_structured(
            prompt=prompt,
            system_instruction=REVIEW_SYSTEM_INSTRUCTION,
            schema_model=DiffReview,
        )
        return ReviewResult(interaction_id=interaction_id, review=review)

    def triage_issue(self, title: str, body: str = "") -> TriageResult:
        """Classify a GitHub issue and recommend labels and next steps."""
        if not title.strip():
            raise ValueError("Issue title must not be empty.")
        prompt = f"Title: {title.strip()}\n\nBody:\n{body.strip() or '(no description)'}"
        interaction_id, triage = self._create_structured(
            prompt=prompt,
            system_instruction=TRIAGE_SYSTEM_INSTRUCTION,
            schema_model=IssueTriage,
        )
        return TriageResult(interaction_id=interaction_id, triage=triage)

    def follow_up(
        self,
        question: str,
        *,
        previous_interaction_id: str,
    ) -> FollowUpResult:
        """Ask a stateful follow-up question continuing an earlier interaction."""
        if not question.strip():
            raise ValueError("Question must not be empty.")
        if not previous_interaction_id.strip():
            raise ValueError("previous_interaction_id must not be empty.")

        interaction = self.client.interactions.create(
            model=self.model,
            system_instruction=FOLLOW_UP_SYSTEM_INSTRUCTION,
            input=question.strip(),
            previous_interaction_id=previous_interaction_id.strip(),
        )
        return FollowUpResult(
            interaction_id=getattr(interaction, "id", None),
            text=interaction.output_text or "",
        )
