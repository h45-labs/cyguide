"""CyGuide UI widgets."""

from cyguide.ui.widgets.markdown import (
    CYGUIDE_MARKDOWN_THEME,
    CyGuideMarkdown,
    render_markdown,
)
from cyguide.ui.widgets.power import (
    CommandPalette,
    EntityBrowser,
    JobQueue,
)
from cyguide.ui.widgets.resizer import ResizeHandle
from cyguide.ui.widgets.scratchpad import ScratchpadController, ScratchpadPane
from cyguide.ui.widgets.scrollbar import ThinScrollBarRender, setup_thin_scrollbars
from cyguide.ui.widgets.terminal_stream import TerminalStreamPane
from cyguide.ui.widgets.tutor_copilot import TutorCopilotController, TutorCopilotPane

__all__ = [
    "CYGUIDE_MARKDOWN_THEME",
    "CyGuideMarkdown",
    "render_markdown",
    "EntityBrowser",
    "JobQueue",
    "CommandPalette",
    "ResizeHandle",
    "ScratchpadController",
    "ScratchpadPane",
    "TerminalStreamPane",
    "ThinScrollBarRender",
    "TutorCopilotController",
    "TutorCopilotPane",
    "setup_thin_scrollbars",
]
