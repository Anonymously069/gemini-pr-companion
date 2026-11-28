# gemini-pr-companion

An open-source CLI and Python library powered by the **Gemini Interactions API** (`google-genai`) that reviews git diffs, triages GitHub issues with structured JSON output, and supports stateful follow-up questions.

## Features

- **Structured PR & Diff Reviews**: Analyze staged or unstaged `git diff` output and return risk levels, actionable findings, and suggested tests using `gemini-4-hydrogen` and `response_format` JSON schemas.
- **Automated Issue Triaging**: Classify incoming GitHub issues by category, priority, suggested labels, and clarifying questions.
- **Stateful Follow-Ups**: Ask follow-up questions about any review or triage using `previous_interaction_id` without re-sending the full diff.

## Installation

```bash
pip install -e .
```

Set your Gemini API key from [Google AI Studio](https://aistudio.google.com/apikey):

```bash
export GEMINI_API_KEY="your-api-key"
```

## CLI Usage

Review unstaged changes in your repository:

```bash
gemini-pr review
```

Review staged changes and print structured JSON:

```bash
gemini-pr review --staged --json
```

Triage a GitHub issue from text or stdin:

```bash
gemini-pr triage --title "Crash on empty config" --body "Running CLI without config raises KeyError."
```

Ask a follow-up question referencing a previous interaction ID:

```bash
gemini-pr ask --interaction-id "<id>" "Show a unit test for the highest-risk finding."
```

## Python Usage

```python
from gemini_pr_companion import GeminiPRCompanion

companion = GeminiPRCompanion()
result = companion.review_diff("diff --git a/app.py b/app.py\n+print('hello')")
print(result.interaction_id)
print(result.review.summary)

follow_up = companion.follow_up(
    "What edge case could break this?",
    previous_interaction_id=result.interaction_id,
)
print(follow_up.text)
```

## Running Tests

```bash
python3 -m unittest discover -s tests -v
```

## License

MIT
