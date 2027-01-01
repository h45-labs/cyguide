"""Unit tests for the Learning Mode Tutor transcript renderer."""

from __future__ import annotations

import re

import pytest
from rich.console import Console

from cyguide.ui.widgets.markdown import CYGUIDE_MARKDOWN_THEME, CyGuideMarkdown
from cyguide.ui.widgets.tutor_transcript import render_tutor_transcript

pytestmark = pytest.mark.fast

_ANSI_RE = re.compile(r"\x1b\[[0-9;]*m")


def _render_to_str(
    markdown: str,
    width: int = 80,
    color_system: str | None = None,
) -> str:
    console = Console(
        width=width,
        force_terminal=color_system is not None,
        color_system=color_system,
        theme=CYGUIDE_MARKDOWN_THEME,
    )
    options = console.options.update_width(width)
    segments = console.render(render_tutor_transcript(markdown), options)
    if color_system is None:
        return "".join(seg.text for seg in segments)
    return console._render_buffer(segments)


def test_empty_and_whitespace_return_empty_markdown():
    assert isinstance(render_tutor_transcript(""), CyGuideMarkdown)
    assert isinstance(render_tutor_transcript("   \n\t "), CyGuideMarkdown)


def test_standalone_markdown_and_legacy_buffer_remain_functional():
    welcome = (
        "### Lesson help\n\n"
        "Ask about this lesson or type **/** for commands.\n\n"
        "**/recipes**  Browse recipes"
    )
    renderable = render_tutor_transcript(welcome)
    assert isinstance(renderable, CyGuideMarkdown)
    rendered = _render_to_str(welcome, width=60)
    assert "Lesson help" in rendered
    assert "/recipes" in rendered


def test_question_turn_renders_opencode_learner_block_without_emoji_or_boxes():
    md = (
        "### 💬 Question · `12:34:56`\n"
        "> **What does -sV do?**\n\n"
        "It probes open ports for **service versions**."
    )
    plain = _render_to_str(md, width=60)
    assert "You" not in plain
    assert "12:34:56" not in plain
    assert "What does -sV do?" in plain
    assert "Tutor" in plain
    assert "service versions" in plain
    assert "💬" not in plain
    assert "Question ·" not in plain
    assert "`12:34:56`" not in plain
    for box_char in ("┌", "┐", "└", "┘", "╔", "╗", "╚", "╝"):
        assert box_char not in plain

    ansi = _render_to_str(md, width=60, color_system="truecolor")
    # Charcoal surface #1a1a20 -> 48;2;26;26;32, cyan cue #38bdf8 -> 38;2;56;189;248
    assert "48;2;26;26;32" in ansi
    assert "38;2;56;189;248" in ansi


def test_streamed_question_without_reply_omits_tutor_label():
    md = "### 💬 Question · `09:15:00`\n> **Explain ARP spoofing**\n\n"
    plain = _render_to_str(md, width=60)
    assert "You" not in plain
    assert "09:15:00" not in plain
    assert "Explain ARP spoofing" in plain
    assert "Tutor" not in plain


def test_multiline_user_prompt_preserves_lines_and_cue():
    md = "### 💬 Question · `10:00:01`\n> **First line\nSecond line\n\nFourth line**\n\nReply body."
    plain = _render_to_str(md, width=60)
    lines = plain.splitlines()
    cue_lines = [line for line in lines if line.startswith("▌ ")]
    assert "You" not in plain
    assert any("First line" in line for line in cue_lines)
    assert any("Second line" in line for line in cue_lines)
    assert any("Fourth line" in line for line in cue_lines)
    assert len(cue_lines) >= 6
    assert "Reply body." in plain


def test_multiline_user_prompt_with_interior_bold_and_divider():
    md = "### 💬 Question · `10:00:01`\n> **Explain **bold**\n> ***\n> and more**\n\nReply body."
    plain = _render_to_str(md, width=60)
    cue_lines = [line for line in plain.splitlines() if line.startswith("▌ ")]
    assert any("Explain **bold**" in line for line in cue_lines)
    assert any("***" in line for line in cue_lines)
    assert any("and more" in line for line in cue_lines)
    assert "You" not in plain
    assert plain.count("Tutor") == 1
    assert "Reply body." in plain


def test_literal_user_text_blocks_rich_markup_injection():
    payload = "[red]boom[/] [/] [bold]not_bold[/bold] **raw_stars**"
    md = f"### 💬 Question · `11:22:33`\n> **{payload}**\n\nSafe reply."
    plain = _render_to_str(md, width=80)
    assert "[red]boom[/]" in plain
    assert "[/]" in plain
    assert "[bold]not_bold[/bold]" in plain
    assert "**raw_stars**" in plain


def test_run_turn_strips_emoji_and_renders_command_and_briefing():
    md = "## ▶ Run #2 · `14:05:09`\n> `nmap -sV 192.168.1.10`\n\nScan discovered port `22/tcp`."
    plain = _render_to_str(md, width=60)
    assert "Run #2" in plain
    assert "14:05:09" not in plain
    assert "▶" not in plain
    assert "nmap -sV 192.168.1.10" in plain
    assert "Tutor" in plain
    assert "22/tcp" in plain


def test_fenced_code_block_with_triple_stars_does_not_split_turn():
    md = (
        "### 💬 Question · `12:00:00`\n"
        "> **Show a divider**\n\n"
        "```markdown\n"
        "***\n"
        "```\n\n"
        "Still same reply.\n\n"
        "***\n\n"
        "### 💬 Question · `12:01:00`\n"
        "> **Next question**\n\n"
        "Second reply."
    )
    plain = _render_to_str(md, width=60)
    assert sum(1 for line in plain.splitlines() if line.startswith("▌ ")) == 6
    assert plain.count("Tutor") == 2
    assert "Still same reply." in plain
    assert "Next question" in plain
    assert "Second reply." in plain


def test_readable_at_24_columns():
    md = (
        "### 💬 Question · `12:34:56`\n"
        "> **Explain https://example.com/very/long/path/to/resource and [tag] safely**\n\n"
        "Here is a concise explanation with `inline_code`.\n\n"
        "| Port | Service |\n"
        "| --- | --- |\n"
        "| 22 | ssh |\n"
    )
    ansi = _render_to_str(md, width=24, color_system="truecolor")
    plain = _ANSI_RE.sub("", ansi)
    assert "You" not in plain
    assert "12:34:56" not in plain
    assert "[tag]" in plain
    assert "ssh" in plain
    for line in plain.splitlines():
        assert len(line) <= 24


def test_tutor_copilot_controller_throttled_streaming_and_smart_autoscroll():
    from types import SimpleNamespace

    from cyguide.ui.widgets.tutor_copilot import TutorCopilotController

    updates: list[object] = []
    scroll_calls: list[bool] = []
    statuses: list[str] = []
    buffer_state = {"text": ""}
    now_clock = {"t": 100.0}

    pane = SimpleNamespace(update=lambda content: updates.append(content))
    scroll = SimpleNamespace(
        is_vertical_scroll_end=True,
        max_scroll_y=10,
        scroll_offset=SimpleNamespace(y=10),
        scroll_end=lambda animate=False: scroll_calls.append(animate),
    )
    status_label = SimpleNamespace(update=lambda text: statuses.append(text))

    ctrl = TutorCopilotController(
        get_pane=lambda: pane,
        get_scroll=lambda: scroll,
        get_status_label=lambda: status_label,
        get_buffer=lambda: buffer_state["text"],
        set_buffer=lambda val: buffer_state.__setitem__("text", val),
        throttle_seconds=0.08,
        clock=lambda: now_clock["t"],
    )

    base = ctrl.begin_run("### 💬 Question · `10:00:00`\n> **Hi**\n\n", status="Thinking…")
    assert statuses[-1] == "Thinking…"
    assert len(updates) == 1
    assert scroll_calls == [False]

    # Within 80ms window: throttled (no pane update), buffer still updated
    now_clock["t"] = 100.05
    rendered = ctrl.append_chunk("Hello", base_buffer=base, is_accumulated=True, status="Writing…")
    assert rendered is False
    assert buffer_state["text"].endswith("Hello")
    assert len(updates) == 1
    assert statuses[-1] == "Writing…"

    # Past 80ms window and user scrolled up -> renders without forcing scroll_end
    scroll.is_vertical_scroll_end = False
    scroll.scroll_offset.y = 2
    now_clock["t"] = 100.20
    rendered = ctrl.append_chunk("Hello world", base_buffer=base, is_accumulated=True)
    assert rendered is True
    assert len(updates) == 2
    assert len(scroll_calls) == 1

    # finish_stream renders final state and clears status; smart-scrolls only when near bottom
    scroll.scroll_offset.y = 9  # within 2 rows of max_scroll_y=10
    ctrl.finish_stream(status="")
    assert len(updates) == 3
    assert len(scroll_calls) == 2
    assert statuses[-1] == ""


def test_tutor_copilot_controller_placeholder_and_run_error_lifecycle():
    from types import SimpleNamespace

    from cyguide.ui.widgets.tutor_copilot import TutorCopilotController

    updates: list[object] = []
    scroll_calls: list[bool] = []
    buffer_state = {"text": ""}

    pane = SimpleNamespace(update=lambda content: updates.append(content))
    scroll = SimpleNamespace(
        is_vertical_scroll_end=True,
        max_scroll_y=0,
        scroll_offset=SimpleNamespace(y=0),
        scroll_end=lambda animate=False: scroll_calls.append(animate),
    )

    ctrl = TutorCopilotController(
        get_pane=lambda: pane,
        get_scroll=lambda: scroll,
        get_buffer=lambda: buffer_state["text"],
        set_buffer=lambda val: buffer_state.__setitem__("text", val),
    )

    ctrl.begin_run(
        "## ▶ Run #1 · `13:00:00`\n> `nmap 10.0.0.1`\n\n", placeholder="\n*[Running scan...]*"
    )
    assert len(updates) == 1
    assert "Running scan..." not in buffer_state["text"]

    ctrl.show_run_error("*Scan blocked by security policy: SCOPE_BLOCKED.*\n")
    assert "Scan blocked by security policy: SCOPE_BLOCKED." in buffer_state["text"]
    assert len(updates) == 2

    # Subsequent show_run_error is a no-op once placeholder is cleared
    ctrl.show_run_error("*Duplicate error*\n")
    assert "Duplicate error" not in buffer_state["text"]
    assert len(updates) == 2
