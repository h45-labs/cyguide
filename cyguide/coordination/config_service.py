"""Coordination service for configuration paths, key profiles, presets, and connectivity probes."""

import asyncio
import os
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple
from urllib.parse import urlparse

import httpx
from dotenv import dotenv_values, find_dotenv

from cyguide.common import is_placeholder_key
from cyguide.common.preferences import PreferencesStore
from cyguide.paths import get_default_db_path

PROVIDER_PRESETS: Dict[str, Dict[str, str]] = {
    "openai": {
        "base_url": "https://api.openai.com/v1",
        "model": "gpt-4o",
    },
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "model": "llama-3.3-70b-versatile",
    },
    "anthropic": {
        "base_url": "https://api.anthropic.com/v1",
        "model": "claude-3-5-sonnet-20241022",
    },
    "openrouter": {
        "base_url": "https://openrouter.ai/api/v1",
        "model": "meta-llama/llama-3.3-70b-instruct",
    },
    "deepseek": {
        "base_url": "https://api.deepseek.com/v1",
        "model": "deepseek-chat",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai",
        "model": "gemini-1.5-pro",
    },
}


def resolve_provider_preset(provider: Optional[str]) -> Optional[Dict[str, str]]:
    """Return the default base_url and model preset for a known provider, or None."""
    key = (provider or "").strip().lower()
    preset = PROVIDER_PRESETS.get(key)
    return dict(preset) if preset else None


def validate_http_url(raw_url: str, field_name: str = "URL") -> Optional[str]:
    """Validate an optional HTTP/HTTPS URL, returning an actionable message on error."""
    raw = (raw_url or "").strip()
    if not raw:
        return None
    if any(ch.isspace() for ch in raw):
        return f"Remove spaces from {field_name}."
    candidate = raw if "://" in raw else f"http://{raw}"
    try:
        parsed = urlparse(candidate)
        if not parsed.hostname or parsed.port == 0:
            raise ValueError
    except ValueError:
        return f"Enter a valid host and port for {field_name}."
    if parsed.scheme not in ("http", "https"):
        return f"Use http:// or https:// for {field_name}."
    return None


class KeyProfileManager:
    """Pure domain controller managing AI cloud key profiles independently of Textual DOM."""

    def __init__(
        self,
        cloud_keys: Optional[List[Dict[str, Any]]] = None,
        active_key_id: Optional[str] = None,
        editing_profile_id: Optional[str] = None,
    ):
        self.cloud_keys: List[Dict[str, Any]] = list(cloud_keys or [])
        self.active_key_id: Optional[str] = active_key_id
        self.editing_profile_id: Optional[str] = editing_profile_id

    def add_key_profile(
        self,
        name: Optional[str] = None,
        provider: str = "",
        api_key: str = "",
        model: str = "",
        base_url: str = "",
        enabled: bool = True,
    ) -> Dict[str, Any]:
        new_id = f"key_{len(self.cloud_keys) + 1}_{int(time.time() * 1000) % 10000}"
        new_name = name or f"Key {len(self.cloud_keys) + 1}"
        new_prof = {
            "id": new_id,
            "name": new_name,
            "provider": provider,
            "api_key": api_key,
            "model": model,
            "base_url": base_url,
            "enabled": enabled,
        }
        self.cloud_keys.append(new_prof)
        if not self.active_key_id:
            self.active_key_id = new_id
        self.editing_profile_id = new_id
        return new_prof

    def delete_key_profile(self, kid: str) -> Optional[Dict[str, Any]]:
        target = next((k for k in self.cloud_keys if k.get("id") == kid), None)
        self.cloud_keys = [k for k in self.cloud_keys if k.get("id") != kid]
        if self.active_key_id == kid:
            self.active_key_id = self.cloud_keys[0]["id"] if self.cloud_keys else None
        if self.editing_profile_id == kid:
            self.editing_profile_id = self.active_key_id or (
                self.cloud_keys[0]["id"] if self.cloud_keys else None
            )
        return target

    def set_active_key(self, kid: str) -> None:
        self.active_key_id = kid

    def get_active_profile(self) -> Optional[Dict[str, Any]]:
        if not self.cloud_keys:
            return None
        return next(
            (k for k in self.cloud_keys if k.get("id") == self.active_key_id),
            self.cloud_keys[0],
        )

    def get_editing_profile(self) -> Optional[Dict[str, Any]]:
        return next(
            (k for k in self.cloud_keys if k.get("id") == self.editing_profile_id),
            None,
        )

    def validate_key_uniqueness(self, candidate_key: str, exclude_id: Optional[str] = None) -> bool:
        clean = (candidate_key or "").strip().strip("\"'")
        if not clean or is_placeholder_key(clean):
            return True
        for k in self.cloud_keys:
            if exclude_id and k.get("id") == exclude_id:
                continue
            existing = (k.get("api_key") or "").strip().strip("\"'")
            if existing and existing == clean:
                return False
        return True


@dataclass(frozen=True)
class ConfigValidationIssue:
    """Validation failure mapped to a UI field and optional cloud key profile."""

    field_id: str
    message: str
    profile_id: Optional[str] = None


@dataclass(frozen=True)
class ConfigDraft:
    """Raw configuration values collected from UI or CLI before validation."""

    use_ollama: bool
    use_cloud_api: bool
    ollama_model: str
    ollama_base_url: str
    cloud_keys: List[Dict[str, Any]]
    active_key_id: Optional[str]
    api_base: str = ""
    db_path: str = ""
    exports_dir: str = ""
    reports_dir: str = ""
    tools_dir: str = ""


@dataclass(frozen=True)
class NormalizedConfig:
    """Validated and normalized configuration ready for persistence and runtime apply."""

    use_ollama: bool
    use_cloud_api: bool
    ollama_model: str
    ollama_base_url: str
    cloud_keys: List[Dict[str, Any]]
    active_key_id: Optional[str]
    api_type: str
    api_key: str
    api_model: str
    api_base: str
    db_path: str
    tools_dir: Optional[str]
    exports_dir: Optional[str]
    reports_dir: Optional[str]

    def to_settings_dict(self) -> Dict[str, Any]:
        """Serialize into the persisted settings.json dictionary schema."""
        return {
            "use_ollama": self.use_ollama,
            "use_cloud_api": self.use_cloud_api,
            "ollama_model": self.ollama_model,
            "ollama_base_url": self.ollama_base_url,
            "api_type": self.api_type,
            "api_key": self.api_key,
            "api_model": self.api_model,
            "api_base": self.api_base,
            "cloud_keys": list(self.cloud_keys),
            "active_key_id": self.active_key_id,
            "db_path": self.db_path,
            "tools_dir": self.tools_dir,
            "exports_dir": self.exports_dir,
            "reports_dir": self.reports_dir,
        }


class ConfigService:
    """Deep coordination module for configuration state, validation, apply, and reset."""

    def __init__(self, preferences: PreferencesStore, data_dir: Optional[str] = None):
        self.preferences = preferences
        self.data_dir = data_dir or preferences.data_dir

    def load_cloud_key_state(self) -> Tuple[List[Dict[str, Any]], Optional[str]]:
        """Load cloud key profiles and active_key_id from preferences or env defaults."""
        settings = self.preferences.all()
        raw_cloud_keys = settings.get("cloud_keys")
        if raw_cloud_keys is not None:
            cloud_keys: List[Dict[str, Any]] = []
            for k in raw_cloud_keys:
                kd = dict(k)
                if is_placeholder_key(kd.get("api_key")):
                    kd["api_key"] = ""
                cloud_keys.append(kd)
        else:
            cloud_keys = []
            env_defaults = get_cloud_env_defaults()
            env_key = settings.get("api_key") or env_defaults["api_key"]
            if env_key and not is_placeholder_key(env_key):
                cloud_keys = [
                    {
                        "id": "key_1",
                        "name": "Primary Key",
                        "provider": settings.get("api_type")
                        or env_defaults["api_type"]
                        or "openai",
                        "api_key": env_key,
                        "model": settings.get("api_model") or env_defaults["api_model"],
                        "base_url": settings.get("api_base") or env_defaults["api_base"],
                        "enabled": True,
                    }
                ]

        active_key_id: Optional[str] = settings.get("active_key_id")
        if cloud_keys:
            if not active_key_id or not any(k.get("id") == active_key_id for k in cloud_keys):
                active_key_id = cloud_keys[0]["id"]
        else:
            active_key_id = None
        return cloud_keys, active_key_id

    def validate_and_normalize(
        self, draft: ConfigDraft
    ) -> Tuple[Optional[NormalizedConfig], List[ConfigValidationIssue]]:
        """Validate all configuration fields in order and return normalized config or issues."""
        ollama_model = (draft.ollama_model or "").strip() or "gemma"
        raw_ollama_url = (draft.ollama_base_url or "").strip() or "http://localhost:11434"
        ollama_url_err = validate_http_url(raw_ollama_url, "Ollama Base URL")
        ollama_base_url = normalize_ollama_url(raw_ollama_url)

        api_base_err = validate_http_url((draft.api_base or "").strip(), "API Base URL")
        norm_db, db_err = normalize_and_validate_db_path(draft.db_path, self.data_dir)
        norm_exports, exports_err = normalize_and_validate_export_dir(
            draft.exports_dir, create_if_missing=True
        )
        norm_reports, reports_err = normalize_and_validate_report_dir(
            draft.reports_dir, create_if_missing=True
        )
        norm_tools, tools_err = normalize_and_validate_tools_dir(
            draft.tools_dir, create_if_missing=True
        )

        issues: List[ConfigValidationIssue] = []
        if ollama_url_err:
            issues.append(ConfigValidationIssue("cfg_ollama_base_url", ollama_url_err))

        seen_keys: Dict[str, str] = {}
        for prof in draft.cloud_keys:
            raw_k = (prof.get("api_key") or "").strip().strip("\"'")
            if not raw_k or is_placeholder_key(raw_k):
                continue
            if raw_k in seen_keys:
                first_name = seen_keys[raw_k]
                this_name = prof.get("name") or prof.get("id")
                issues.append(
                    ConfigValidationIssue(
                        "cfg_api_key",
                        f"Duplicate API key in '{this_name}' matches '{first_name}'. Use a unique API key.",
                        profile_id=prof.get("id"),
                    )
                )
                break
            seen_keys[raw_k] = prof.get("name") or prof.get("id") or ""

        if api_base_err:
            issues.append(ConfigValidationIssue("cfg_api_base", api_base_err))
        if db_err:
            issues.append(ConfigValidationIssue("cfg_db_path", db_err))
        if exports_err:
            issues.append(ConfigValidationIssue("cfg_exports_dir", exports_err))
        if reports_err:
            issues.append(ConfigValidationIssue("cfg_reports_dir", reports_err))
        if tools_err:
            issues.append(ConfigValidationIssue("cfg_tools_dir", tools_err))

        if issues:
            return None, issues

        cloud_keys = [dict(k) for k in draft.cloud_keys]
        active_key_id = draft.active_key_id
        if cloud_keys:
            if not active_key_id or not any(k.get("id") == active_key_id for k in cloud_keys):
                active_key_id = cloud_keys[0]["id"]
        else:
            active_key_id = None

        active_prof = next((k for k in cloud_keys if k.get("id") == active_key_id), None)
        api_key = active_prof.get("api_key", "") if active_prof else ""
        api_type = active_prof.get("provider", "") if active_prof else ""
        api_model = active_prof.get("model", "") if active_prof else ""
        api_base = active_prof.get("base_url", "") if active_prof else ""

        preset = resolve_provider_preset(api_type)
        if api_type and not api_base:
            api_base = preset["base_url"] if preset else "https://api.openai.com/v1"
        if api_type and not api_model:
            api_model = preset["model"] if preset else "gpt-4o"

        return (
            NormalizedConfig(
                use_ollama=draft.use_ollama,
                use_cloud_api=draft.use_cloud_api,
                ollama_model=ollama_model,
                ollama_base_url=ollama_base_url,
                cloud_keys=cloud_keys,
                active_key_id=active_key_id,
                api_type=api_type,
                api_key=api_key,
                api_model=api_model,
                api_base=api_base,
                db_path=norm_db,
                tools_dir=norm_tools,
                exports_dir=norm_exports,
                reports_dir=norm_reports,
            ),
            [],
        )

    def apply_config(self, normalized: NormalizedConfig, *, flush: bool = True) -> Dict[str, Any]:
        """Persist normalized configuration to PreferencesStore and return the updates dict."""
        updates = normalized.to_settings_dict()
        if flush:
            self.preferences.update(updates)
        else:
            self.preferences.update_cache(updates)
        return updates

    def reset_to_defaults(
        self,
        cloud_keys: Optional[List[Dict[str, Any]]] = None,
        active_key_id: Optional[str] = None,
        *,
        persist: bool = True,
    ) -> Dict[str, Any]:
        """Build default settings while preserving saved cloud keys; optionally persist."""
        existing_keys = (
            [dict(k) for k in cloud_keys]
            if cloud_keys is not None
            else [dict(k) for k in (self.preferences.get("cloud_keys") or [])]
        )
        existing_active = (
            active_key_id if active_key_id is not None else self.preferences.get("active_key_id")
        )
        defaults: Dict[str, Any] = {
            "use_ollama": False,
            "use_cloud_api": True,
            "ollama_model": "gemma",
            "ollama_base_url": "http://localhost:11434",
            "cloud_keys": existing_keys,
            "active_key_id": existing_active,
            "db_path": get_default_db_path(self.data_dir),
            "tools_dir": None,
            "exports_dir": None,
            "reports_dir": None,
        }
        if persist:
            self.preferences.update(defaults)
        return defaults

    def switch_active_key(
        self, key_id: str, cloud_keys: Optional[List[Dict[str, Any]]] = None
    ) -> Optional[Dict[str, Any]]:
        """Switch active cloud key profile and persist to PreferencesStore."""
        keys = (
            list(cloud_keys)
            if cloud_keys is not None
            else list(self.preferences.get("cloud_keys") or [])
        )
        target = next((k for k in keys if k.get("id") == key_id), None)
        if target is None:
            return None
        self.preferences.update({"active_key_id": key_id, "cloud_keys": keys})
        return target

    def toggle_ollama(self, current: Optional[bool] = None) -> bool:
        """Toggle and persist local Ollama usage."""
        curr = bool(self.preferences.get("use_ollama", False)) if current is None else current
        new_val = not curr
        self.preferences.update({"use_ollama": new_val})
        return new_val

    def toggle_cloud_api(self, current: Optional[bool] = None) -> bool:
        """Toggle and persist cloud AI access."""
        curr = bool(self.preferences.get("use_cloud_api", True)) if current is None else current
        new_val = not curr
        self.preferences.update({"use_cloud_api": new_val})
        return new_val


def get_cloud_env_defaults() -> Dict[str, str]:
    """Read cloud AI defaults from process environment and .env without mutating os.environ."""
    dotenv_path = find_dotenv(usecwd=True)
    env_file = dotenv_values(dotenv_path) if dotenv_path else {}

    def _get(name: str, default: str = "") -> str:
        val = os.environ.get(name)
        if val is not None and val != "":
            return val
        file_val = env_file.get(name)
        if file_val is not None and file_val != "":
            return file_val
        return default

    return {
        "api_key": _get("CYGUIDE_API_KEY"),
        "groq_api_key": _get("GROQ_API_KEY"),
        "api_type": _get("CYGUIDE_API_TYPE"),
        "api_model": _get("CYGUIDE_API_MODEL"),
        "api_base": _get("CYGUIDE_API_BASE"),
    }


def ensure_directory(path: str, mode: int = 0o700) -> None:
    """Create a directory (and parents) with restrictive permissions if it does not exist."""
    os.makedirs(path, mode=mode, exist_ok=True)


def get_current_working_dir() -> str:
    """Return the current working directory."""
    return os.getcwd()


def complete_filename_in_dir(cwd: str, prefix: str) -> Optional[str]:
    """Return the completion suffix for a filename prefix in cwd, or None."""
    if not cwd or not os.path.isdir(cwd):
        return None
    try:
        files = os.listdir(cwd)
    except OSError:
        return None
    matches = [f for f in files if f.startswith(prefix)]
    if len(matches) == 1:
        return matches[0][len(prefix) :]
    if len(matches) > 1:
        common = os.path.commonprefix(matches)
        if len(common) > len(prefix):
            return common[len(prefix) :]
    return None


def normalize_and_validate_db_path(
    raw_path: str, data_dir: Optional[str] = None
) -> Tuple[str, Optional[str]]:
    """Normalize SQLite DB path and check directory / permission edge cases.

    Returns:
        Tuple of (normalized_path, error_message_or_None)
    """
    raw = (raw_path or "").strip()
    if not raw:
        return get_default_db_path(data_dir), None
    if raw == ":memory:":
        return ":memory:", None

    expanded = os.path.abspath(os.path.expanduser(raw))
    # If the user supplied a directory path, automatically place cyguide.db inside it
    if os.path.isdir(expanded) or raw.endswith("/") or raw.endswith("\\"):
        resolved = os.path.join(raw.rstrip("/\\"), "cyguide.db")
        expanded = os.path.abspath(os.path.expanduser(resolved))
    else:
        resolved = raw

    parent_dir = os.path.dirname(expanded)
    try:
        os.makedirs(parent_dir, exist_ok=True)
        if not os.access(parent_dir, os.W_OK):
            return resolved, f"Directory is not writable: {parent_dir}"
    except Exception as e:
        return resolved, f"Invalid database directory: {e}"

    return resolved, None


def normalize_and_validate_tools_dir(
    raw_path: str, create_if_missing: bool = False
) -> Tuple[Optional[str], Optional[str]]:
    """Normalize and validate custom tools directory path.

    Returns:
        Tuple of (tools_dir_or_None, error_message_or_None)
    """
    raw = (raw_path or "").strip()
    if not raw:
        return None, None
    expanded = os.path.abspath(os.path.expanduser(raw))
    if os.path.exists(expanded) and not os.path.isdir(expanded):
        return raw, f"Tools path is not a directory: {raw}"
    if not os.path.exists(expanded):
        if create_if_missing:
            try:
                os.makedirs(expanded, exist_ok=True)
            except Exception as e:
                return raw, f"Cannot create tools directory: {e}"
        else:
            return raw, f"Tools directory does not exist: {raw}"
    return raw, None


def normalize_and_validate_export_dir(
    raw_path: str, create_if_missing: bool = False
) -> Tuple[Optional[str], Optional[str]]:
    """Normalize and validate session exports directory path.

    Returns:
        Tuple of (exports_dir_or_None, error_message_or_None)
    """
    raw = (raw_path or "").strip()
    if not raw:
        return None, None
    expanded = os.path.abspath(os.path.expanduser(raw))
    if os.path.exists(expanded) and not os.path.isdir(expanded):
        return raw, f"Exports path is not a directory: {raw}"
    if not os.path.exists(expanded):
        if create_if_missing:
            try:
                os.makedirs(expanded, mode=0o700, exist_ok=True)
            except Exception as e:
                return raw, f"Cannot create exports directory: {e}"
        else:
            return raw, f"Exports directory does not exist: {raw}"
    return expanded, None


def normalize_and_validate_report_dir(
    raw_path: str, create_if_missing: bool = False
) -> Tuple[Optional[str], Optional[str]]:
    """Normalize and validate markdown reports directory path.

    Returns:
        Tuple of (reports_dir_or_None, error_message_or_None)
    """
    raw = (raw_path or "").strip()
    if not raw:
        return None, None
    expanded = os.path.abspath(os.path.expanduser(raw))
    if os.path.exists(expanded) and not os.path.isdir(expanded):
        return raw, f"Reports path is not a directory: {raw}"
    if not os.path.exists(expanded):
        if create_if_missing:
            try:
                os.makedirs(expanded, mode=0o700, exist_ok=True)
            except Exception as e:
                return raw, f"Cannot create reports directory: {e}"
        else:
            return raw, f"Reports directory does not exist: {raw}"
    return expanded, None


def describe_db_path_status(path: str) -> str:
    """Return a short human-readable status string for a database path."""
    if path == ":memory:":
        return "● In-Memory Database (:memory:)"
    expanded = os.path.abspath(os.path.expanduser(path))
    if os.path.exists(expanded):
        try:
            size_kb = os.path.getsize(expanded) / 1024
            return f"● Database file exists ({size_kb:.1f} KB)"
        except Exception:
            return "● Database file exists"
    return "◆ Database file will be created on first use"


def describe_tools_dir_status(path: str, count: int, ready: int, missing: int) -> Tuple[str, str]:
    """Return (css_class, status_message) for the configured tools directory."""
    if not path:
        if count == 0:
            return "status_warn", "▲ No bundled tools loaded (0 tools)"
        if missing > 0:
            return (
                "status_warn",
                f"▲ {count} tools loaded ({ready} ready, {missing} missing on PATH · see Tool Health)",
            )
        return "status_ok", f"● Bundled tools ready ({ready}/{count} binaries available)"

    expanded = os.path.abspath(os.path.expanduser(path))
    if os.path.isdir(expanded):
        css_cls = "status_warn" if (count == 0 or missing > 0) else "status_ok"
        base_name = os.path.basename(expanded)
        if count > 0 and missing > 0:
            msg = (
                f"▲ {count} tools loaded from {base_name} "
                f"({ready} ready, {missing} missing on PATH · see Tool Health)"
            )
        elif count > 0:
            msg = f"● Custom tools ready ({ready}/{count} binaries available from {base_name})"
        else:
            msg = f"● Custom tools folder ({count} tools loaded from {base_name})"
        return css_cls, msg

    if not os.path.exists(expanded):
        return "status_error", f"▲ Directory does not exist: {expanded}"
    return "status_error", f"▲ Path is not a directory: {expanded}"


def inspect_tools_directory(path: str, count: int, ready: int, missing: int) -> Tuple[bool, str]:
    """Validate and summarize a custom or bundled tools directory."""
    if not path or not path.strip():
        if count > 0 and missing > 0:
            return (
                True,
                f"Bundled tools: {count} tools loaded ({ready} ready, {missing} missing on PATH · see Tool Health).",
            )
        return True, f"Using bundled CyGuide tools ({ready}/{count} tools ready on PATH)."

    expanded = os.path.abspath(os.path.expanduser(path.strip()))
    if not os.path.exists(expanded):
        return False, f"Tools directory does not exist: {expanded}"
    if not os.path.isdir(expanded):
        return False, f"Tools path is a file, not a directory: {expanded}"
    try:
        files = [
            f
            for f in os.listdir(expanded)
            if f.endswith((".py", ".sh", ".json")) or os.path.isdir(os.path.join(expanded, f))
        ]
        return (
            True,
            f"Custom tools directory verified ({len(files)} files/folders in {os.path.basename(expanded)}; {count} tools loaded, {ready} ready).",
        )
    except Exception as e:
        return False, f"Cannot read tools directory: {e}"


CLOUD_ENV_KEY_VARS: Tuple[str, ...] = (
    "GROQ_API_KEY",
    "OPENAI_API_KEY",
    "ANTHROPIC_API_KEY",
    "OPENROUTER_API_KEY",
    "GROK_API_KEY",
    "GEMINI_API_KEY",
)


def resolve_saved_cloud_profile(settings: Dict[str, Any]) -> Optional[Dict[str, str]]:
    """Resolve active or enabled non-placeholder cloud credential metadata from settings."""
    raw_cloud_keys = settings.get("cloud_keys")
    active_key_id = settings.get("active_key_id")

    if isinstance(raw_cloud_keys, list) and raw_cloud_keys:
        valid_profiles: List[Dict[str, Any]] = []
        for entry in raw_cloud_keys:
            if not isinstance(entry, dict):
                continue
            if not entry.get("enabled", True):
                continue
            api_key = str(entry.get("api_key") or "").strip()
            if api_key and not is_placeholder_key(api_key):
                valid_profiles.append(entry)

        if valid_profiles:
            selected = next(
                (p for p in valid_profiles if p.get("id") == active_key_id),
                valid_profiles[0],
            )
            provider = str(selected.get("provider") or settings.get("api_type") or "openai").strip()
            model = str(selected.get("model") or settings.get("api_model") or "gpt-4o").strip()
            profile_label = str(selected.get("name") or selected.get("id") or "primary").strip()
            return {
                "source": "cloud_keys",
                "profile": profile_label,
                "provider": provider,
                "model": model,
            }

    saved_api_key = str(settings.get("api_key") or "").strip()
    if saved_api_key and not is_placeholder_key(saved_api_key):
        provider = str(settings.get("api_type") or "openai").strip()
        model = str(settings.get("api_model") or "gpt-4o").strip()
        return {
            "source": "settings",
            "profile": "saved_settings",
            "provider": provider,
            "model": model,
        }

    return None


def detect_cloud_env_credentials(
    settings: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """Detect non-placeholder cloud API credentials from environment variables without exposing secrets."""
    cfg = settings or {}
    env_cyguide_key = (os.getenv("CYGUIDE_API_KEY") or "").strip()
    if env_cyguide_key and not is_placeholder_key(env_cyguide_key):
        provider = os.getenv("CYGUIDE_API_TYPE") or cfg.get("api_type") or "openai"
        model = os.getenv("CYGUIDE_API_MODEL") or cfg.get("api_model") or "gpt-4o"
        return {
            "source": "env",
            "env_var": "CYGUIDE_API_KEY",
            "provider": provider,
            "model": model,
        }

    configured_keys = [
        k for k in CLOUD_ENV_KEY_VARS if (v := os.getenv(k)) and not is_placeholder_key(v)
    ]
    if configured_keys:
        return {"source": "env", "env_vars": configured_keys}

    return None


def normalize_ollama_url(raw_url: Optional[str]) -> str:
    """Normalize Ollama base URL ensuring protocol and stripped trailing slashes."""
    url = (raw_url or "").strip().rstrip("/")
    if not url:
        return "http://localhost:11434"
    lower = url.lower()
    if not (lower.startswith("http://") or lower.startswith("https://")):
        url = f"http://{url}"
    return url


@dataclass(frozen=True)
class OllamaProbeResult:
    """Structured result from probing an Ollama server's /api/tags endpoint."""

    reachable: bool
    base_url: str
    models: List[str] = field(default_factory=list)
    status_code: Optional[int] = None
    error: Optional[str] = None


async def probe_ollama_tags(
    base_url: Optional[str],
    *,
    request_timeout: Any = 1.5,
    client_factory: Any = httpx.AsyncClient,
) -> OllamaProbeResult:
    """Probe Ollama /api/tags endpoint and return structured connectivity and model metadata."""
    clean_url = normalize_ollama_url(base_url)
    try:
        async with client_factory(timeout=request_timeout) as client:
            resp = await client.get(f"{clean_url}/api/tags")
            if resp.status_code == 200:
                models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                return OllamaProbeResult(
                    reachable=True,
                    base_url=clean_url,
                    models=models,
                    status_code=200,
                )
            return OllamaProbeResult(
                reachable=False,
                base_url=clean_url,
                status_code=resp.status_code,
            )
    except Exception as exc:
        return OllamaProbeResult(
            reachable=False,
            base_url=clean_url,
            error=str(exc),
        )


async def check_ollama_status(
    base_url: Optional[str],
    model: str,
    *,
    client_factory: Any = httpx.AsyncClient,
) -> Tuple[bool, str]:
    """Probe Ollama server tags endpoint to verify connectivity and model readiness."""
    probe = await probe_ollama_tags(base_url, request_timeout=1.5, client_factory=client_factory)
    if probe.reachable:
        installed_full = [m.lower() for m in probe.models]
        models = [m.split(":")[0].lower() for m in probe.models]
        target = (model or "gemma").strip().lower()
        target_base = target.split(":")[0]
        if (
            target in installed_full
            or target_base in models
            or any(target_base in m for m in models)
        ):
            return True, f"● Ollama Online · Model '{model}' ready"
        available = ", ".join(models[:4]) if models else "none"
        return True, f"▲ Ollama Online · '{model}' not found (Installed: {available})"
    if probe.status_code is not None:
        return False, f"▲ Ollama returned HTTP {probe.status_code}"
    return False, f"▲ Ollama Offline (Cannot connect to {probe.base_url})"


async def probe_cloud_api(
    api_key: str, api_type: str, api_model: str, api_base: str
) -> Tuple[bool, str]:
    """Probe a cloud LLM endpoint for reachability and API key authentication."""
    clean_key = api_key.strip().strip("'\"")
    api_type_clean = (api_type or "openai").lower().strip()
    base_url = (
        (
            api_base
            or (
                "https://api.anthropic.com/v1"
                if api_type_clean == "anthropic"
                else "https://api.openai.com/v1"
            )
        )
        .strip()
        .rstrip("/")
    )
    probe_url = f"{base_url}/models" if not base_url.endswith("/models") else base_url
    headers = {
        "User-Agent": "CyGuide/1.0",
    }
    if api_type_clean == "anthropic":
        headers["x-api-key"] = clean_key
        headers["anthropic-version"] = "2023-06-01"
    else:
        headers["Authorization"] = f"Bearer {clean_key}"

    start_t = time.time()
    try:
        async with httpx.AsyncClient(timeout=3.0, follow_redirects=True) as client:
            resp = await client.get(probe_url, headers=headers)
            elapsed_ms = int((time.time() - start_t) * 1000)
            if resp.status_code == 200:
                return (
                    True,
                    f"Cloud API authenticated ({elapsed_ms}ms) · {api_type} / {api_model}",
                )
            if resp.status_code in (401, 403):
                return (
                    False,
                    f"Authentication failed (HTTP {resp.status_code}: Invalid API key for {api_type})",
                )
            if resp.status_code == 429:
                return False, f"Rate limit reached (HTTP 429: Quota exceeded for {api_type})"
            if resp.status_code == 404:
                return True, f"Cloud API host reachable at {base_url} ({elapsed_ms}ms)"
            return False, f"Cloud API returned HTTP {resp.status_code}: {resp.reason_phrase}"
    except httpx.ConnectError:
        return False, f"Cannot reach Cloud endpoint {base_url}: Connection failed"
    except httpx.TimeoutException:
        return False, f"Cloud endpoint {base_url} timed out (3s limit)"
    except Exception as e:
        return False, f"Cloud test failed: {e}"


def _strip_leading_status_glyph(text: str) -> str:
    """Strip repeated leading status glyphs ('▲ ', '● ') from diagnostic messages."""
    clean = (text or "").strip()
    while clean.startswith(("▲ ", "● ")):
        clean = clean[2:].lstrip()
    return clean


def _redact_secrets(text: str, secrets: Optional[List[str]]) -> str:
    """Redact any secret substrings from diagnostic feedback text."""
    result = text
    for secret in secrets or ():
        if secret:
            result = result.replace(secret, "***")
    return result


def check_db_writable(path: str) -> Tuple[bool, str]:
    """Validate database path writability and SQLite integrity, handling :memory:."""
    if path == ":memory:":
        return True, "In-memory database (:memory:) is valid and ready."
    from cyguide.coordination.diagnostics import DiagnosticEngine

    return DiagnosticEngine.validate_db_path(path)


@dataclass(frozen=True)
class TabDiagnosticResult:
    """Structured result for a Settings tab diagnostic check."""

    tab_id: str
    ok: bool
    level: str
    tab_banner_class: str
    tab_message: str
    feedback_message: str
    ollama_reachable: Optional[bool] = None


async def run_tab_diagnostics(
    tab_id: str,
    *,
    ollama_base_url: str = "",
    ollama_model: str = "",
    api_key: str = "",
    api_type: str = "",
    api_model: str = "",
    api_base: str = "",
    db_path: str = "",
    exports_dir: str = "",
    reports_dir: str = "",
    tools_dir: str = "",
    data_dir: Optional[str] = None,
    tool_counts: Tuple[int, int, int] = (0, 0, 0),
    secrets: Optional[List[str]] = None,
    ollama_checker: Optional[Callable[[str, str], Awaitable[Tuple[bool, str]]]] = None,
    cloud_prober: Optional[Callable[[str, str, str, str], Awaitable[Tuple[bool, str]]]] = None,
    db_checker: Optional[Callable[[str], Tuple[bool, str]]] = None,
    tools_checker: Optional[Callable[[str], Tuple[bool, str]]] = None,
) -> TabDiagnosticResult:
    """Run diagnostic probe and path validation for a single Settings tab."""
    if tab_id == "tab_ollama":
        checker = ollama_checker or check_ollama_status
        online, msg = await checker(ollama_base_url, ollama_model)
        clean_msg = _strip_leading_status_glyph(msg)
        if online and "ready" in msg:
            return TabDiagnosticResult(
                tab_id=tab_id,
                ok=True,
                level="ok",
                tab_banner_class="status_ok",
                tab_message=msg,
                feedback_message=f"● {clean_msg}",
                ollama_reachable=True,
            )
        if online:
            return TabDiagnosticResult(
                tab_id=tab_id,
                ok=True,
                level="warn",
                tab_banner_class="status_warn",
                tab_message=msg,
                feedback_message=f"▲ Ready with notice: {clean_msg}",
                ollama_reachable=True,
            )
        return TabDiagnosticResult(
            tab_id=tab_id,
            ok=False,
            level="error",
            tab_banner_class="status_error",
            tab_message=msg,
            feedback_message=f"▲ Issues detected: {clean_msg}",
            ollama_reachable=False,
        )

    if tab_id == "tab_cloud":
        if not api_key:
            err_msg = (
                "No API key entered. Cloud AI requires an API key or "
                "CYGUIDE_API_KEY environment variable."
            )
            return TabDiagnosticResult(
                tab_id=tab_id,
                ok=False,
                level="warn",
                tab_banner_class="status_warn",
                tab_message=f"▲ {err_msg}",
                feedback_message=f"▲ Ready with notice: {err_msg}",
            )
        prober = cloud_prober or probe_cloud_api
        ok, msg = await prober(api_key, api_type, api_model, api_base)
        secret_list = list(secrets or ())
        if api_key and api_key not in secret_list:
            secret_list.append(api_key)
        msg = _redact_secrets(msg, secret_list)
        clean_msg = _strip_leading_status_glyph(msg)
        if ok:
            return TabDiagnosticResult(
                tab_id=tab_id,
                ok=True,
                level="ok",
                tab_banner_class="status_ok",
                tab_message=msg,
                feedback_message=f"● {clean_msg}",
            )
        return TabDiagnosticResult(
            tab_id=tab_id,
            ok=False,
            level="error",
            tab_banner_class="status_error",
            tab_message=msg,
            feedback_message=f"▲ Issues detected: {clean_msg}",
        )

    if tab_id == "tab_db":
        norm_db, db_err = normalize_and_validate_db_path(db_path, data_dir)
        _, exp_err = normalize_and_validate_export_dir(exports_dir)
        _, rep_err = normalize_and_validate_report_dir(reports_dir)
        errs = [e for e in (db_err, exp_err, rep_err) if e]
        if errs:
            msg = "; ".join(errs)
            return TabDiagnosticResult(
                tab_id=tab_id,
                ok=False,
                level="error",
                tab_banner_class="status_error",
                tab_message=f"▲ {msg}",
                feedback_message=f"▲ Issues detected (Database): {msg}",
            )
        checker = db_checker or check_db_writable
        ok, msg = await asyncio.to_thread(checker, norm_db)
        clean_msg = _strip_leading_status_glyph(msg)
        if ok:
            return TabDiagnosticResult(
                tab_id=tab_id,
                ok=True,
                level="ok",
                tab_banner_class="status_ok",
                tab_message=msg,
                feedback_message=f"● {clean_msg}",
            )
        return TabDiagnosticResult(
            tab_id=tab_id,
            ok=False,
            level="error",
            tab_banner_class="status_error",
            tab_message=f"▲ {msg}",
            feedback_message=f"▲ Issues detected (Database): {clean_msg}",
        )

    # tab_tools
    norm_tools, tools_err = normalize_and_validate_tools_dir(tools_dir)
    if tools_err:
        return TabDiagnosticResult(
            tab_id=tab_id,
            ok=False,
            level="error",
            tab_banner_class="status_error",
            tab_message=f"▲ {tools_err}",
            feedback_message=f"▲ Issues detected (Tools): {tools_err}",
        )
    count, ready, missing = tool_counts
    checker = tools_checker or (lambda p: inspect_tools_directory(p, count, ready, missing))
    ok, msg = await asyncio.to_thread(checker, norm_tools or "")
    clean_msg = _strip_leading_status_glyph(msg)
    if ok:
        is_warn = "missing on PATH" in msg
        return TabDiagnosticResult(
            tab_id=tab_id,
            ok=True,
            level="warn" if is_warn else "ok",
            tab_banner_class="status_warn" if is_warn else "status_ok",
            tab_message=msg,
            feedback_message=f"▲ {clean_msg}" if is_warn else f"● {clean_msg}",
        )
    return TabDiagnosticResult(
        tab_id=tab_id,
        ok=False,
        level="error",
        tab_banner_class="status_error",
        tab_message=f"▲ {msg}",
        feedback_message=f"▲ Issues detected (Tools): {clean_msg}",
    )
