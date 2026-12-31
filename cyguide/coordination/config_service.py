"""Coordination service for configuration paths, environment defaults, and connectivity probes."""

import os
import time
from typing import Dict, Optional, Tuple

import httpx
from dotenv import dotenv_values, find_dotenv

from cyguide.paths import get_default_db_path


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


def normalize_ollama_url(raw_url: str) -> str:
    """Normalize Ollama base URL ensuring protocol and stripped trailing slashes."""
    url = (raw_url or "http://localhost:11434").strip().rstrip("/")
    if not url.startswith("http://") and not url.startswith("https://"):
        url = f"http://{url}"
    return url


async def check_ollama_status(base_url: str, model: str) -> Tuple[bool, str]:
    """Probe Ollama server tags endpoint to verify connectivity and model readiness."""
    clean_url = normalize_ollama_url(base_url)
    try:
        async with httpx.AsyncClient(timeout=1.5) as client:
            resp = await client.get(f"{clean_url}/api/tags")
            if resp.status_code == 200:
                data = resp.json()
                models = [m.get("name", "").split(":")[0].lower() for m in data.get("models", [])]
                installed_full = [m.get("name", "").lower() for m in data.get("models", [])]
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
            return False, f"▲ Ollama returned HTTP {resp.status_code}"
    except Exception:
        return False, f"▲ Ollama Offline (Cannot connect to {clean_url})"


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
