"""LearningSession: Deep module encapsulating interactive single-tool learning workflows.

Coordinates tool selection, recipe binding, execution lifecycles, structured finding
extraction, and AI educational tutoring behind a unified seam.
"""

from __future__ import annotations

import asyncio
import json
import os
import shlex
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import (
    TYPE_CHECKING,
    Any,
    AsyncIterator,
    Callable,
    Dict,
    List,
    Optional,
    Set,
    Tuple,
    Union,
)
from uuid import UUID, uuid4

import aiosqlite
from ether import ExecutionSession, GraphStore, ToolRegistry

from cyguide.coordination.ether.discovery import (
    Preflight as PreflightVerifier,
)
from cyguide.coordination.ether.discovery import (
    PreflightIssue,
    PreflightReport,
    expand_assets,
    get_learning_recipes,
    get_tool_target_guidance,
    lookup_tool,
)
from cyguide.coordination.ether.discovery import (
    is_installed as tool_installed,
)
from cyguide.coordination.ether.execution import RunResult, run_learning
from cyguide.coordination.migrations import migrate_checkpoint_schema
from cyguide.coordination.reporter import SessionReportService
from cyguide.coordination.session import InvestigationSession
from cyguide.pedagogy.courses import CourseBook, CourseSource
from cyguide.pedagogy.explainer import ExplanationTutor

if TYPE_CHECKING:
    from ether.schemas.power import CallerIdentity

__all__ = [
    "BriefingChunkEvent",
    "BriefingCompletedEvent",
    "BriefingStartedEvent",
    "InvestigationSession",
    "LearningEvent",
    "LearningSession",
    "PreflightIssue",
    "PreflightReport",
    "PreflightRequiredEvent",
    "PreflightVerifier",
    "RecipeBinding",
    "ResolvedInvocation",
    "ScanCompletedEvent",
    "ScanOutputChunkEvent",
    "ScanStartedEvent",
    "ToolLearningContext",
    "TutorCommandResult",
    "TutorStreamChunk",
    "get_tool_target_guidance",
]


@dataclass(frozen=True)
class ResolvedInvocation:
    """Resolved command parameters and execution metadata."""

    tool_name: str
    target: str
    flags: list[str]
    cmd_str: str
    recipe_idx: Optional[int] = None


class RecipeBinding:
    """Deep module resolving tool recipes, selected flags, and target macros."""

    @staticmethod
    def resolve(
        manifest: Any,
        target: str,
        flags_used: Union[str, List[str]] = "",
        selected_flags: Optional[Set[str]] = None,
        recipe_idx: Optional[int] = None,
    ) -> ResolvedInvocation:
        """Resolve command flags, macro replacements ({url}, {target}, wordlists), and recipe binding."""
        target_val = target.strip()
        if not target_val:
            raise ValueError("Target address or host cannot be empty")

        tool_name = manifest.meta.name if manifest else "tool"
        recipes = get_learning_recipes(manifest)
        tokens = shlex.split(flags_used) if isinstance(flags_used, str) else list(flags_used)
        if not tokens and recipe_idx is not None and 0 <= recipe_idx < len(recipes):
            recipe_flags = recipes[recipe_idx].flags
            tokens = (
                shlex.split(recipe_flags) if isinstance(recipe_flags, str) else list(recipe_flags)
            )

        # Extract clean domain without scheme or port for {domain} macro
        clean_domain = target_val
        if "://" in clean_domain:
            clean_domain = clean_domain.split("://", 1)[1]
        clean_domain = clean_domain.split("/", 1)[0].split(":", 1)[0]

        # Expand inside each token so a substituted value cannot introduce new arguments.
        def expand(token: str) -> str:
            value = (
                token.replace("{url}", target_val)
                .replace("{target}", target_val)
                .replace("{domain}", clean_domain)
                .replace("{port}", "80")
                .replace("{cve_id}", "2021-41773")
            )
            return expand_assets(value)

        flags = [expand(token) for token in tokens]
        preview = [tool_name, *flags]
        if not any(
            macro in token for token in tokens for macro in ("{url}", "{target}", "{domain}")
        ):
            preview.append(target_val)

        matched_recipe_idx = recipe_idx
        if matched_recipe_idx is None:
            active_flags = selected_flags if selected_flags is not None else set(tokens)
            for idx, recipe in enumerate(recipes):
                if set(recipe.flags) == active_flags:
                    matched_recipe_idx = idx
                    break

        return ResolvedInvocation(
            tool_name=tool_name,
            target=target_val,
            flags=flags,
            cmd_str=shlex.join(preview),
            recipe_idx=matched_recipe_idx,
        )


@dataclass
class ToolLearningContext:
    """Metadata and quickstart documentation for a selected tool in Learning Mode."""

    tool_name: str
    manifest: Any
    is_installed: bool
    binary: str
    category: str
    summary: str
    description: str
    produces: List[str]
    recipes: List[Any]
    welcome_markdown: str

    @property
    def name(self) -> str:
        return self.tool_name

    @property
    def welcome_md(self) -> str:
        return self.welcome_markdown


# --- Typed Stream Events ---


@dataclass
class LearningEvent:
    """Base event emitted during a learning scan or briefing."""

    timestamp: str = field(default_factory=lambda: datetime.now().strftime("%H:%M:%S"))


@dataclass
class PreflightRequiredEvent(LearningEvent):
    """Emitted when preflight validation detects missing dependencies, variables, or warnings."""

    report: Optional[PreflightReport] = None
    verifier: Optional[PreflightVerifier] = None
    target: str = ""
    flags: str = ""
    recipe_idx: Optional[int] = None


@dataclass
class ScanStartedEvent(LearningEvent):
    run_count: int = 0
    cmd_str: str = ""
    header_text: str = ""
    timestamp: str = ""


@dataclass
class ScanOutputChunkEvent(LearningEvent):
    chunk: str = ""


@dataclass
class ScanCompletedEvent(LearningEvent):
    action_id: UUID | None = None
    findings_count: int | None = None
    duration_seconds: float = 0.0
    footer_text: str = ""


@dataclass
class BriefingStartedEvent(LearningEvent):
    placeholder: str = "*[Analyzing scan results & generating educational breakdown...]*"


@dataclass
class BriefingChunkEvent(LearningEvent):
    chunk: str = ""


@dataclass
class BriefingCompletedEvent(LearningEvent):
    full_text: str = ""


@dataclass
class TutorCommandResult:
    """Result of evaluating a tutor slash command."""

    handled: bool
    command: str = ""
    action: Optional[str] = None  # "clear", "copy", "exit", "toggle_ai", "switch_recipes"
    message: str = ""
    arg: str = ""


@dataclass
class TutorStreamChunk:
    """A streamed, paced AI tutor response chunk with accumulated state."""

    chunk: str = ""
    accumulated: str = ""
    is_fallback: bool = False
    is_error: bool = False


class LearningSession:
    """The deep module managing single-tool interactive learning investigations.

    Encapsulates tool selection, recipe binding, process execution, structured
    finding extraction, and AI educational tutoring behind a unified seam.
    """

    def __init__(
        self,
        store: GraphStore,
        registry: ToolRegistry,
        execution: ExecutionSession,
        explainer: Optional[ExplanationTutor] = None,
        session_id: Optional[UUID] = None,
        workspace_id: Optional[UUID] = None,
        caller: Optional[CallerIdentity] = None,
        course_source: CourseSource | None = None,
        course_progress_dir: str | Path | None = None,
    ):
        self.caller = caller
        self.store = store
        self.registry = registry
        self.execution = execution
        self.explainer = explainer
        self.session_id = session_id or uuid4()
        self.workspace_id = workspace_id
        self._course_source: CourseSource | None = course_source
        self._course_progress_dir: str | Path | None = course_progress_dir
        self._course_book: tuple[UUID, CourseBook] | None = None

        # Learning state
        self.active_tool: Optional[str] = None
        self.active_recipe_idx: Optional[int] = None
        self.run_count: int = 0
        self.log_buffer: List[str] = []
        self.explanation_buffer: str = ""
        self.notes: str = ""
        self.primary_target: str = ""
        self.tools_used: Set[str] = set()
        self.tool_configs: Dict[str, Dict[str, Any]] = {}
        self.ai_enabled: bool = True
        self.scan_in_progress: bool = False
        self._run_task: asyncio.Task[RunResult] | None = None
        self.preflight_verifier = PreflightVerifier(registry=self.registry)

    @property
    def has_courses(self) -> bool:
        """Whether this session has a configured curriculum source."""
        return self._course_source is not None

    async def open_courses(self) -> CourseBook:
        """Load the curriculum on demand and retain reading state for this session."""
        if self._course_source is None:
            raise RuntimeError("No course source is configured for this session.")
        session_id = self.session_id
        if self._course_book is None or self._course_book[0] != session_id:
            book = CourseBook(
                await self._course_source.load(),
                progress_dir=self._course_progress_dir,
            )
            if session_id != self.session_id:
                raise ValueError("Learning session changed during course loading")
            self._course_book = (session_id, book)
        return self._course_book[1]

    def replace_registry(self, registry: ToolRegistry) -> None:
        self.registry = registry
        self.preflight_verifier = PreflightVerifier(registry)

    def verify_preflight(
        self,
        target: str,
        flags: str = "",
        recipe_idx: Optional[int] = None,
        tool_name: Optional[str] = None,
    ) -> PreflightReport:
        """Execute preflight dependency, parameter, and asset validation."""
        active_tool = tool_name or self.active_tool or ""
        return self.preflight_verifier.verify(
            tool_name=active_tool,
            target=target,
            flags=flags,
            recipe_idx=recipe_idx if recipe_idx is not None else self.active_recipe_idx,
        )

    def apply_preflight_remedy(
        self,
        issue: PreflightIssue,
        target: str,
        flags: str = "",
    ) -> Tuple[str, str, Optional[str]]:
        """Apply an automated one-click remediation to an identified preflight issue."""
        return self.preflight_verifier.apply_remedy(issue, target=target, flags=flags)

    def _resolve_tool_context(
        self, tool_name: Optional[str] = None
    ) -> Tuple[Optional[str], Optional[Any]]:
        """Resolve tool category and adapter from registry."""
        target_name = tool_name or self.active_tool
        if not target_name or not self.registry:
            return None, None
        tool_data = lookup_tool(self.registry, target_name)
        if not tool_data:
            return None, None
        manifest = tool_data.get("manifest")
        adapter = tool_data.get("adapter")
        category = None
        if manifest and hasattr(manifest, "meta"):
            category = getattr(manifest.meta, "category", None) or (
                manifest.meta.categories[0] if getattr(manifest.meta, "categories", None) else None
            )
        return category, adapter

    def select_tool(self, tool_name: str) -> Optional[ToolLearningContext]:
        """Select a tool and return its resolved learning context."""
        self.active_tool = tool_name
        self.active_recipe_idx = None
        if not self.registry:
            return None
        tool_data = lookup_tool(self.registry, tool_name)
        if not tool_data:
            return None
        manifest = tool_data.get("manifest")

        binary = manifest.meta.binary if manifest else tool_name
        is_installed = tool_installed(self.registry, tool_name)

        summary = (
            manifest.meta.one_line_summary or "Security inspection and analysis tool."
            if manifest
            else "Security inspection and analysis tool."
        )
        description = manifest.meta.description or summary if manifest else summary
        category = "tool"
        if manifest and hasattr(manifest, "meta"):
            category = (
                getattr(manifest.meta, "category", None)
                or (
                    manifest.meta.categories[0]
                    if getattr(manifest.meta, "categories", None)
                    else None
                )
                or "tool"
            )
        produces = (
            manifest.output.get("produces", [])
            if manifest and hasattr(manifest, "output") and manifest.output
            else []
        )
        recipes = get_learning_recipes(manifest)

        name_display = manifest.meta.name.upper() if manifest else tool_name.upper()
        welcome_md = (
            f"# ◆ {name_display}\n\n"
            f"{summary}\n\n"
            "### Quick Start Guide\n"
            "1. **Choose a Workflow Recipe** from the sidebar on the left, or configure Target and Flags.\n"
            "2. Click **▶ RUN SCAN** (or press Enter) to execute the security tool.\n"
            "3. Raw output streams here in **Raw Output**, while live AI explanations stream in **✦ COPILOT** in real time.\n\n"
            "### Additional Controls\n"
            "* **`Alt+[` / `Alt+]` (or `Alt+{` / `Alt+}`)**: Shrink and expand left sidebar width smoothly.\n"
            "* **`Ctrl+Alt+[` / `Ctrl+Alt+]` (or `Ctrl+Alt+{` / `Ctrl+Alt+}`)**: Expand and shrink right AI Copilot width smoothly.\n"
            "* **AI Tutor & Slash Commands**: Ask questions in the prompt dock, or run commands:\n"
            "  - `/summary` — Summarize scan findings and risk profile\n"
            "  - `/flags` — Explain command-line flags and syntax\n"
            "  - `/recipes` — List workflow recipes with security best practices\n"
            "  - `/info` — Tool background, capabilities, and defense insights\n"
            "  - `/help` — View available tutor commands\n"
        )

        return ToolLearningContext(
            tool_name=tool_name,
            manifest=manifest,
            is_installed=is_installed,
            binary=binary,
            category=category,
            summary=summary,
            description=description,
            produces=produces,
            recipes=recipes,
            welcome_markdown=welcome_md,
        )

    def resolve_invocation(
        self,
        target: str,
        flags_used: Union[str, List[str]] = "",
        selected_flags: Optional[Set[str]] = None,
        recipe_idx: Optional[int] = None,
    ) -> ResolvedInvocation:
        """Delegate parameter resolution and macro expansion to RecipeBinding."""
        tool_data = lookup_tool(self.registry, self.active_tool) if self.active_tool else None
        if self.execution and not tool_data:
            raise ValueError(f"Tool '{self.active_tool}' is not registered.")
        manifest = tool_data.get("manifest") if tool_data else None
        return RecipeBinding.resolve(
            manifest=manifest,
            target=target,
            flags_used=flags_used,
            selected_flags=selected_flags,
            recipe_idx=recipe_idx if recipe_idx is not None else self.active_recipe_idx,
        )

    async def run_scan(
        self,
        target: str,
        flags_used: Union[str, List[str]] = "",
        selected_flags: Optional[Set[str]] = None,
        recipe_idx: Optional[int] = None,
        skip_preflight: bool = False,
        on_raw_chunk: Optional[Callable[[str], Any]] = None,
    ) -> AsyncIterator[LearningEvent]:
        if self._run_task is not None:
            raise RuntimeError("A learning run is already active.")
        flags_str = flags_used if isinstance(flags_used, str) else shlex.join(flags_used)
        if not skip_preflight:
            preflight = self.verify_preflight(
                target=target,
                flags=flags_str,
                recipe_idx=recipe_idx,
                tool_name=self.active_tool,
            )
            if not preflight.is_valid or preflight.has_warnings:
                yield PreflightRequiredEvent(
                    report=preflight,
                    verifier=self.preflight_verifier,
                    target=target,
                    flags=flags_str,
                    recipe_idx=recipe_idx,
                )
                return

        invocation = self.resolve_invocation(
            target=target,
            flags_used=flags_used,
            selected_flags=selected_flags,
            recipe_idx=recipe_idx,
        )
        self.active_recipe_idx = invocation.recipe_idx
        if target:
            self.primary_target = target
        if self.active_tool:
            self.tools_used.add(self.active_tool)
            self.tool_configs[self.active_tool] = {
                "target": target,
                "flags": flags_str,
                "recipe_idx": self.active_recipe_idx,
            }

        self.scan_in_progress = True
        self.run_count += 1
        t_start = time.time()
        timestamp = datetime.now().strftime("%H:%M:%S")

        # Format terminal prompt header: clean prompt box with colorful command on next line
        prompt_top = f"\x1b[90m┌─[\x1b[0m\x1b[1;36mrun #{self.run_count}\x1b[0m\x1b[90m]─[\x1b[0m\x1b[33m{timestamp}\x1b[0m\x1b[90m]\x1b[0m"
        prompt_cmd = f"\x1b[90m└─\x1b[0m\x1b[1;32m>\x1b[0m \x1b[1;37m{invocation.cmd_str}\x1b[0m"
        log_header = (
            f"\n\n{prompt_top}\n{prompt_cmd}\n\n"
            if self.log_buffer
            else f"{prompt_top}\n{prompt_cmd}\n\n"
        )
        self.log_buffer.append(log_header)

        output_queue: asyncio.Queue[Optional[str]] = asyncio.Queue()

        result = None
        try:
            tool = self.active_tool or invocation.tool_name
            if self.execution:
                self._run_task = asyncio.create_task(
                    run_learning(
                        self.execution,
                        session_id=self.session_id,
                        tool=tool,
                        target=invocation.target,
                        tokens=invocation.flags,
                        caller=self.caller,
                        output=output_queue,
                    )
                )
                self._run_task.add_done_callback(lambda _: output_queue.put_nowait(None))
            else:
                output_queue.put_nowait(f"Simulated execution for {tool}\n")
                output_queue.put_nowait(None)

            yield ScanStartedEvent(
                run_count=self.run_count,
                cmd_str=invocation.cmd_str,
                header_text=log_header,
                timestamp=timestamp,
            )

            while (chunk := await output_queue.get()) is not None:
                self.log_buffer.append(chunk)
                if on_raw_chunk:
                    try:
                        res = on_raw_chunk(chunk)
                        if asyncio.iscoroutine(res):
                            await res
                    except Exception:
                        pass
                yield ScanOutputChunkEvent(chunk=chunk)
            if self._run_task:
                result = await self._run_task

            elapsed = time.time() - t_start
            footer = f"\n\x1b[90m✔ Process finished in {elapsed:.1f}s\x1b[0m\n"
            self.log_buffer.append(footer)

            yield ScanCompletedEvent(
                action_id=result.action_id if result else None,
                findings_count=result.findings_count if result else None,
                duration_seconds=elapsed,
                footer_text=footer,
            )

            # AI Briefing Phase
            if self.ai_enabled and self.explainer:
                yield BriefingStartedEvent()

                try:
                    _ui_findings, structured_llm = await self.extract_structured_findings()
                except Exception:
                    structured_llm = None

                raw_output = "".join(self.log_buffer[-80:])
                briefing_buffer = ""
                active_tool_name = self.active_tool or invocation.tool_name
                tool_category, tool_adapter = self._resolve_tool_context(active_tool_name)

                async for chunk in self.explainer.generate_scan_briefing(
                    tool_name=active_tool_name,
                    cmd_str=invocation.cmd_str,
                    scan_output=raw_output,
                    structured_findings=structured_llm,
                    tool_category=tool_category,
                    tool_adapter=tool_adapter,
                ):
                    briefing_buffer += chunk
                    yield BriefingChunkEvent(chunk=chunk)

                yield BriefingCompletedEvent(full_text=briefing_buffer)

        finally:
            if self._run_task:
                if not self._run_task.done():
                    self._run_task.cancel()
                await asyncio.gather(self._run_task, return_exceptions=True)
            self.scan_in_progress = False
            self._run_task = None

    execute = run_scan

    async def stop_scan(self) -> bool:
        """Terminate active tool scan."""
        killed = False
        task = self._run_task
        if task and not task.done():
            killed = task.cancel()
            await asyncio.gather(task, return_exceptions=True)
        self.scan_in_progress = False
        stop_msg = "\n[!] Scan stopped by user.\n"
        self.log_buffer.append(stop_msg)
        return killed

    async def extract_structured_findings(
        self,
        store: Optional[GraphStore] = None,
        session_id: Optional[Any] = None,
    ) -> Tuple[str, str]:
        """Query GraphStore for session nodes and format both a UI card summary and an LLM prompt block."""
        target_store = store or self.store
        target_session_id = session_id or self.session_id
        if not target_store or not target_session_id:
            return "*No structured findings in current session yet.*", "None"
        return await SessionReportService(target_store).extract_structured_findings(
            str(target_session_id)
        )

    async def get_graph_snapshot(self, session_id: Optional[str] = None) -> Dict[str, List[Dict]]:
        """Returns all confirmed nodes and edges for the learning session."""
        target_id = session_id or (str(self.session_id) if self.session_id else None)
        if not self.store or not target_id:
            return {"nodes": [], "edges": []}
        try:
            nodes = await self.store.get_all_nodes(target_id)
            edges = await self.store.get_all_edges(target_id)
            confirmed_nodes = [n for n in nodes if n.get("status") == "confirmed"]
            return {"nodes": confirmed_nodes, "edges": edges}
        except Exception:
            return {"nodes": [], "edges": []}

    async def reset_session(self) -> None:
        """Start a fresh attempt without modifying the previous timeline."""
        from cyguide.coordination.ether.persistence import fresh_attempt

        if self._run_task is not None:
            raise RuntimeError("Stop the current run before resetting.")
        if self.store:
            self.workspace_id, self.session_id = await fresh_attempt(self.store, self.workspace_id)
        else:
            self.session_id = uuid4()
        self.log_buffer.clear()
        self.explanation_buffer = ""
        self.notes = ""
        self.primary_target = ""
        self.tools_used.clear()
        self.tool_configs.clear()
        self.run_count = 0
        self.active_recipe_idx = None
        self.scan_in_progress = False
        self._run_task = None

    async def get_notes(self, session_id: Optional[str] = None) -> str:
        """Fetch persistent notes for this learning session from SQLite."""
        target_id = session_id or (str(self.session_id) if self.session_id else None)
        if self.store and target_id:
            try:
                db_notes = await self.store.get_notes("learning", target_id)
                if db_notes:
                    self.notes = db_notes
            except Exception:
                pass
        return self.notes

    async def save_notes(self, content: str, session_id: Optional[str] = None) -> None:
        """Atomically persist learning notes into SQLite."""
        self.notes = content
        target_id = session_id or (str(self.session_id) if self.session_id else None)
        if self.store and target_id:
            try:
                await self.store.save_notes("learning", target_id, content)
            except Exception:
                pass

    async def get_database_targets(self, workspace_id: Optional[str] = None) -> List[str]:
        """Fetch all unique network targets (IPs, hostnames, domains, URLs) from the database."""
        if not self.store:
            return []

        target_ws = workspace_id or (str(self.workspace_id) if self.workspace_id else None)
        nodes = []
        if target_ws:
            nodes = await self.store.get_workspace_nodes(target_ws)
        elif self.session_id:
            nodes = await self.store.get_all_nodes(str(self.session_id))

        targets: Set[str] = set()
        for node in nodes:
            schema_type = node.get("schema_type", "")
            pik_val = node.get("pik_json", "{}")
            try:
                pik = json.loads(pik_val) if isinstance(pik_val, str) else (pik_val or {})
            except Exception:
                pik = {}
            if schema_type == "network.host" and "ip" in pik:
                targets.add(str(pik["ip"]))
            elif schema_type in ("dns.record", "domain.info"):
                for key in ("domain", "host", "name"):
                    if key in pik:
                        targets.add(str(pik[key]))
            elif schema_type == "web.endpoint" and "url" in pik:
                targets.add(str(pik["url"]))
        return sorted(list(targets))

    async def sweep_targets(
        self,
        targets: Optional[List[str]] = None,
        flags_used: Union[str, List[str]] = "",
        selected_flags: Optional[Set[str]] = None,
        recipe_idx: Optional[int] = None,
        on_raw_chunk: Optional[Callable[[str], Any]] = None,
    ) -> AsyncIterator[LearningEvent]:
        """Sweep through multiple targets sequentially using the active tool and recipe.

        If targets is None or empty, targets will be queried from the database.
        """
        resolved_targets = targets if targets is not None else await self.get_database_targets()
        for target in resolved_targets:
            async for event in self.run_scan(
                target=target,
                flags_used=flags_used,
                selected_flags=selected_flags,
                recipe_idx=recipe_idx,
                on_raw_chunk=on_raw_chunk,
            ):
                yield event

    def evaluate_slash_command(
        self, raw_input: str, active_flags_str: str = ""
    ) -> Optional[TutorCommandResult]:
        """Evaluate slash commands (/help, /model, /recipes, /summary, /flags, /ai, /clear, /bye)."""
        stripped = raw_input.strip()
        if not stripped.startswith("/"):
            return None

        parts = stripped.split(maxsplit=1)
        cmd = parts[0].lower()
        arg = parts[1].strip() if len(parts) > 1 else ""

        if cmd == "/clear":
            self.explanation_buffer = ""
            return TutorCommandResult(handled=True, command=cmd, action="clear")

        if cmd == "/copy":
            return TutorCommandResult(handled=True, command=cmd, action="copy")

        if cmd in ("/bye", "/exit", "/quit"):
            return TutorCommandResult(handled=True, command=cmd, action="exit")

        if cmd in ("/save", "/checkpoint"):
            return TutorCommandResult(handled=True, command=cmd, action="save_checkpoint")

        if cmd in ("/load", "/restore"):
            return TutorCommandResult(handled=True, command=cmd, action="load_checkpoint")

        if cmd in ("/?", "/help"):
            menu = (
                self.explainer.format_help_menu()
                if self.explainer
                else ExplanationTutor.format_help_menu()
            )
            return TutorCommandResult(handled=True, command=cmd, message=menu)

        if cmd in ("/model", "/show"):
            info = (
                self.explainer.format_model_info(self.active_tool, len(self.log_buffer))
                if self.explainer
                else f"Active Tool: {self.active_tool}"
            )
            return TutorCommandResult(handled=True, command=cmd, message=info)

        if cmd in ("/recipes", "/recipies", "/recipe"):
            tool_data = lookup_tool(self.registry, self.active_tool) if self.active_tool else None
            manifest = tool_data.get("manifest") if tool_data else None
            recipes_text = f"### ◆ Available Recipes for `{self.active_tool or 'Current Tool'}`\n\n"
            if (
                manifest
                and hasattr(manifest, "learning")
                and manifest.learning
                and manifest.learning.recipes
            ):
                for r in manifest.learning.recipes:
                    flags_disp = " ".join(r.flags) if isinstance(r.flags, list) else str(r.flags)
                    recipes_text += f"- **{r.name}** (`{flags_disp}`): {r.description}\n"
            else:
                recipes_text += "*No pre-configured workflow recipes found for this tool.*"

            return TutorCommandResult(
                handled=True,
                command=cmd,
                action="switch_recipes",
                message=recipes_text,
            )

        if cmd == "/ai":
            if arg in ("on", "enable", "1", "true"):
                self.ai_enabled = True
            elif arg in ("off", "disable", "0", "false"):
                self.ai_enabled = False
            else:
                self.ai_enabled = not self.ai_enabled

            state_desc = "enabled" if self.ai_enabled else "turned off"
            msg = f"> **[AI Tutor]** AI Explanations are now **{state_desc}**."
            return TutorCommandResult(
                handled=True,
                command=cmd,
                action="toggle_ai",
                message=msg,
                arg=state_desc,
            )

        if cmd in ("/summary", "/findings"):
            return TutorCommandResult(
                handled=False,
                command=cmd,
                message="Please provide a concise educational summary of the scan results, discovered open ports, and potential attack surface.",
            )

        if cmd == "/flags":
            flags_display = (
                f"'{active_flags_str}'" if active_flags_str else "standard default flags"
            )
            question = f"Please explain what the flags {flags_display} do for the tool '{self.active_tool}' and when a security analyst would use them."
            return TutorCommandResult(
                handled=False,
                command=cmd,
                message=question,
            )

        # Unknown command
        unknown_msg = (
            f"> [!] Unknown command: `{cmd}`. Type `/help` to see available slash commands."
        )
        return TutorCommandResult(handled=True, command=cmd, message=unknown_msg)

    def _resolve_tool_context(
        self, tool_name: Optional[str]
    ) -> Tuple[Optional[str], Optional[Any]]:
        """Resolve category and ToolAdapter instance for a tool name from the registry."""
        if not tool_name or not self.registry:
            return None, None
        try:
            tool_data = lookup_tool(self.registry, tool_name)
            if not tool_data:
                return None, None
            manifest = tool_data.get("manifest")
            adapter = tool_data.get("adapter")
            category = (
                getattr(manifest.meta, "category", None)
                if manifest and hasattr(manifest, "meta")
                else None
            )
            return (category.lower() if category else None, adapter)
        except Exception:
            return None, None

    async def query_tutor(
        self,
        question: str,
    ) -> AsyncIterator[str]:
        """Query the AI tutor with contextually enriched scanner output."""
        if not self.ai_enabled:
            return

        scan_output = "".join(self.log_buffer[-60:]) if self.log_buffer else None
        tool_tag = self.active_tool or "General Security"
        tool_category, tool_adapter = self._resolve_tool_context(self.active_tool)

        if not self.explainer:
            yield (
                f"Hello! I'm your CyGuide cybersecurity tutor. "
                f"I'm here to help you with `{tool_tag}`. "
                "You can run a scan using the controls on the left, or ask me questions about network flags, discovered services, or vulnerabilities!"
            )
            return

        async for chunk in self.explainer.explain_scan(
            question=question,
            scan_output=scan_output,
            tool_name=tool_tag,
            tool_category=tool_category,
            tool_adapter=tool_adapter,
        ):
            yield chunk

    async def stream_tutor_response(
        self,
        question: str,
        update_interval: float = 0.04,
    ) -> AsyncIterator[TutorStreamChunk]:
        """Paced stream emitting throttled educational explanations with automatic fallback synthesis."""
        if not self.ai_enabled:
            return

        accumulated = ""
        last_emit = time.time()
        tool_tag = self.active_tool or "General Security"
        tool_category, tool_adapter = self._resolve_tool_context(self.active_tool)

        if not self.explainer:
            fallback = (
                f"Hello! I'm your CyGuide cybersecurity tutor. "
                f"I'm here to help you with `{tool_tag}`. "
                "You can run a scan using the controls on the left, or ask me questions about network flags, discovered services, or vulnerabilities!"
            )
            yield TutorStreamChunk(chunk=fallback, accumulated=fallback, is_fallback=True)
            return

        scan_output = "".join(self.log_buffer[-60:]) if self.log_buffer else None
        try:
            async for chunk in self.explainer.explain_scan(
                question=question,
                scan_output=scan_output,
                tool_name=tool_tag,
                tool_category=tool_category,
                tool_adapter=tool_adapter,
            ):
                accumulated += chunk
                now = time.time()
                if now - last_emit >= update_interval:
                    yield TutorStreamChunk(chunk=chunk, accumulated=accumulated)
                    last_emit = now
                await asyncio.sleep(0)

            if not accumulated.strip():
                fallback = (
                    f"Hello! I'm your CyGuide cybersecurity tutor. "
                    f"I'm here to help you with `{tool_tag}`. "
                    "You can run a scan using the controls on the left, or ask me questions about network flags, discovered services, or vulnerabilities!"
                )
                yield TutorStreamChunk(chunk=fallback, accumulated=fallback, is_fallback=True)
            else:
                yield TutorStreamChunk(chunk="", accumulated=accumulated)
        except asyncio.CancelledError:
            raise
        except Exception as e:
            err_text = f"> [!] **Error getting explanation:** {str(e)}\n"
            yield TutorStreamChunk(
                chunk=err_text, accumulated=accumulated + err_text, is_error=True
            )

    def reload_explainer(self, explainer: Optional[ExplanationTutor] = None) -> None:
        """Update explainer subsystem reference."""
        self.explainer = explainer

    def reload_store(
        self, store: Optional[GraphStore] = None, session_id: Optional[UUID] = None
    ) -> None:
        """Update database store and session ID references."""
        self.store = store
        if session_id:
            self.session_id = session_id

    def clear_explanation(self) -> None:
        """Clear explanation buffer history."""
        self.explanation_buffer = ""

    def clear_output(self) -> None:
        """Clear log buffer history."""
        self.log_buffer.clear()

    async def save_checkpoint(
        self,
        checkpoint_path: str,
        target: str = "",
        flags: str = "",
        model_name: str = "",
        tools_used: Optional[Set[str]] = None,
        tool_configs: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Serialize complete learning session state and graph findings into a .cyglab SQLite archive.

        Guarantees:
        - Atomic file permissions: 0o600 (strictly confidential to current user).
        - Includes full command stdout buffer, AI explanation text, lab notes, target, flags, and recipe index.
        - Attached stores export a credential-redacted graph before publication.
        """
        dest_dir = os.path.dirname(os.path.abspath(checkpoint_path))
        await asyncio.to_thread(os.makedirs, dest_dir, mode=0o700, exist_ok=True)

        from tempfile import TemporaryDirectory

        from cyguide.coordination.ether.persistence import export_checkpoint

        with TemporaryDirectory(dir=dest_dir) as staging:
            archive = os.path.join(staging, "checkpoint.db")
            count = None
            if self.store:
                count = await export_checkpoint(self.store, self.session_id, archive)
            else:
                os.close(os.open(archive, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600))
            os.chmod(archive, 0o600)
            saved_at = datetime.now(timezone.utc).isoformat()
            stdout_json = json.dumps(self.log_buffer)

            active_tools = set(tools_used or self.tools_used)
            if self.active_tool:
                active_tools.add(self.active_tool)
            tools_list = sorted(list(active_tools))
            configs = dict(tool_configs or self.tool_configs)
            if self.active_tool and (target or flags):
                configs[self.active_tool] = {
                    "target": target,
                    "flags": flags,
                    "recipe_idx": self.active_recipe_idx,
                }

            async with aiosqlite.connect(archive) as db:
                await db.execute("PRAGMA trusted_schema = OFF")
                await db.execute("PRAGMA foreign_keys = ON")
                await migrate_checkpoint_schema(db)

                await db.execute(
                    """
                    INSERT OR REPLACE INTO learning_state (
                        session_id, primary_target, active_tool, tools_used, tool_configs, stdout_log, explanation_buffer, notes, model_name, saved_at, nodes_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        str(self.session_id),
                        target or "",
                        self.active_tool or "",
                        json.dumps(tools_list),
                        json.dumps(configs),
                        stdout_json,
                        self.explanation_buffer or "",
                        self.notes or "",
                        model_name or "",
                        saved_at,
                        count,
                    ),
                )
                await db.commit()

            os.replace(archive, checkpoint_path)
        return checkpoint_path

    async def load_checkpoint(self, checkpoint_path: str) -> dict:
        """Load and restore learning session state and findings from a .cyglab SQLite archive."""
        if self._run_task is not None:
            raise RuntimeError("Stop the current run before loading a checkpoint.")
        if not os.path.exists(checkpoint_path):
            raise FileNotFoundError(f"Checkpoint archive not found: {checkpoint_path}")

        async with aiosqlite.connect(checkpoint_path) as db:
            await db.execute("PRAGMA trusted_schema = OFF")
            await db.execute("PRAGMA foreign_keys = ON")
            db.row_factory = aiosqlite.Row
            cursor = await db.execute("SELECT * FROM learning_state LIMIT 1")
            row = await cursor.fetchone()
            if not row:
                raise ValueError("Corrupt checkpoint archive: missing learning_state table.")

            # Dynamically resolve columns from row keys to support universal schema variations
            col_names = [col[0] for col in cursor.description] if cursor.description else []
            row_dict = dict(zip(col_names, row, strict=False)) if row else {}

            session_id = str(row_dict.get("session_id") or "")
            primary_target = str(row_dict.get("primary_target") or row_dict.get("target") or "")
            active_tool = str(row_dict.get("active_tool") or row_dict.get("tool_name") or "")
            tools_used_raw = row_dict.get("tools_used")
            tool_configs_raw = row_dict.get("tool_configs")
            stdout_raw = row_dict.get("stdout_log")
            explanation_buffer = str(row_dict.get("explanation_buffer") or "")
            notes = str(row_dict.get("notes") or "")
            model_name = str(row_dict.get("model_name") or "")
            saved_at = str(row_dict.get("saved_at") or "")

        try:
            log_buffer = json.loads(stdout_raw) if stdout_raw else []
        except Exception:
            log_buffer = []

        try:
            tools_used = set(json.loads(tools_used_raw)) if tools_used_raw else set()
        except Exception:
            tools_used = set()
        if active_tool:
            tools_used.add(active_tool)

        try:
            tool_configs = json.loads(tool_configs_raw) if tool_configs_raw else {}
        except Exception:
            tool_configs = {}

        from cyguide.coordination.ether.persistence import import_checkpoint

        # Older exports omit the count. Only explicit NULL marks a metadata-only save.
        if self.store and row_dict.get("nodes_count", 0) is not None:
            self.session_id = await import_checkpoint(
                self.store, checkpoint_path, self.workspace_id, notes
            )
            session_id = str(self.session_id)
        elif self.store:
            await self.save_notes(notes)
            session_id = str(self.session_id)
        elif session_id:
            self.session_id = UUID(session_id)
        self.primary_target = primary_target
        self.active_tool = active_tool or self.active_tool
        self.tools_used = tools_used
        self.tool_configs = tool_configs
        current_cfg = tool_configs.get(self.active_tool, {})
        self.active_recipe_idx = current_cfg.get("recipe_idx")
        self.log_buffer = log_buffer
        self.explanation_buffer = explanation_buffer
        self.notes = notes

        return {
            "session_id": session_id,
            "primary_target": primary_target,
            "target": primary_target,
            "active_tool": self.active_tool,
            "tool_name": self.active_tool,
            "tools_used": sorted(list(self.tools_used)),
            "tool_configs": self.tool_configs,
            "flags": current_cfg.get("flags", ""),
            "recipe_idx": self.active_recipe_idx,
            "log_buffer": log_buffer,
            "explanation_buffer": explanation_buffer,
            "notes": notes,
            "model_name": model_name,
            "saved_at": saved_at,
            "checkpoint_path": checkpoint_path,
        }

    @staticmethod
    def _resolve_checkpoint_file(checkpoints_dir: str, checkpoint_path: str):
        from pathlib import Path

        base_dir = Path(checkpoints_dir).resolve()
        src = Path(checkpoint_path)
        if (
            src.parent.resolve() != base_dir
            or src.is_symlink()
            or not src.is_file()
            or src.suffix != ".cyglab"
        ):
            raise ValueError("Selected checkpoint could not be found.")
        return src

    @staticmethod
    def rename_checkpoint(checkpoints_dir: str, current_path: str, new_name: str) -> str:
        """Safely rename a .cyglab checkpoint inside ``checkpoints_dir`` without overwriting."""
        src = LearningSession._resolve_checkpoint_file(checkpoints_dir, current_path)

        raw = new_name.strip()
        if not raw:
            raise ValueError("Enter a checkpoint name.")
        if any(ch in raw for ch in ("/", "\\", "\x00")) or ".." in raw or raw.startswith("."):
            if raw.lower() == ".cyglab":
                raise ValueError("Enter a checkpoint name.")
            raise ValueError("Invalid checkpoint name.")

        stem = raw[:-7] if raw.lower().endswith(".cyglab") else raw
        if not stem:
            raise ValueError("Enter a checkpoint name.")

        dst = src.with_name(f"{stem}.cyglab")
        if dst == src:
            return str(src)

        # A check followed by os.rename can overwrite a concurrent save on POSIX.
        try:
            os.link(src, dst, follow_symlinks=False)
        except FileExistsError as err:
            raise ValueError("Checkpoint already exists.") from err
        try:
            src.unlink()
        except OSError:
            dst.unlink()
            raise
        return str(dst)

    @staticmethod
    def delete_checkpoint(checkpoints_dir: str, checkpoint_path: str) -> None:
        """Safely delete a .cyglab checkpoint inside ``checkpoints_dir``."""
        src = LearningSession._resolve_checkpoint_file(checkpoints_dir, checkpoint_path)
        try:
            src.unlink()
        except FileNotFoundError as err:
            raise ValueError("Selected checkpoint could not be found.") from err

    @staticmethod
    def list_checkpoints(checkpoints_dir: str) -> List[dict]:
        """Scan a directory for .cyglab checkpoints and return metadata sorted newest first."""
        if not os.path.isdir(checkpoints_dir):
            return []

        import sqlite3

        entries = []
        for fname in os.listdir(checkpoints_dir):
            if not fname.endswith(".cyglab"):
                continue
            fpath = os.path.join(checkpoints_dir, fname)
            try:
                st = os.stat(fpath)
                mtime = st.st_mtime
                size = st.st_size

                primary_target = ""
                active_tool = "lab"
                tools_used = []
                recipe_idx = None
                notes_preview = ""
                saved_at = ""
                nodes_count = 0
                log_count = 0

                # Quick synchronous sqlite read
                try:
                    conn = sqlite3.connect(fpath, timeout=1.0)
                    conn.execute("PRAGMA trusted_schema = OFF")
                    conn.execute("PRAGMA foreign_keys = ON")
                    conn.row_factory = sqlite3.Row
                    cursor = conn.cursor()
                    cursor.execute("SELECT * FROM learning_state LIMIT 1")
                    row = cursor.fetchone()
                    if row:
                        col_names = [c[0] for c in cursor.description] if cursor.description else []
                        row_dict = dict(zip(col_names, row, strict=False))
                        primary_target = str(
                            row_dict.get("primary_target") or row_dict.get("target") or ""
                        )
                        active_tool = str(
                            row_dict.get("active_tool") or row_dict.get("tool_name") or active_tool
                        )
                        raw_tools = row_dict.get("tools_used")
                        if raw_tools:
                            try:
                                tools_used = json.loads(raw_tools)
                            except Exception:
                                tools_used = []
                        if not tools_used and active_tool and active_tool != "lab":
                            tools_used = [active_tool]

                        raw_notes = (str(row_dict.get("notes") or "")).strip()
                        notes_preview = (
                            (raw_notes[:75] + "...") if len(raw_notes) > 75 else raw_notes
                        )
                        saved_at = str(row_dict.get("saved_at") or "")

                        flags = ""
                        raw_configs = row_dict.get("tool_configs")
                        if raw_configs:
                            try:
                                parsed_cfg = json.loads(raw_configs)
                                if active_tool and active_tool in parsed_cfg:
                                    recipe_idx = parsed_cfg[active_tool].get("recipe_idx")
                                    flags = parsed_cfg[active_tool].get("flags", "")
                            except Exception:
                                pass

                        stdout_log_val = row_dict.get("stdout_log")
                        if stdout_log_val:
                            try:
                                parsed_logs = json.loads(stdout_log_val)
                                log_count = len(parsed_logs) if isinstance(parsed_logs, list) else 0
                            except Exception:
                                log_count = 0

                        nodes_count = int(row_dict.get("nodes_count") or 0)

                    conn.close()
                except Exception:
                    pass

                entries.append(
                    {
                        "filename": fname,
                        "path": fpath,
                        "primary_target": primary_target,
                        "target": primary_target,
                        "active_tool": active_tool,
                        "tool_name": active_tool,
                        "tools_used": tools_used,
                        "recipe_idx": recipe_idx,
                        "flags": flags,
                        "nodes_count": nodes_count,
                        "log_count": log_count,
                        "notes_preview": notes_preview,
                        "saved_at": saved_at,
                        "size_bytes": size,
                        "mtime": mtime,
                    }
                )
            except OSError:
                continue

        entries.sort(key=lambda x: x["mtime"], reverse=True)
        return entries
