# Domain Knowledge: UI & Terminal Presentation (Tier 2)

## 1. Architectural Seams & Invariants
- **Unidirectional Layer DAG**: Presentation layer (`cyguide/ui/`, with pure presentation helpers in `cyguide/ui/presentation.py`) must never spawn subprocesses, query SQLite directly, perform disk I/O, or execute LLM prompt loops.
- **Screen, Style & Widget Layout**: Primary navigation screens live in `cyguide/ui/screens/home.py` (`HomeScreen`) and `cyguide/ui/screens/dashboard.py` (`DashboardScreen`); styles live in 9 `.tcss` files under `cyguide/ui/styles/`; the command palette lives in `cyguide/ui/widgets/command_palette.py`; and `ThinScrollBarRender` lives in `cyguide/ui/widgets/scrollbar.py`.
- **Pure Filesystem Metadata**: UI widgets like `PowerPrompt` resolve git branches via standard library file parsing in `get_git_branch` (`cyguide/paths.py`) reading `.git/HEAD` or worktree pointers ($< 0.1\text{ms}$), completely avoiding `subprocess.check_output` overhead and container binary requirements.
- **Clean Seam Encapsulation**: Dialogs (`ShortcutsDialog`) must never penetrate application private state (e.g. `_last_shortcuts_toggle_time`). State interactions must use explicit public methods on `CyGuideApp` (`record_shortcuts_toggle()`).
- **Facade Delegation**: UI interactions must route strictly through high-level facades: `PowerWorkspaceFacade` (`cyguide/coordination/power_facade.py`) or `LearningSession` (`cyguide/pedagogy/learning.py`).
- **Markdown Explanation Rendering**: Render streaming tutor explanations as a single `Static` container via `render_markdown()`; never mount nested per-paragraph DOM widgets ($O(1)$ widget allocation).
- **Theme Palette Consistency**: `CYGUIDE_MARKDOWN_THEME` (`cyguide/ui/widgets/markdown.py`) uses the Soft Cyan/Sky Blue & Slate palette (`#38bdf8`, `#7dd3fc`, `#cbd5e1`, `#94a3b8`), avoiding hardcoded legacy amber tokens.

## 2. Textual Lifecycles & Async Event Timing
- **Active Settle Protocol**: Never rely on static sleeps (`sleep(0.1)`) for UI state assertions in tests. Virtualized CI runners can stretch a 50ms debounce into 150ms+. Always run an active settle loop awaiting in-flight tasks (`_ws_debounce_task`, `_sess_debounce_task`) catching `asyncio.CancelledError` and verifying `sess_list.index is not None`.
- **Timer Cancellation Invariant**: Textual `Timer` instances are event-loop callbacks, not `asyncio.Task` handles. Always invoke `timer.stop()`; invoking `timer.cancel()` crashes workers with `AttributeError`.
- **Modal Event-Loop Debounce & Idempotency**:
  - Guard the first 200ms of dialog lifecycle (`(now - self._opened_at) < 0.20`) to prevent immediate dismissal on keydown.
  - Successive key repeats with $\Delta t < 100\text{ms}$ mark `_is_holding_f1 = True` and cancel pending dismissal timers.
  - `CyGuideApp.action_show_hotkeys` enforces a 250ms cooldown before allowing subsequent modal pushes.
  - Stack deduplication: check `if not any(isinstance(s, ShortcutsDialog) for s in self.app._screen_stack)` before `push_screen()`.
  - Dismissal idempotency: `safe_screen_dismiss` (`cyguide/ui/compat.py`, installed via `setup_textual_compat()` explicitly at TUI startup with no import-time execution) verifies `self is stack[-1]`, setting a `_screen_dismissed` flag and trapping `ScreenStackError`. Never bind dismissal keys directly to `app.pop_screen()`.

## 3. Terminal & Formatting Standards
- **Authentic ANSI Prompt Stream**: Emits raw 8-bit ANSI SGR sequences (`┌─[run #N]─[timestamp]` and `└─> <command>`) parsed via `rich.text.Text.from_ansi()`. Eliminates square-bracket Rich markup escaping hazards.
- **ANSI & Markdown Hygiene**: Never mix Rich BBCode markup (`[bold]`) with raw ANSI escapes (`\x1b[32m`) in the same stream, which corrupts Rich's internal parser state.
- **Adaptive Separators**: Rules and dividers must dynamically inherit from `rich.rule.Rule` or `RichHorizontalRule`. Never repeat hardcoded characters (`"═" * 80`) which break on terminal pane resize. Major session breaks use electric blue double rules (`═`); minor section dividers use subtle hairlines (`─`).
- **Operational Notices**: Wrap fallback logs in clean Markdown blockquotes: `> 💡 Notice: Local Ollama unavailable. Falling back to Cloud AI...` instead of raw bracketed logs.

## 4. Key Failure Modes & Mandated Replacements
- **Streaming Markdown Crash**: Raw token chunks directly fed to Markdown renderers crash with `NoneType` region calculation exceptions. Buffer incoming tokens with a 50ms coalesce debounce.
- **Table Event Forwarding**: Handled via `setup_textual_compat()` (`cyguide/ui/compat.py`) setting `MarkdownTableContent.ALLOW_SELECT = False`.
- **LLM Heading Normalization**: Pre-process LLM text with `re.sub(r"^\s*\*\*(#{1,6}\s+.*?)\*\*\s*$", r"\1", text, flags=re.MULTILINE)` so CommonMark detects `#` at column 0 instead of degrading to plain text.
- **Safe Callback Cancellation**: `setup_textual_compat()` (`cyguide/ui/compat.py`) patches `MessagePump._flush_next_callbacks` to safely handle `asyncio.CancelledError` during rapid widget updates and navigation.
