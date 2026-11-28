"""Data models and JSON schemas for structured Gemini Interactions API outputs."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional

VALID_SEVERITIES = ("high", "medium", "low", "nit")
VALID_RISK_LEVELS = ("low", "medium", "high")
VALID_CATEGORIES = ("bug", "feature", "docs", "question", "chore")
VALID_PRIORITIES = ("p0", "p1", "p2", "p3")


@dataclass(frozen=True)
class ReviewFinding:
    """A single actionable finding discovered in a diff."""

    severity: str
    title: str
    recommendation: str
    file_path: Optional[str] = None

    def __post_init__(self) -> None:
        if self.severity not in VALID_SEVERITIES:
            raise ValueError(f"Invalid severity: {self.severity}")


@dataclass(frozen=True)
class DiffReview:
    """Structured code review for a git diff."""

    summary: str
    risk_level: str
    findings: List[ReviewFinding] = field(default_factory=list)
    suggested_tests: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.risk_level not in VALID_RISK_LEVELS:
            raise ValueError(f"Invalid risk_level: {self.risk_level}")

    @classmethod
    def json_schema(cls) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "summary": {
                    "type": "string",
                    "description": "Concise overview of what the diff changes.",
                },
                "risk_level": {
                    "type": "string",
                    "enum": list(VALID_RISK_LEVELS),
                    "description": "Overall risk assessment for merging this change.",
                },
                "findings": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "properties": {
                            "severity": {
                                "type": "string",
                                "enum": list(VALID_SEVERITIES),
                            },
                            "file_path": {"type": "string"},
                            "title": {"type": "string"},
                            "recommendation": {"type": "string"},
                        },
                        "required": ["severity", "title", "recommendation"],
                    },
                },
                "suggested_tests": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": ["summary", "risk_level", "findings", "suggested_tests"],
        }

    @classmethod
    def from_json(cls, raw: str) -> "DiffReview":
        data = json.loads(raw)
        findings = [ReviewFinding(**item) for item in data.get("findings", [])]
        return cls(
            summary=data["summary"],
            risk_level=data["risk_level"],
            findings=findings,
            suggested_tests=list(data.get("suggested_tests", [])),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class IssueTriage:
    """Structured triage classification for a GitHub issue."""

    category: str
    priority: str
    summary: str
    suggested_labels: List[str] = field(default_factory=list)
    next_steps: List[str] = field(default_factory=list)

    def __post_init__(self) -> None:
        if self.category not in VALID_CATEGORIES:
            raise ValueError(f"Invalid category: {self.category}")
        if self.priority not in VALID_PRIORITIES:
            raise ValueError(f"Invalid priority: {self.priority}")

    @classmethod
    def json_schema(cls) -> Dict[str, Any]:
        return {
            "type": "object",
            "properties": {
                "category": {
                    "type": "string",
                    "enum": list(VALID_CATEGORIES),
                },
                "priority": {
                    "type": "string",
                    "enum": list(VALID_PRIORITIES),
                },
                "suggested_labels": {
                    "type": "array",
                    "items": {"type": "string"},
                },
                "summary": {
                    "type": "string",
                    "description": "One-sentence summary of the issue.",
                },
                "next_steps": {
                    "type": "array",
                    "items": {"type": "string"},
                },
            },
            "required": [
                "category",
                "priority",
                "suggested_labels",
                "summary",
                "next_steps",
            ],
        }

    @classmethod
    def from_json(cls, raw: str) -> "IssueTriage":
        data = json.loads(raw)
        return cls(
            category=data["category"],
            priority=data["priority"],
            summary=data["summary"],
            suggested_labels=list(data.get("suggested_labels", [])),
            next_steps=list(data.get("next_steps", [])),
        )

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
