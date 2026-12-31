"""OpenCode-inspired transcript renderer for the Learning Mode AI Tutor pane.

Preserves underlying Markdown checkpoint strings while rendering learner prompts
as understated, literal charcoal-surface blocks with a cyan left cue, scan runs
as quiet metadata headers, and Tutor replies as flowing CyGuide Markdown.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import List, Tuple, Union

from rich.console import Console, ConsoleOptions, Group, RenderableType, RenderResult
from rich.rule import Rule as RichRule
from rich.style import Style
from rich.text import Text as RichText

from cyguide.ui.widgets.markdown import render_markdown

__all__ = ["render_tutor_transcript"]

_LEARNER_SURFACE_BG = "#1a1a20"
_LEARNER_CUE_STYLE = Style(color="#38bdf8", bgcolor=_LEARNER_SURFACE_BG, bold=True)
_LEARNER_BODY_STYLE = Style(color="#ececf0", bgcolor=_LEARNER_SURFACE_BG)
_LEARNER_PAD_STYLE = Style(bgcolor=_LEARNER_SURFACE_BG)

_RUN_LABEL_STYLE = Style(color="#7dd3fc", bold=True)
_RUN_PREFIX_STYLE = Style(color="#8e929d")
_RUN_CMD_STYLE = Style(color="#c8c9d0")
_TUTOR_LABEL_STYLE = Style(color="#8e929d", bold=True)
_TURN_DIVIDER_STYLE = "dim #222229"

_QUESTION_HEADER_RE = re.compile(r"^###\s+(?:💬\s*)?Question(?:\s*·\s*`?([^`\n]+?)`?)?\s*$")
_RUN_HEADER_RE = re.compile(r"^##\s+(?:▶\s*)?Run\s+#(\d+)(?:\s*·\s*`?([^`\n]+?)`?)?\s*$")
_FENCE_RE = re.compile(r"^\s*(```|~~~)")
_MAJOR_BREAK_RE = re.compile(r"^\s*\*{3,}\s*$")


@dataclass(frozen=True)
class _LearnerTurn:
    timestamp: str
    prompt: str
    reply_markdown: str


@dataclass(frozen=True)
class _RunTurn:
    run_number: str
    timestamp: str
    command: str
    reply_markdown: str


@dataclass(frozen=True)
class _MarkdownTurn:
    markdown: str


_TranscriptTurn = Union[_LearnerTurn, _RunTurn, _MarkdownTurn]


def _wrap_literal_text(
    raw_text: str,
    console: Console,
    width: int,
    style: Style,
) -> List[RichText]:
    """Wrap literal text safely into lines fitting within ``width`` cells."""
    safe_width = max(1, width)
    wrapped: List[RichText] = []
    source_lines = raw_text.splitlines() or [""]
    for source_line in source_lines:
        if not source_line:
            wrapped.append(RichText("", style=style))
            continue
        line_text = RichText(source_line, style=style, no_wrap=False, overflow="fold")
        pieces = line_text.wrap(console, safe_width, overflow="fold")
        wrapped.extend(pieces if pieces else [RichText("", style=style)])
    return wrapped


class _LearnerBlock:
    """Understated OpenCode-style learner block with cyan left cue and charcoal surface."""

    def __init__(self, prompt: str) -> None:
        self.prompt = prompt

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        total_width = max(4, options.max_width)
        cue = "▌ "
        right_pad = 1 if total_width > 6 else 0
        inner_width = max(1, total_width - len(cue) - right_pad)

        blank_row = RichText()
        blank_row.append(cue, style=_LEARNER_CUE_STYLE)
        blank_row.append(" " * max(0, total_width - len(cue)), style=_LEARNER_PAD_STYLE)

        yield blank_row
        for body_line in _wrap_literal_text(self.prompt, console, inner_width, _LEARNER_BODY_STYLE):
            row = RichText()
            row.append(cue, style=_LEARNER_CUE_STYLE)
            row.append_text(body_line)
            pad_len = total_width - row.cell_len
            if pad_len > 0:
                row.append(" " * pad_len, style=_LEARNER_PAD_STYLE)
            yield row
        yield blank_row.copy()


class _RunBlock:
    """Quiet, emoji-free scan run header with literal command."""

    def __init__(self, run_number: str, command: str) -> None:
        self.run_number = run_number
        self.command = command

    def __rich_console__(self, console: Console, options: ConsoleOptions) -> RenderResult:
        total_width = max(4, options.max_width)
        yield RichText(f"Run #{self.run_number}", style=_RUN_LABEL_STYLE)

        if self.command:
            prefix = "› "
            cmd_width = max(1, total_width - len(prefix))
            for idx, cmd_line in enumerate(
                _wrap_literal_text(self.command, console, cmd_width, _RUN_CMD_STYLE)
            ):
                row = RichText()
                row.append(prefix if idx == 0 else "  ", style=_RUN_PREFIX_STYLE)
                row.append_text(cmd_line)
                yield row


def _split_transcript_turns(markdown: str) -> List[str]:
    """Split transcript on major ``***`` dividers outside fenced code blocks."""
    turns: List[str] = []
    current: List[str] = []
    in_fence = False
    fence_char = ""

    for line in markdown.splitlines():
        fence_match = _FENCE_RE.match(line)
        if fence_match:
            marker = fence_match.group(1)
            if not in_fence:
                in_fence = True
                fence_char = marker[0]
            elif marker[0] == fence_char:
                in_fence = False
                fence_char = ""

        if not in_fence and _MAJOR_BREAK_RE.match(line):
            segment = "\n".join(current).strip()
            if segment:
                turns.append(segment)
            current = []
        else:
            current.append(line)

    tail = "\n".join(current).strip()
    if tail:
        turns.append(tail)
    return turns


def _extract_quoted_prompt(lines: List[str], start_idx: int) -> Tuple[str, int]:
    """Extract literal prompt text from ``> **...**`` or ``> ...`` header lines."""
    if start_idx >= len(lines):
        return "", start_idx

    first = lines[start_idx]
    if not first.lstrip().startswith(">"):
        return "", start_idx

    stripped_first = re.sub(r"^\s*>\s?", "", first, count=1)
    has_quoted_continuation = start_idx + 1 < len(lines) and lines[
        start_idx + 1
    ].lstrip().startswith(">")

    # Case 1: Single-line `> **prompt**` (only when no `>` continuation follows)
    if (
        not has_quoted_continuation
        and stripped_first.startswith("**")
        and stripped_first.endswith("**")
        and len(stripped_first) >= 4
    ):
        return stripped_first[2:-2], start_idx + 1

    # Case 2: Multiline `> **line1\n> line2**` or legacy `> **line1\nline2**`
    if stripped_first.startswith("**"):
        collected = [stripped_first[2:]]
        idx = start_idx + 1
        while idx < len(lines):
            raw_line = lines[idx]
            body_line = re.sub(r"^\s*>\s?", "", raw_line, count=1)
            next_is_quoted = idx + 1 < len(lines) and lines[idx + 1].lstrip().startswith(">")
            if body_line.endswith("**") and not next_is_quoted:
                collected.append(body_line[:-2])
                idx += 1
                break
            collected.append(body_line)
            idx += 1
        return "\n".join(collected), idx

    # Case 3: Plain blockquote lines `> line1\n> line2`
    collected = [stripped_first]
    idx = start_idx + 1
    while idx < len(lines) and lines[idx].lstrip().startswith(">"):
        body_line = re.sub(r"^\s*>\s?", "", lines[idx], count=1)
        collected.append(body_line)
        idx += 1
    cleaned = [
        line[2:-2] if (line.startswith("**") and line.endswith("**") and len(line) >= 4) else line
        for line in collected
    ]
    return "\n".join(cleaned), idx


def _extract_quoted_command(lines: List[str], start_idx: int) -> Tuple[str, int]:
    """Extract literal command text from ``> `cmd` `` or ``> cmd`` lines."""
    if start_idx >= len(lines) or not lines[start_idx].lstrip().startswith(">"):
        return "", start_idx

    collected: List[str] = []
    idx = start_idx
    while idx < len(lines) and lines[idx].lstrip().startswith(">"):
        body_line = re.sub(r"^\s*>\s?", "", lines[idx], count=1).strip()
        if body_line.startswith("`") and body_line.endswith("`") and len(body_line) >= 2:
            body_line = body_line[1:-1]
        collected.append(body_line)
        idx += 1
    return "\n".join(collected), idx


def _parse_turn(segment: str) -> _TranscriptTurn:
    """Parse a single transcript segment into a structured turn."""
    lines = segment.splitlines()
    if not lines:
        return _MarkdownTurn("")

    first_line = lines[0].strip()
    q_match = _QUESTION_HEADER_RE.match(first_line)
    if q_match:
        timestamp = q_match.group(1) or ""
        idx = 1
        while idx < len(lines) and not lines[idx].strip():
            idx += 1
        prompt, next_idx = _extract_quoted_prompt(lines, idx)
        reply = "\n".join(lines[next_idx:]).strip()
        return _LearnerTurn(timestamp=timestamp, prompt=prompt, reply_markdown=reply)

    r_match = _RUN_HEADER_RE.match(first_line)
    if r_match:
        run_number = r_match.group(1)
        timestamp = r_match.group(2) or ""
        idx = 1
        while idx < len(lines) and not lines[idx].strip():
            idx += 1
        command, next_idx = _extract_quoted_command(lines, idx)
        reply = "\n".join(lines[next_idx:]).strip()
        return _RunTurn(
            run_number=run_number,
            timestamp=timestamp,
            command=command,
            reply_markdown=reply,
        )

    return _MarkdownTurn(markdown=segment)


def render_tutor_transcript(markdown: str) -> RenderableType:
    """Render the Learning Mode Tutor transcript for ``Static#explanation_text``.

    Preserves standalone Markdown and legacy buffers while rendering learner
    questions as OpenCode-inspired charcoal-surface blocks with a cyan cue,
    plain muted timestamps, and flowing Tutor Markdown replies.
    """
    if not markdown or not markdown.strip():
        return render_markdown("")

    raw_turns = _split_transcript_turns(markdown)
    if not raw_turns:
        return render_markdown("")

    parsed_turns = [_parse_turn(turn) for turn in raw_turns]
    has_structured_turn = any(isinstance(turn, (_LearnerTurn, _RunTurn)) for turn in parsed_turns)
    if not has_structured_turn:
        return render_markdown(markdown)

    renderables: List[RenderableType] = []
    for idx, turn in enumerate(parsed_turns):
        if idx > 0:
            renderables.append(RichText(""))
            renderables.append(RichRule(style=_TURN_DIVIDER_STYLE, characters="─"))
            renderables.append(RichText(""))

        if isinstance(turn, _LearnerTurn):
            renderables.append(_LearnerBlock(prompt=turn.prompt))
            if turn.reply_markdown:
                renderables.append(RichText(""))
                renderables.append(RichText("Tutor", style=_TUTOR_LABEL_STYLE))
                renderables.append(render_markdown(turn.reply_markdown))
        elif isinstance(turn, _RunTurn):
            renderables.append(
                _RunBlock(
                    run_number=turn.run_number,
                    command=turn.command,
                )
            )
            if turn.reply_markdown:
                renderables.append(RichText(""))
                renderables.append(RichText("Tutor", style=_TUTOR_LABEL_STYLE))
                renderables.append(render_markdown(turn.reply_markdown))
        else:
            renderables.append(render_markdown(turn.markdown))

    return Group(*renderables)
