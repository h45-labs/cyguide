"""WCAG contrast and semantic token usage tests for cyguide/ui/style.css."""

import re
from pathlib import Path

import pytest
from textual.color import Color

from cyguide.ui.presentation import build_wordmark

pytestmark = pytest.mark.fast

STYLE_CSS = Path(__file__).resolve().parents[3] / "cyguide" / "ui" / "style.css"

BACKGROUND_TOKENS = ("bg-base", "bg-inset", "bg-surface", "bg-active")
FOOTER_SURFACES = ("bg-inset", "bg-surface", "bg-active", "bg-hover")
FOREGROUND_TOKENS = (
    "text-primary",
    "text-body",
    "text-secondary",
    "accent-primary",
    "accent-cyan",
    "accent-orchid",
    "semantic-green",
    "semantic-red",
    "semantic-amber",
    "semantic-gold",
)
# Keep the reference and the shipped Textual palette in sync.
_CSS = re.sub(r"/\*.*?\*/", "", STYLE_CSS.read_text(encoding="utf-8"), flags=re.DOTALL)
_DECLARATION = re.compile(r"^\$([\w-]+):\s*(#[\da-fA-F]{6});", re.MULTILINE)
_TOKENS = dict(_DECLARATION.findall(_CSS))


def _relative_luminance(color: str) -> float:
    def linearize(channel: float) -> float:
        return channel / 12.92 if channel <= 0.04045 else ((channel + 0.055) / 1.055) ** 2.4

    r, g, b = (linearize(channel / 255) for channel in Color.parse(color).rgb)
    return 0.2126 * r + 0.7152 * g + 0.0722 * b


def test_design_reference_matches_shipped_palette():
    doc = (STYLE_CSS.parents[2] / "DESIGN.md").read_text(encoding="utf-8")
    frontmatter = doc.split("---", 2)[1]
    documented = dict(re.findall(r'^  ([\w-]+): "(#[\da-fA-F]{6})"$', frontmatter, re.MULTILINE))
    assert documented == _TOKENS
    used = set(re.findall(r"\$([\w-]+)", _DECLARATION.sub("", _CSS)))
    assert not _TOKENS.keys() - used


def test_signature_uses_the_terminal_palette():
    mark = build_wordmark("  /  Settings")
    assert mark.plain == "›_ CyGuide  /  Settings"
    assert [span.style for span in mark.spans] == [
        "bold " + _TOKENS["accent-orchid"],
        "bold " + _TOKENS["text-primary"],
        _TOKENS["text-secondary"],
    ]


@pytest.mark.parametrize("surface", FOOTER_SURFACES)
def test_orchid_contrast_on_footer_surfaces(surface: str):
    lighter = _relative_luminance(_TOKENS["accent-orchid"])
    darker = _relative_luminance(_TOKENS[surface])
    assert (lighter + 0.05) / (darker + 0.05) >= 4.5


@pytest.mark.parametrize("background", BACKGROUND_TOKENS)
@pytest.mark.parametrize("foreground", (*FOREGROUND_TOKENS, "border-focus"))
def test_contrast(foreground: str, background: str):
    lighter = _relative_luminance(_TOKENS[foreground])
    darker = _relative_luminance(_TOKENS[background])
    minimum = 3.0 if foreground == "border-focus" else 4.5
    assert (lighter + 0.05) / (darker + 0.05) >= minimum
