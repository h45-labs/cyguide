"""Shared form validation, inline error feedback, and credential-safe messaging."""

import re
from dataclasses import dataclass
from typing import Callable, Optional, Sequence

from textual.widget import Widget
from textual.widgets import Label

from cyguide.coordination.config_service import validate_http_url

_CREDENTIAL_PATTERNS = (
    re.compile(r"\bBearer\s+[A-Za-z0-9._\-]{8,}", re.IGNORECASE),
    re.compile(r"\b(?:sk|gsk|xai|AIza)[A-Za-z0-9_\-]{8,}"),
)


@dataclass(frozen=True)
class FieldValidationIssue:
    """Represents a single field validation error for inline display and focus."""

    field_id: str
    message: str


def sanitize_feedback_message(message: str, secrets: Sequence[str] = ()) -> str:
    """Scrub raw credentials or token-like strings from user-facing feedback."""
    cleaned = " ".join((message or "").split())
    for secret in secrets:
        token = (secret or "").strip().strip("\"'")
        if len(token) >= 4 and token in cleaned:
            cleaned = cleaned.replace(token, "[REDACTED]")
    for pattern in _CREDENTIAL_PATTERNS:
        cleaned = pattern.sub("[REDACTED]", cleaned)
    return cleaned


__all__ = ["validate_http_url"]


class FormErrorLabel(Label):
    """Inline field validation error label paired with an input control."""

    def __init__(self, field_id: str) -> None:
        super().__init__("", id=f"{field_id}_error", classes="field-error hidden", markup=False)


def clear_field_error(container: Widget, field_id: str) -> None:
    """Remove the error when the learner edits this field."""
    container.query_one(f"#{field_id}").remove_class("field-invalid")
    label = container.query_one(f"#{field_id}_error", FormErrorLabel)
    label.update("")
    label.add_class("hidden")


def focus_first_invalid(
    container: Widget,
    issues: Sequence[FieldValidationIssue],
    *,
    before_focus: Optional[Callable[[str], None]] = None,
    secrets: Sequence[str] = (),
) -> Optional[str]:
    """Render all validation issues and move keyboard focus to the first invalid field."""
    if not issues:
        return None
    first_id = issues[0].field_id
    if before_focus is not None:
        before_focus(first_id)
    for issue in issues:
        container.query_one(f"#{issue.field_id}").add_class("field-invalid")
        label = container.query_one(f"#{issue.field_id}_error", FormErrorLabel)
        label.update(f"▲ {sanitize_feedback_message(issue.message, secrets)}")
        label.remove_class("hidden")
    container.query_one(f"#{first_id}").focus()
    return first_id
