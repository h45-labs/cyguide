"""Runtime lifecycle coordinator for shell-env probing, tool health, and engine hot-swap."""

from __future__ import annotations

import asyncio
import os
import subprocess
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any, Awaitable, Callable, Dict, List, Optional
from uuid import UUID

from cyguide.common import is_placeholder_key
from cyguide.coordination.diagnostics import DiagnosticEngine
from cyguide.coordination.ether.discovery import load_error_count, load_registry
from cyguide.coordination.ether.execution import local_caller, sanitize_subprocess_env
from cyguide.coordination.ether.persistence import initialized_store, learning_sandbox
from cyguide.coordination.power_facade import PowerWorkspaceFacade

if TYPE_CHECKING:
    from cyguide.coordination.config_service import ConfigService, NormalizedConfig
    from cyguide.pedagogy.courses import CourseSource
    from cyguide.pedagogy.explainer import ExplanationTutor
    from cyguide.pedagogy.learning import LearningSession

_UNSET = object()


@dataclass(frozen=True)
class ConfigApplyResult:
    """Outcome of applying a NormalizedConfig to RuntimeCoordinator."""

    db_changed: bool
    tools_changed: bool
    tool_load_errors: int
    settings: Dict[str, Any]


class RuntimeCoordinator:
    """Own shell-env probing, tool-health caching/diffing, and store/registry/explainer lifecycle."""

    def __init__(
        self,
        *,
        data_dir: str,
        db_path: str,
        tools_dir: Optional[str] = None,
        use_ollama: bool = False,
        ollama_model: str = "gemma",
        use_cloud_api: bool = True,
        cloud_keys: Optional[List[Dict[str, Any]]] = None,
        active_key_id: Optional[str] = None,
        course_source: "CourseSource | None" = None,
        capture_shell_env: bool = True,
        on_health_changed: Optional[Callable[[Dict[str, Dict[str, Any]]], None]] = None,
        registry_loader: Optional[Callable[[Optional[str]], Any]] = None,
    ) -> None:
        self.data_dir = data_dir
        self.db_path = db_path
        self.tools_dir = tools_dir
        self.use_ollama = use_ollama
        self.ollama_model = ollama_model
        self.use_cloud_api = use_cloud_api
        self.cloud_keys: List[Dict[str, Any]] = list(cloud_keys or [])
        self.active_key_id = active_key_id
        self.course_source = course_source
        self.capture_shell_env = capture_shell_env
        self._on_health_changed = on_health_changed
        self._registry_loader = registry_loader or load_registry

        self.user_env: Dict[str, str] = os.environ.copy()
        self.user_shell: str = "/bin/bash"
        self.cached_tool_health: Dict[str, Dict[str, Any]] = {}

        self.registry: Any = None
        self.store: Any = None
        self.explainer: Optional["ExplanationTutor"] = None
        self.local_caller: Any = None
        self.power_facade: Optional[PowerWorkspaceFacade] = None
        self.learning_session: Optional["LearningSession"] = None
        self.learning_ws_id: Optional[str] = None
        self.learning_session_id: Optional[str] = None

    def detect_user_shell(self) -> str:
        """Find the user's default shell."""
        return os.environ.get("SHELL", "/bin/bash")

    def get_shell_environment(self, *, force_subshell: bool = False) -> Dict[str, str]:
        """Capture the full shell environment with subprocess environment scrubbing.

        When already running within an active user environment (PATH contains user/home bins)
        or when ``capture_shell_env`` is False (unless ``force_subshell`` is True), returns a
        copy of ``os.environ`` without spawning a login subshell.
        """
        current_env = os.environ.copy()
        if not self.capture_shell_env and not force_subshell:
            return current_env

        if not force_subshell:
            path = current_env.get("PATH", "")
            home = current_env.get("HOME", "")
            if home and (
                home in path
                or "/Users" in path
                or "/home" in path
                or "/opt" in path
                or "/usr/local/bin" in path
            ):
                return current_env

        shell = self.detect_user_shell()
        try:
            result = subprocess.run(
                [shell, "-l", "-c", "env"],
                capture_output=True,
                text=True,
                timeout=2,
                env=sanitize_subprocess_env(current_env),
            )
            env: Dict[str, str] = {}
            for line in result.stdout.splitlines():
                if "=" in line:
                    key, _, val = line.partition("=")
                    env[key] = val
            return env if env else current_env
        except Exception:
            return current_env

    def check_and_update_tool_health(
        self,
        *,
        on_change: Optional[Callable[[Dict[str, Dict[str, Any]]], None]] = None,
    ) -> Dict[str, Dict[str, Any]]:
        """Check current tool health against registered tools, update cache, and notify on change."""
        if not self.registry:
            return self.cached_tool_health or {}

        try:
            new_health = DiagnosticEngine.check_tool_health(self.registry)
        except Exception:
            return self.cached_tool_health or {}

        old_health = self.cached_tool_health or {}
        changed = self._health_changed(old_health, new_health)
        self.cached_tool_health = new_health

        if changed:
            callback = on_change or self._on_health_changed
            if callback is not None:
                callback(new_health)

        return new_health

    @staticmethod
    def _health_changed(
        old_health: Dict[str, Dict[str, Any]],
        new_health: Dict[str, Dict[str, Any]],
    ) -> bool:
        if not old_health or len(old_health) != len(new_health):
            return True
        for key, val in new_health.items():
            if key not in old_health:
                return True
            old_val = old_health[key]
            if (
                old_val.get("status") != val.get("status")
                or old_val.get("healthy") != val.get("healthy")
                or old_val.get("binary") != val.get("binary")
            ):
                return True
        return False

    async def initialize(self, *, settings: Optional[Dict[str, Any]] = None) -> None:
        """Initialize registry, store, learning sandbox, explainer, and facades."""
        self.user_shell = self.detect_user_shell()
        self.user_env = os.environ.copy()

        self.registry = self._registry_loader(self.tools_dir)
        self.check_and_update_tool_health()

        self.store = await initialized_store(self.db_path)
        self.learning_ws_id, self.learning_session_id = await learning_sandbox(self.store)

        self.reload_explainer(settings=settings or {})

        self.local_caller = local_caller()
        self.power_facade = PowerWorkspaceFacade.for_store(self.store, self.registry)
        self.power_facade.user_env = self.user_env
        self.power_facade.user_shell = self.user_shell

        from cyguide.pedagogy.learning import LearningSession

        self.learning_session = LearningSession(
            course_source=self.course_source,
            course_progress_dir=None if self.db_path == ":memory:" else self.data_dir,
            store=self.store,
            registry=self.registry,
            execution=self.power_facade.execution,
            caller=self.local_caller,
            explainer=self.explainer,
            session_id=UUID(self.learning_session_id) if self.learning_session_id else None,
            workspace_id=UUID(self.learning_ws_id) if self.learning_ws_id else None,
        )

    def reload_explainer(
        self,
        *,
        settings: Optional[Dict[str, Any]] = None,
        use_ollama: Any = _UNSET,
        ollama_model: Any = _UNSET,
        use_cloud_api: Any = _UNSET,
        cloud_keys: Any = _UNSET,
        active_key_id: Any = _UNSET,
    ) -> "ExplanationTutor":
        """Build or rebuild the explanation tutor and propagate it to active sessions."""
        if use_ollama is not _UNSET:
            self.use_ollama = bool(use_ollama)
        if ollama_model is not _UNSET:
            self.ollama_model = str(ollama_model)
        if use_cloud_api is not _UNSET:
            self.use_cloud_api = bool(use_cloud_api)
        if cloud_keys is not _UNSET:
            self.cloud_keys = list(cloud_keys or [])
        if active_key_id is not _UNSET:
            self.active_key_id = active_key_id

        ollama_base_url = (settings or {}).get("ollama_base_url", "http://localhost:11434")
        from cyguide.pedagogy.explainer import CloudKeyProfile, ExplanationTutor, OllamaBackend

        profiles: List[CloudKeyProfile] = []
        for k in self.cloud_keys:
            raw_k = k.get("api_key")
            if raw_k and not is_placeholder_key(raw_k):
                profiles.append(CloudKeyProfile.from_dict(k))

        ollama_fallback = (
            OllamaBackend(model=self.ollama_model, base_url=ollama_base_url)
            if self.use_ollama
            else None
        )
        self.explainer = ExplanationTutor(
            profiles=profiles,
            active_key_id=self.active_key_id,
            fallback_to_ollama=self.use_ollama,
            ollama_backend=ollama_fallback,
            prefer_ollama=self.use_ollama,
            cloud_enabled=self.use_cloud_api,
        )

        if self.learning_session is not None:
            self.learning_session.reload_explainer(self.explainer)
        if self.power_facade is not None:
            self.power_facade.explainer = self.explainer

        return self.explainer

    def reload_registry(self, *, tools_dir: Any = _UNSET) -> Any:
        """Reload the tool registry and propagate to active facades and health cache."""
        if tools_dir is not _UNSET:
            self.tools_dir = tools_dir

        self.registry = self._registry_loader(self.tools_dir)
        if self.power_facade is not None:
            self.power_facade.replace_registry(self.registry)
        if self.learning_session is not None:
            self.learning_session.replace_registry(self.registry)
        self.check_and_update_tool_health()
        return self.registry

    async def switch_database(
        self,
        new_db_path: str,
        *,
        on_before_swap: Optional[Callable[[PowerWorkspaceFacade], None]] = None,
    ) -> bool:
        """Safely switch to a new database file, migrating schemas and rebinding engines."""
        if not new_db_path:
            return False
        if self.db_path == new_db_path and self.store is not None:
            return False

        if new_db_path != ":memory:":
            os.makedirs(os.path.dirname(os.path.abspath(new_db_path)), mode=0o700, exist_ok=True)

        from cyguide.pedagogy.learning import LearningSession

        new_store = await initialized_store(new_db_path)
        try:
            workspace, session = await learning_sandbox(new_store)
            power = PowerWorkspaceFacade.for_store(new_store, self.registry)
            power.user_env = self.user_env
            power.user_shell = self.user_shell
            power.explainer = self.explainer
            learning = LearningSession(
                new_store,
                self.registry,
                power.execution,
                course_source=self.course_source,
                course_progress_dir=None if new_db_path == ":memory:" else self.data_dir,
                explainer=self.explainer,
                session_id=UUID(session),
                workspace_id=UUID(workspace),
                caller=self.local_caller,
            )
            if (self.learning_session is not None and self.learning_session.scan_in_progress) or (
                self.power_facade is not None and self.power_facade.get_active_jobs_count()
            ):
                raise RuntimeError("Finish active jobs before switching databases.")
        except BaseException:
            await new_store.close()
            raise

        old_store, old_power = self.store, self.power_facade
        self.db_path, self.store = new_db_path, new_store
        self.learning_ws_id, self.learning_session_id = workspace, session
        self.learning_session = learning
        self.power_facade = power

        if old_power is not None:
            if on_before_swap is not None:
                on_before_swap(old_power)
            await old_power.shutdown()
            await old_power.executor.shutdown()
        if old_store is not None:
            await old_store.close()

        return True

    async def apply_normalized_config(
        self,
        normalized: "NormalizedConfig",
        *,
        config_service: Optional["ConfigService"] = None,
        switch_database_fn: Optional[Callable[[str], Awaitable[Any]]] = None,
        reload_explainer_fn: Optional[Callable[[], Any]] = None,
        reload_registry_fn: Optional[Callable[[], Any]] = None,
        on_state_updated: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> ConfigApplyResult:
        """Apply a validated NormalizedConfig across DB, preferences, explainer, and registry."""
        db_changed = normalized.db_path != self.db_path
        tools_changed = normalized.tools_dir != self.tools_dir

        if db_changed:
            if switch_database_fn is not None:
                await switch_database_fn(normalized.db_path)
            else:
                await self.switch_database(normalized.db_path)

        self.db_path = normalized.db_path
        self.use_ollama = normalized.use_ollama
        self.use_cloud_api = normalized.use_cloud_api
        self.ollama_model = normalized.ollama_model
        self.tools_dir = normalized.tools_dir
        self.cloud_keys = list(normalized.cloud_keys)
        self.active_key_id = normalized.active_key_id

        if config_service is not None:
            settings = await asyncio.to_thread(config_service.apply_config, normalized)
        else:
            settings = normalized.to_settings_dict()

        if on_state_updated is not None:
            on_state_updated(settings)

        if reload_explainer_fn is not None:
            await asyncio.to_thread(reload_explainer_fn)
        else:
            await asyncio.to_thread(self.reload_explainer, settings=settings)

        if tools_changed:
            if reload_registry_fn is not None:
                await asyncio.to_thread(reload_registry_fn)
            else:
                await asyncio.to_thread(self.reload_registry, tools_dir=normalized.tools_dir)

        tool_errors = (
            load_error_count(self.registry) if (tools_changed and self.registry is not None) else 0
        )
        return ConfigApplyResult(
            db_changed=db_changed,
            tools_changed=tools_changed,
            tool_load_errors=tool_errors,
            settings=settings,
        )

    async def shutdown(self) -> None:
        """Close active facades, executors, and graph store."""
        if self.power_facade is not None:
            await self.power_facade.shutdown()
            if self.power_facade.executor is not None:
                await self.power_facade.executor.shutdown()
        if self.store is not None:
            await self.store.close()
