"""Main CyGuide TUI Application."""

import asyncio
import json
import os
from typing import TYPE_CHECKING, Any, Dict, Optional

from textual import work
from textual.app import App, SystemCommand
from textual.binding import Binding
from textual.command import SearchIcon

from cyguide.common.preferences import PreferencesStore
from cyguide.coordination.config_service import ConfigService
from cyguide.coordination.ether.discovery import load_registry
from cyguide.coordination.runtime import RuntimeCoordinator
from cyguide.paths import (
    get_default_checkpoints_dir,
    get_default_data_dir,
    get_default_db_path,
    get_default_exports_dir,
    get_default_reports_dir,
    get_default_scratchpad_path,
    get_default_settings_path,
)
from cyguide.ui.styles import STYLESHEET_PATHS
from cyguide.ui.widgets.command_palette import (
    CyGuideCommandInput as CyGuideCommandInput,
)
from cyguide.ui.widgets.command_palette import (
    CyGuideCommandPalette as CyGuideCommandPalette,
)
from cyguide.ui.widgets.command_palette import (
    CyGuideSystemCommandsProvider as CyGuideSystemCommandsProvider,
)
from cyguide.ui.widgets.command_palette import (
    ToolHealthChanged as ToolHealthChanged,
)

if TYPE_CHECKING:
    from cyguide.coordination.dashboard import HomeItem
    from cyguide.pedagogy.courses import CourseSource
    from cyguide.pedagogy.study import StudyCard


# Replace default emoji search icon with clean terminal glyph
SearchIcon.icon = "›"

# Ensure thin, uniform scrollbars and resilience hardening across all screens and widgets
from cyguide.ui.compat import setup_textual_compat, setup_thin_scrollbars

setup_thin_scrollbars()
setup_textual_compat()


def _load_dashboard() -> Any:
    from cyguide.ui.screens.dashboard import DashboardScreen

    return DashboardScreen()


def _load_tool_browser() -> Any:
    from cyguide.ui.screens.tool_browser import ToolBrowserScreen

    return ToolBrowserScreen()


def _load_learning_mode() -> Any:
    from cyguide.ui.screens.learning import LearningModeScreen

    return LearningModeScreen()


def _load_power_mode() -> Any:
    from cyguide.ui.screens.power import PowerModeScreen

    return PowerModeScreen()


def _load_config_modal() -> Any:
    from cyguide.ui.screens.config_modal import ConfigModal

    return ConfigModal()


def _load_home() -> Any:
    from cyguide.ui.screens.home import HomeScreen

    return HomeScreen()


DEFAULT_TOOL_HEALTH_INTERVAL: float = 2.0
DEFAULT_HOME_POLL_INTERVAL: float = 5.0
DEFAULT_CAPTURE_SHELL_ENV: bool = True
_UNSET = object()


class CyGuideApp(App):
    """The central orchestrator for the CyGuide TUI."""

    CSS_PATH = STYLESHEET_PATHS
    TITLE = "CyGuide"
    COMMANDS = {CyGuideSystemCommandsProvider}
    ToolHealthChanged = ToolHealthChanged

    BINDINGS = [
        Binding("ctrl+p", "command_palette", "Palette", show=False),
        Binding(
            "ctrl+/,ctrl+slash,ctrl+underscore",
            "dismiss_notification",
            "Dismiss Notification",
            show=False,
        ),
    ]

    # Register screens so they can be switched by name.
    # Non-initial screens and dashboard are loaded on demand.
    SCREENS = {
        "home": _load_home,
        "dashboard": _load_dashboard,
        "tool_browser": _load_tool_browser,
        "learning_mode": _load_learning_mode,
        "power_mode": _load_power_mode,
        "config_modal": _load_config_modal,
    }

    _disable_tooltips: bool = True
    DEFAULT_TOOL_HEALTH_INTERVAL: Optional[float] = DEFAULT_TOOL_HEALTH_INTERVAL
    DEFAULT_HOME_POLL_INTERVAL: Optional[float] = DEFAULT_HOME_POLL_INTERVAL
    DEFAULT_CAPTURE_SHELL_ENV: bool = DEFAULT_CAPTURE_SHELL_ENV

    def __init__(
        self,
        db_path: Optional[str] = None,
        data_dir: Optional[str] = None,
        use_ollama: bool = False,
        ollama_model: str = "gemma",
        tools_dir: Optional[str] = None,
        course_source: "CourseSource | None" = None,
        chooser_enabled: bool = False,
        study_cards: "dict[str, tuple[StudyCard, ...]] | None" = None,
        tool_health_interval: Any = _UNSET,
        home_poll_interval: Any = _UNSET,
        capture_shell_env: Any = _UNSET,
        **kwargs,
    ):
        super().__init__(**kwargs)
        self._disable_tooltips = True
        self.tool_health_interval: Optional[float] = (
            self.DEFAULT_TOOL_HEALTH_INTERVAL
            if tool_health_interval is _UNSET
            else tool_health_interval
        )
        self.home_poll_interval: Optional[float] = (
            self.DEFAULT_HOME_POLL_INTERVAL if home_poll_interval is _UNSET else home_poll_interval
        )
        self.capture_shell_env: bool = (
            self.DEFAULT_CAPTURE_SHELL_ENV
            if capture_shell_env is _UNSET
            else bool(capture_shell_env)
        )
        self._tool_health_timer: Any = None
        self.data_dir = data_dir or get_default_data_dir()
        self.db_path = db_path or get_default_db_path(self.data_dir)
        self.use_ollama = use_ollama
        self.ollama_model = ollama_model
        self.tools_dir = tools_dir
        self._course_source = course_source
        self.study_cards = study_cards or {}
        self.chooser_enabled = chooser_enabled
        self.selected_session_id: Optional[str] = None
        self.selected_workspace_id: Optional[str] = None

        from cyguide.ui.widgets.markdown import CYGUIDE_MARKDOWN_THEME

        self.console.push_theme(CYGUIDE_MARKDOWN_THEME)
        self._home_refresh_needed: bool = False
        self.navigating_sub_palette: bool = False
        self.last_palette_highlight: Optional[Any] = None
        self._last_f1_time: float = 0.0
        self._last_shortcuts_toggle_time: float = 0.0

        # Ensure the directory for the database exists
        if self.db_path != ":memory:":
            db_dir = os.path.dirname(os.path.abspath(self.db_path))
            os.makedirs(db_dir, exist_ok=True)

        # Persistent preferences store deep module
        self.preferences = PreferencesStore(data_dir=self.data_dir, db_path=self.db_path)
        self.config_service = ConfigService(self.preferences, data_dir=self.data_dir)
        self.settings: Dict[str, Any] = self.preferences.all()
        self.animations_enabled: bool = self.settings.get("animations_enabled", False)

        # Apply saved settings when not explicitly overridden by non-default CLI arguments
        if "use_ollama" in self.settings and not use_ollama:
            self.use_ollama = self.settings["use_ollama"]
        if "ollama_model" in self.settings and ollama_model == "gemma":
            self.ollama_model = self.settings["ollama_model"]
        if "tools_dir" in self.settings and tools_dir is None:
            self.tools_dir = self.settings["tools_dir"]
        if "db_path" in self.settings and db_path is None:
            self.db_path = self.settings["db_path"]
            if self.db_path != ":memory:":
                db_dir = os.path.dirname(os.path.abspath(self.db_path))
                if db_dir:
                    os.makedirs(db_dir, exist_ok=True)
        self.exports_dir: Optional[str] = kwargs.get("exports_dir")
        if "exports_dir" in self.settings and self.exports_dir is None:
            self.exports_dir = self.settings["exports_dir"]
        self.reports_dir: Optional[str] = kwargs.get("reports_dir")
        if "reports_dir" in self.settings and self.reports_dir is None:
            self.reports_dir = self.settings["reports_dir"]

        # Multi-key profiles and active key configuration
        self.use_cloud_api: bool = self.settings.get("use_cloud_api", True)
        self.cloud_keys, self.active_key_id = self.config_service.load_cloud_key_state()

        self.runtime = RuntimeCoordinator(
            data_dir=self.data_dir,
            db_path=self.db_path,
            tools_dir=self.tools_dir,
            use_ollama=self.use_ollama,
            ollama_model=self.ollama_model,
            use_cloud_api=self.use_cloud_api,
            cloud_keys=self.cloud_keys,
            active_key_id=self.active_key_id,
            course_source=self._course_source,
            capture_shell_env=self.capture_shell_env,
            on_health_changed=self._broadcast_tool_health_changed,
            registry_loader=lambda tools_dir: load_registry(tools_dir),
        )

    @property
    def store(self) -> Any:
        return self.runtime.store

    @store.setter
    def store(self, value: Any) -> None:
        self.runtime.store = value

    @property
    def registry(self) -> Any:
        return self.runtime.registry

    @registry.setter
    def registry(self, value: Any) -> None:
        self.runtime.registry = value

    @property
    def explainer(self) -> Any:
        return self.runtime.explainer

    @explainer.setter
    def explainer(self, value: Any) -> None:
        self.runtime.explainer = value

    @property
    def _cached_tool_health(self) -> Dict[str, Dict[str, Any]]:
        return self.runtime.cached_tool_health

    @_cached_tool_health.setter
    def _cached_tool_health(self, value: Dict[str, Dict[str, Any]]) -> None:
        self.runtime.cached_tool_health = value

    @property
    def user_env(self) -> Dict[str, str]:
        return self.runtime.user_env

    @user_env.setter
    def user_env(self, value: Dict[str, str]) -> None:
        self.runtime.user_env = value

    @property
    def user_shell(self) -> str:
        return self.runtime.user_shell

    @user_shell.setter
    def user_shell(self, value: str) -> None:
        self.runtime.user_shell = value

    def get_active_cloud_key(self) -> Optional[Dict[str, Any]]:
        """Return the active cloud key profile dictionary."""
        if not hasattr(self, "cloud_keys") or not self.cloud_keys:
            return None
        for k in self.cloud_keys:
            if k.get("id") == self.active_key_id:
                return k
        return self.cloud_keys[0]

    def action_switch_active_key(self, key_id: str) -> None:
        """Switch the active cloud API key and reload the explanation engine."""
        if not hasattr(self, "cloud_keys") or not self.cloud_keys:
            return
        target = self.config_service.switch_active_key(key_id, cloud_keys=self.cloud_keys)
        if target is None:
            return
        self.active_key_id = key_id
        self.settings = self.preferences.all()
        target_name = target.get("name") or target.get("provider") or key_id
        if hasattr(self, "explainer_backend") and hasattr(self.explainer_backend, "set_active_key"):
            self.explainer_backend.set_active_key(self.active_key_id)
        else:
            self.reload_explainer()
        self.notify(f"Switched active AI key to: {target_name}", title="AI Key Switcher")

    def _get_settings_path(self) -> Optional[str]:
        if self.db_path == ":memory:":
            return None
        if hasattr(self, "data_dir") and self.data_dir:
            default_db = get_default_db_path(self.data_dir)
            if os.path.abspath(self.db_path) == os.path.abspath(default_db):
                return get_default_settings_path(self.data_dir)
        base_dir = os.path.dirname(os.path.abspath(self.db_path))
        os.makedirs(base_dir, exist_ok=True)
        return os.path.join(base_dir, "settings.json")

    def get_scratchpad_path(self) -> str:
        """Return the path to the operator note-taking scratchpad file."""
        if self.db_path == ":memory:":
            return ":memory:"
        if hasattr(self, "data_dir") and self.data_dir:
            default_db = get_default_db_path(self.data_dir)
            if os.path.abspath(self.db_path) == os.path.abspath(default_db):
                return get_default_scratchpad_path(self.data_dir)
        base_dir = os.path.dirname(os.path.abspath(self.db_path))
        return os.path.join(base_dir, "scratchpad.md")

    def get_exports_dir(self) -> str:
        """Return the directory path for exported database archives."""
        if getattr(self, "exports_dir", None):
            os.makedirs(self.exports_dir, mode=0o700, exist_ok=True)
            return self.exports_dir
        if getattr(self, "db_path", None) == ":memory:":
            return get_default_exports_dir(getattr(self, "data_dir", None))
        if hasattr(self, "data_dir") and self.data_dir:
            default_db = get_default_db_path(self.data_dir)
            if os.path.abspath(self.db_path) == os.path.abspath(default_db):
                return get_default_exports_dir(self.data_dir)
        base_dir = os.path.dirname(os.path.abspath(self.db_path))
        exports_dir = os.path.join(base_dir, "exports")
        os.makedirs(exports_dir, mode=0o700, exist_ok=True)
        return exports_dir

    def get_reports_dir(self) -> str:
        """Return the directory path for exported markdown reports."""
        if getattr(self, "reports_dir", None):
            os.makedirs(self.reports_dir, mode=0o700, exist_ok=True)
            return self.reports_dir
        if getattr(self, "db_path", None) == ":memory:":
            return get_default_reports_dir(getattr(self, "data_dir", None))
        if hasattr(self, "data_dir") and self.data_dir:
            default_db = get_default_db_path(self.data_dir)
            if os.path.abspath(self.db_path) == os.path.abspath(default_db):
                return get_default_reports_dir(self.data_dir)
        base_dir = os.path.dirname(os.path.abspath(self.db_path))
        reports_dir = os.path.join(base_dir, "reports")
        os.makedirs(reports_dir, mode=0o700, exist_ok=True)
        return reports_dir

    def get_checkpoints_dir(self) -> str:
        """Return the directory path for learning mode lab checkpoints."""
        if getattr(self, "checkpoints_dir", None):
            os.makedirs(self.checkpoints_dir, mode=0o700, exist_ok=True)
            return self.checkpoints_dir
        if getattr(self, "db_path", None) == ":memory:":
            return get_default_checkpoints_dir(getattr(self, "data_dir", None))
        if hasattr(self, "data_dir") and self.data_dir:
            default_db = get_default_db_path(self.data_dir)
            if os.path.abspath(self.db_path) == os.path.abspath(default_db):
                return get_default_checkpoints_dir(self.data_dir)
        base_dir = os.path.dirname(os.path.abspath(self.db_path))
        checkpoints_dir = os.path.join(base_dir, "checkpoints")
        os.makedirs(checkpoints_dir, mode=0o700, exist_ok=True)
        return checkpoints_dir

    def _load_settings(self) -> Dict[str, Any]:
        path = self._get_settings_path()
        if path and os.path.exists(path):
            try:
                with open(path, "r", encoding="utf-8") as f:
                    return json.load(f)
            except Exception:
                return {}
        return {}

    def save_settings(self, updates: Dict[str, Any], immediate: bool = False) -> None:
        """Persist application settings updates with optional trailing write-behind debounce."""
        if hasattr(self, "preferences"):
            self.preferences.update_cache(updates)
            self.settings = self.preferences.all()
        else:
            if not hasattr(self, "settings") or self.settings is None:
                self.settings = {}
            self.settings.update(updates)

        if immediate or not getattr(self, "is_running", False):
            self.flush_settings()
        else:
            if hasattr(self, "_settings_save_handle") and self._settings_save_handle is not None:
                try:
                    self._settings_save_handle.cancel()
                except Exception:
                    pass
                self._settings_save_handle = None
            try:
                loop = asyncio.get_running_loop()
                self._settings_save_handle = loop.call_later(0.4, self.flush_settings)
            except Exception:
                self.flush_settings()

    def flush_settings(self) -> None:
        """Flush debounced settings cache to disk."""
        if hasattr(self, "_settings_save_handle") and self._settings_save_handle is not None:
            try:
                self._settings_save_handle.cancel()
            except Exception:
                pass
            self._settings_save_handle = None

        if hasattr(self, "preferences"):
            self.preferences.flush()

    def detect_user_shell(self) -> str:
        """Find the user's default shell."""
        return self.runtime.detect_user_shell()

    def get_shell_environment(self, *, force_subshell: bool = False) -> Dict[str, str]:
        """Capture the full shell environment."""
        self.runtime.capture_shell_env = self.capture_shell_env
        return self.runtime.get_shell_environment(force_subshell=force_subshell)

    @work(exclusive=True, group="shell_env")
    async def _async_load_shell_env(self) -> None:
        """Capture the full login shell environment in the background without blocking startup."""
        try:
            env = await asyncio.to_thread(self.get_shell_environment)
            if env:
                self.user_env = env
                if hasattr(self, "power_facade") and self.power_facade:
                    self.power_facade.user_env = env
        except Exception:
            pass

    def _broadcast_tool_health_changed(self, new_health: Dict[str, Dict[str, Any]]) -> None:
        msg = ToolHealthChanged(new_health)
        for s in list(getattr(self, "screen_stack", [])):
            try:
                s.post_message(msg)
            except Exception:
                pass

    def check_and_update_tool_health(self) -> Dict[str, Dict[str, Any]]:
        """Check current tool health against registered tools, update cache, and broadcast changes if any."""
        return self.runtime.check_and_update_tool_health()

    def _async_refresh_tool_health_cache(self) -> None:
        """Cache tool health diagnostics and broadcast any state changes."""
        self.check_and_update_tool_health()

    async def on_mount(self) -> None:
        """Initialize the core components and open the requested start screen."""
        self.learning_mode_tool = "nmap"  # Default
        await self.runtime.initialize(settings=self.settings)
        if self.capture_shell_env:
            self._async_load_shell_env()

        if self.tool_health_interval is not None and self.tool_health_interval > 0:
            self._tool_health_timer = self.set_interval(
                self.tool_health_interval,
                self.check_and_update_tool_health,
                name="tool_health_watcher",
            )

        self.learning_ws_id = self.runtime.learning_ws_id
        self.learning_session_id = self.runtime.learning_session_id
        self.explainer_backend = self.runtime.explainer
        self.local_caller = self.runtime.local_caller
        self.power_facade = self.runtime.power_facade
        self.executor = self.power_facade.executor if self.power_facade else None
        self.workspace_repo = self.power_facade.workspaces if self.power_facade else None
        self.workspaces = self.workspace_repo
        self.learning_session = self.runtime.learning_session

        # 2. Setup UI
        self._configure_dashboard()
        self.push_screen("home" if self.chooser_enabled else "dashboard")
        from cyguide.common.logging import record_breadcrumb

        record_breadcrumb(
            "workbench",
            "Workbench UI mounted and ready",
            db=str(self.db_path),
            tools_checked=len(getattr(self, "_cached_tool_health", {}) or {}),
        )
        if not self.animations_enabled:
            self.add_class("no-animations")
            self.animation_level = "none"

        # Request thin blinking underline cursor from terminal emulator
        import sys

        if sys.stdout.isatty():
            try:
                sys.stdout.write("\x1b[3 q")
                sys.stdout.flush()
            except Exception:
                pass

    def push_screen(self, screen: Any, callback: Any = None) -> Any:
        from cyguide.common.logging import record_breadcrumb

        screen_name = screen if isinstance(screen, str) else screen.__class__.__name__
        record_breadcrumb("navigation", f"Pushing screen: {screen_name}")
        return super().push_screen(screen, callback=callback)

    def _configure_dashboard(self) -> None:
        from cyguide.coordination.dashboard import DashboardService

        self.dashboard_service = DashboardService(
            self.registry,
            self.workspaces,
            lambda: self.settings,
            self.save_settings,
            progress_dir=None if self.db_path == ":memory:" else self.data_dir,
        )
        if self.chooser_enabled:
            self.power_facade.on_job_status_change(self._home_job_changed)

    def _home_job_changed(self, job: Any) -> None:
        home = self.get_screen("home")
        if self.screen is home:
            home.call_later(home.update_running_indicator)

    async def resume_home_item(self, item: "HomeItem", *, jobs: bool = False) -> bool:
        service = self.dashboard_service
        resolved = await service.resolve(item)
        if (
            not resolved
            or service is not self.dashboard_service
            or self.screen is not self.get_screen("home")
        ):
            return False
        if item.kind == "Learn":
            self.learning_mode_tool = resolved
            self.switch_screen("learning_mode")
        else:
            self.selected_workspace_id = resolved
            self.selected_session_id = item.key
            self.get_screen("power_mode").focus_jobs_on_resume = jobs
            self.switch_screen("power_mode")
        return True

    def open_recipe_category(self, category: str) -> None:
        browser = self.get_screen("tool_browser")
        browser.initial_category = category
        self.switch_screen("tool_browser")

    def switch_screen(self, screen: Any) -> Any:
        from cyguide.common.logging import record_breadcrumb

        screen_name = screen if isinstance(screen, str) else screen.__class__.__name__
        record_breadcrumb("navigation", f"Switching screen: {screen_name}")
        result = super().switch_screen(screen)
        if self.chooser_enabled:
            if screen == "learning_mode" and self.learning_mode_tool:
                self.dashboard_service.record("Learn", self.learning_mode_tool)
            elif screen == "power_mode" and self.selected_session_id:
                self.dashboard_service.record("Practice", self.selected_session_id)
        return result

    def reload_explainer(self) -> None:
        """Setup or reload explanation backend based on current settings and environment."""
        self.explainer_backend = self.runtime.reload_explainer(
            settings=self.settings,
            use_ollama=self.use_ollama,
            ollama_model=self.ollama_model,
            use_cloud_api=getattr(self, "use_cloud_api", True),
            cloud_keys=getattr(self, "cloud_keys", None),
            active_key_id=getattr(self, "active_key_id", None),
        )

    def reload_registry(self) -> None:
        """Reload the tool registry if tools_dir changed."""
        self.runtime.reload_registry(tools_dir=self.tools_dir)
        if hasattr(self, "power_facade") and self.power_facade is not None:
            self._configure_dashboard()

    async def on_unmount(self) -> None:
        """Cleanup resources before exit."""
        if hasattr(self, "_tool_health_timer") and self._tool_health_timer is not None:
            try:
                self._tool_health_timer.stop()
            except Exception:
                pass
            self._tool_health_timer = None
        try:
            self.workers.cancel_group("shell_env")
        except Exception:
            pass
        self.flush_settings()
        await self.runtime.shutdown()

    def action_toggle_animations(self) -> None:
        """Toggle UI animations on or off via the command palette."""
        self.animations_enabled = not self.animations_enabled
        self.animation_level = "full" if self.animations_enabled else "none"
        self.save_settings({"animations_enabled": self.animations_enabled}, immediate=True)
        try:
            curr_screen = self.screen
        except Exception:
            curr_screen = None

        if self.animations_enabled:
            self.remove_class("no-animations")
            if curr_screen:
                curr_screen.remove_class("no-animations")
            self.notify("Animations Enabled")
        else:
            self.add_class("no-animations")
            if curr_screen:
                curr_screen.add_class("no-animations")
            self.notify("Animations Disabled")

    def action_command_palette(self, preserve_highlight: bool = False) -> None:
        """Show the custom CyGuide command palette with left/right arrow sub-menu navigation."""
        self.check_and_update_tool_health()
        self.navigating_sub_palette = False
        if not preserve_highlight:
            self.last_palette_highlight = None
        if self.use_command_palette and not CyGuideCommandPalette.is_open(self):
            self.push_screen(CyGuideCommandPalette(id="--command-palette"))

    def action_show_tool_health(self) -> None:
        """Open the Tool Health & System Status modal."""
        from cyguide.ui.screens.tool_health_modal import ToolHealthModal

        self.last_palette_highlight = None
        self.navigating_sub_palette = False
        self.push_screen(ToolHealthModal())

    def action_show_config(self, focus_target: Optional[str] = None) -> None:
        """Open the Configuration modal dialog."""
        from cyguide.ui.screens.config_modal import ConfigModal

        self.last_palette_highlight = None
        self.navigating_sub_palette = False
        self.push_screen(ConfigModal(focus_target=focus_target))

    async def switch_database(self, new_db_path: str) -> None:
        """Safely switch to a new database file, migrating schemas and rebinding engines."""
        switched = await self.runtime.switch_database(
            new_db_path,
            on_before_swap=lambda old_power: old_power.remove_job_status_change(
                self._home_job_changed
            ),
        )
        if not switched:
            return

        self.db_path = self.runtime.db_path
        self.learning_ws_id = self.runtime.learning_ws_id
        self.learning_session_id = self.runtime.learning_session_id
        self.learning_session = self.runtime.learning_session
        self.power_facade = self.runtime.power_facade
        self.executor = self.power_facade.executor if self.power_facade else None
        self.workspace_repo = self.workspaces = (
            self.power_facade.workspaces if self.power_facade else None
        )
        self._configure_dashboard()
        self.selected_session_id = self.selected_workspace_id = None
        self.save_settings({"db_path": new_db_path})
        self.mark_home_refresh_needed()

    def action_toggle_ollama(self) -> None:
        """Toggle local Ollama LLM mode on or off."""
        self.use_ollama = self.config_service.toggle_ollama(self.use_ollama)
        self.settings = self.preferences.all()
        self.reload_explainer()
        status = "Enabled" if self.use_ollama else "Disabled (Cloud API / Fallback)"
        self.notify(f"Ollama Mode {status}", title="Ollama Config")

    def action_toggle_cloud_api(self) -> None:
        """Toggle cloud AI access on or off."""
        self.use_cloud_api = self.config_service.toggle_cloud_api(
            getattr(self, "use_cloud_api", True)
        )
        self.settings = self.preferences.all()
        self.reload_explainer()
        status = "Enabled" if self.use_cloud_api else "Disabled (Local Ollama Only)"
        self.notify(f"Cloud AI Access {status}", title="Cloud AI Config")

    def action_reset_config_defaults(self) -> None:
        """Reset configuration to initial defaults while preserving saved Cloud AI keys."""
        defaults = self.config_service.reset_to_defaults(
            cloud_keys=getattr(self, "cloud_keys", None),
            active_key_id=getattr(self, "active_key_id", None),
            persist=True,
        )
        self.use_ollama = defaults["use_ollama"]
        self.use_cloud_api = defaults["use_cloud_api"]
        self.ollama_model = defaults["ollama_model"]
        self.db_path = defaults["db_path"]
        self.tools_dir = defaults["tools_dir"]
        self.exports_dir = defaults["exports_dir"]
        self.reports_dir = defaults["reports_dir"]
        self.settings = self.preferences.all()
        self.reload_explainer()
        self.reload_registry()
        self.mark_home_refresh_needed()
        self.notify(
            "Configuration reset to CLI defaults (API keys preserved)", title="Config Reset"
        )

    def mark_home_refresh_needed(self) -> None:
        """Mark the Home screen as needing a data refresh on next resume."""
        self._home_refresh_needed = True

    def consume_home_refresh_needed(self) -> bool:
        """Return whether the Home screen needs a data refresh and clear the flag."""
        needed = self._home_refresh_needed
        self._home_refresh_needed = False
        return needed

    def record_shortcuts_toggle(self, timestamp: Optional[float] = None) -> None:
        """Record the timestamp when the shortcuts modal was opened or dismissed for debounce."""
        import time

        self._last_shortcuts_toggle_time = timestamp if timestamp is not None else time.monotonic()

    def action_show_hotkeys(self) -> None:
        """Open the F1 Shortcuts / Help dialog."""
        import time

        from cyguide.ui.dialogs import ShortcutsDialog

        now = time.monotonic()
        if any(isinstance(s, ShortcutsDialog) for s in self._screen_stack):
            return
        if (now - getattr(self, "_last_shortcuts_toggle_time", 0.0)) < 0.25:
            return
        self.record_shortcuts_toggle(now)
        self.push_screen(ShortcutsDialog())

    def action_show_help_panel(self) -> None:
        """Override Textual's default half-screen help panel with CyGuide's polished F1 Shortcuts dialog."""
        self.action_show_hotkeys()

    def get_system_commands(self, screen):
        """Add custom commands to the Command Palette (Ctrl+P) in conventional menu order."""

        # Collect base system commands from super()
        base_cmds = {}
        for cmd in super().get_system_commands(screen):
            base_cmds[cmd.title.lower()] = cmd

        # 1. Screen / View Toggles
        anim_badge = (
            "[bold #34d399]● ON[/bold #34d399]" if self.animations_enabled else "[dim]⊘ OFF[/dim]"
        )
        yield SystemCommand(f"Toggle Animations  {anim_badge}", "", self.action_toggle_animations)

        # 2. Tool Diagnostics / Health
        health = self.check_and_update_tool_health()
        total = len(health)
        issues = [info for info in health.values() if not info.get("healthy", False)]
        ok_count = total - len(issues)
        if total == 0:
            health_badge = "[#34d399]● Ready[/]"
        elif not issues:
            health_badge = f"[bold #34d399]● Healthy ({ok_count}/{total})[/bold #34d399]"
        else:
            health_badge = f"[bold #f87171]▲ {len(issues)} Issue{'s' if len(issues) > 1 else ''}[/bold #f87171]"

        yield SystemCommand(f"Tool Health  {health_badge}", "", self.action_show_tool_health)

        # 3. Settings & Configuration (opens full config panel directly)
        yield SystemCommand(
            "Config",
            "",
            self.action_show_config,
        )

        # 4. Hotkeys
        yield SystemCommand("Hotkeys", "", self.action_show_hotkeys)

        # 5. Utilities
        if "screenshot" in base_cmds:
            cmd = base_cmds["screenshot"]
            yield SystemCommand(cmd.title, "", cmd.callback, cmd.discover)

        # 6. Exit (Conventional menu order: Quit is always the last option)
        if "quit" in base_cmds:
            cmd = base_cmds["quit"]
            yield SystemCommand(cmd.title, "", cmd.callback, cmd.discover)
        else:
            yield SystemCommand("Quit", "", self.action_quit)

    def action_dismiss_notification(self) -> None:
        """Dismiss one active notification at a time across the entire application."""
        if not hasattr(self, "_notifications") or not self._notifications:
            return
        active = list(self._notifications)
        if not active:
            return
        target = active[-1]
        self._unnotify(target, refresh=True)

    def action_quit(self) -> None:
        """Quit the app and restore terminal cursor."""
        if hasattr(self, "_tool_health_timer") and self._tool_health_timer is not None:
            try:
                self._tool_health_timer.stop()
            except Exception:
                pass
            self._tool_health_timer = None
        try:
            self.workers.cancel_group("shell_env")
        except Exception:
            pass
        import sys

        if sys.stdout.isatty():
            try:
                sys.stdout.write("\x1b[0 q")
                sys.stdout.flush()
            except Exception:
                pass
        self.exit()


if __name__ == "__main__":
    app = CyGuideApp()
    app.run()
