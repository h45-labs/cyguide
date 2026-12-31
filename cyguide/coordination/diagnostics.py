"""Environment and dependency diagnostic checks for CyGuide."""

import asyncio
import os
import platform
import shutil
import sys
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import TYPE_CHECKING, Any, Dict, List, Optional, Tuple

import httpx

if TYPE_CHECKING:
    from ether import ToolRegistry

from ether import GraphStore

from cyguide.common import is_placeholder_key
from cyguide.common.preferences import PreferencesStore
from cyguide.coordination.ether.discovery import load_registry, lookup_tool
from cyguide.coordination.ether.discovery import tool_names as registered_names
from cyguide.paths import get_default_db_path


def _normalize_ollama_url(raw_url: Optional[str]) -> str:
    """Normalize Ollama base URL with scheme fallback and stripped trailing slashes."""
    url = (raw_url or "").strip().rstrip("/")
    if not url:
        return "http://localhost:11434"
    lower = url.lower()
    if not (lower.startswith("http://") or lower.startswith("https://")):
        url = f"http://{url}"
    return url


INSTALLATION_HINTS: Dict[str, str] = {
    "nmap": "sudo apt install nmap  (or: brew install nmap)",
    "gobuster": "sudo apt install gobuster  (or: go install github.com/OJ/gobuster/v3@v3.6.0)",
    "nikto": "sudo apt install nikto  (or: brew install nikto)",
    "subfinder": "go install -v github.com/projectdiscovery/subfinder/v2/cmd/subfinder@v2.6.6",
    "whois": "sudo apt install whois  (or: brew install whois)",
    "dnspython": "pip install dnspython",
    "ffuf": "sudo apt install ffuf  (or: go install github.com/ffuf/ffuf/v2@latest)",
    "nuclei": "sudo apt install nuclei  (or: go install -v github.com/projectdiscovery/nuclei/v3/cmd/nuclei@latest)",
    "searchsploit": "sudo apt install exploitdb  (or: git clone https://gitlab.com/exploit-database/exploitdb.git /opt/exploitdb)",
    "sqlmap": "sudo apt install sqlmap  (or: brew install sqlmap)",
    "nxc": "pipx install netexec  (or: sudo apt install netexec)",
    "netexec": "pipx install netexec  (or: sudo apt install netexec)",
}


@dataclass
class DiagnosticCheck:
    name: str
    category: str
    status: str  # "ok", "warning", "error", "info"
    message: str
    details: Optional[Dict[str, Any]] = None


@dataclass
class DiagnosticReport:
    timestamp: str = field(default_factory=lambda: datetime.now(UTC).isoformat())
    system_info: Dict[str, Any] = field(default_factory=dict)
    checks: List[DiagnosticCheck] = field(default_factory=list)
    healthy: bool = True
    tool_counts: Dict[str, int] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "system_info": self.system_info,
            "healthy": self.healthy,
            "tool_counts": self.tool_counts,
            "checks": [asdict(c) for c in self.checks],
        }


class DiagnosticEngine:
    """The deep module managing environmental health auditing, tool availability checks,

    database integrity validation, and explainer connectivity probing.
    """

    def __init__(
        self,
        db_path: Optional[str] = None,
        tools_dir: Optional[str] = None,
        data_dir: Optional[str] = None,
    ):
        self.data_dir = data_dir
        self.db_path = db_path or get_default_db_path(data_dir)
        self.tools_dir = tools_dir

    async def run(self) -> DiagnosticReport:
        """Run all diagnostic check suites and compile the consolidated diagnostic report."""
        report = DiagnosticReport()
        self._check_system(report)
        self._check_logs(report)
        self._check_tools(report)
        await asyncio.gather(
            self._check_database(report),
            self._check_explainer(report),
        )
        return report

    def _check_system(self, report: DiagnosticReport) -> None:
        """Evaluate Python runtime version and Textual UI dependencies."""
        py_version = sys.version_info
        py_version_str = f"{py_version.major}.{py_version.minor}.{py_version.micro}"
        report.system_info = {
            "python_version": py_version_str,
            "platform": platform.platform(),
            "executable": sys.executable,
        }

        if py_version >= (3, 11):
            report.checks.append(
                DiagnosticCheck(
                    name="Python Version",
                    category="System",
                    status="ok",
                    message=f"Python {py_version_str} (>= 3.11 requirement satisfied)",
                )
            )
        else:
            report.checks.append(
                DiagnosticCheck(
                    name="Python Version",
                    category="System",
                    status="error",
                    message=f"Python {py_version_str} is below minimum requirement 3.11",
                )
            )
            report.healthy = False

        try:
            import textual

            report.checks.append(
                DiagnosticCheck(
                    name="Textual TUI Framework",
                    category="System",
                    status="ok",
                    message=f"Textual v{textual.__version__} installed",
                )
            )
        except Exception as e:
            report.checks.append(
                DiagnosticCheck(
                    name="Textual TUI Framework",
                    category="System",
                    status="error",
                    message=f"Failed to import textual: {str(e)}",
                )
            )
            report.healthy = False

    def _check_logs(self, report: DiagnosticReport) -> None:
        """Verify centralized system logging and check for recent fatal crashes."""
        from cyguide.common.logging import get_recent_crash_summary
        from cyguide.paths import get_default_logs_dir, get_system_log_path

        data_dir = self.data_dir or (
            os.path.dirname(os.path.abspath(self.db_path)) if self.db_path != ":memory:" else None
        )
        logs_dir = get_default_logs_dir(data_dir)
        log_file = get_system_log_path(data_dir)

        is_writable = os.path.exists(logs_dir) and os.access(logs_dir, os.W_OK)
        if is_writable:
            report.checks.append(
                DiagnosticCheck(
                    name="Diagnostic Logs Directory",
                    category="System",
                    status="ok",
                    message=f"Logs directory '{logs_dir}' is writable",
                )
            )
        else:
            report.checks.append(
                DiagnosticCheck(
                    name="Diagnostic Logs Directory",
                    category="System",
                    status="warning",
                    message=f"Logs directory '{logs_dir}' is not writable",
                )
            )

        crash = get_recent_crash_summary(data_dir)
        if crash:
            report.checks.append(
                DiagnosticCheck(
                    name="Recent Crash Audit",
                    category="System",
                    status="warning",
                    message=f"Recent crash recorded [{crash['timestamp']}]: {crash['summary']} (inspect via 'cyg logs --crashes')",
                    details=crash,
                )
            )
        else:
            report.checks.append(
                DiagnosticCheck(
                    name="Recent Crash Audit",
                    category="System",
                    status="ok",
                    message=f"No recent crashes recorded in system log ({log_file})",
                )
            )

    async def _check_database(self, report: DiagnosticReport) -> None:
        """Verify storage directory write permissions and SQLite schema integrity."""
        db_dir = (
            os.path.dirname(os.path.abspath(self.db_path)) if self.db_path != ":memory:" else None
        )
        if db_dir:
            os.makedirs(db_dir, exist_ok=True)
            is_writable = os.access(db_dir, os.W_OK)
            if is_writable:
                report.checks.append(
                    DiagnosticCheck(
                        name="Storage Directory",
                        category="Database",
                        status="ok",
                        message=f"Directory '{db_dir}' is writable",
                    )
                )
            else:
                report.checks.append(
                    DiagnosticCheck(
                        name="Storage Directory",
                        category="Database",
                        status="error",
                        message=f"Directory '{db_dir}' is not writable",
                    )
                )
                report.healthy = False

        store = GraphStore(self.db_path)
        try:
            await store.initialize()
            integrity_status, tables = await store.check_integrity()

            if integrity_status == "ok":
                report.checks.append(
                    DiagnosticCheck(
                        name="SQLite Integrity",
                        category="Database",
                        status="ok",
                        message=f"Database '{self.db_path}' integrity verified ({len(tables)} tables present)",
                        details={"tables": tables},
                    )
                )
            else:
                report.checks.append(
                    DiagnosticCheck(
                        name="SQLite Integrity",
                        category="Database",
                        status="error",
                        message=f"Database integrity check failed: {integrity_status}",
                    )
                )
                report.healthy = False
        except Exception as e:
            report.checks.append(
                DiagnosticCheck(
                    name="SQLite Database",
                    category="Database",
                    status="error",
                    message=f"Failed to connect to database '{self.db_path}': {str(e)}",
                )
            )
            report.healthy = False
        finally:
            await store.close()

    def _check_tools(self, report: DiagnosticReport) -> None:
        """Inspect all registered security tool adapters and executable PATH binaries."""
        registry = load_registry(self.tools_dir)
        tool_names = registered_names(registry)

        installed_count = 0
        total_tools = len(tool_names)

        for name in tool_names:
            tool_data = lookup_tool(registry, name)
            adapter = tool_data.get("adapter") if tool_data else None
            manifest = tool_data.get("manifest") if tool_data else None
            description = manifest.meta.description if manifest else ""

            is_installed = False
            if adapter:
                try:
                    is_installed = adapter.validate_install()
                except Exception:
                    is_installed = False

            target_bin = (
                manifest.meta.binary if manifest and getattr(manifest, "meta", None) else name
            )
            binary_path = shutil.which(target_bin)

            if is_installed:
                installed_count += 1
                binary_label = (
                    binary_path
                    if binary_path
                    else ("Python module" if name == "dnspython" else "PATH")
                )
                report.checks.append(
                    DiagnosticCheck(
                        name=f"Tool: {name}",
                        category="Tools",
                        status="ok",
                        message=f"Installed at {binary_label}",
                        details={"description": description, "binary": binary_path},
                    )
                )
            else:
                hint = INSTALLATION_HINTS.get(
                    name, f"Install '{name}' using your system package manager."
                )
                report.checks.append(
                    DiagnosticCheck(
                        name=f"Tool: {name}",
                        category="Tools",
                        status="warning",
                        message=f"Not found in PATH. Install hint: {hint}",
                        details={"description": description, "install_hint": hint},
                    )
                )

        report.tool_counts = {
            "installed": installed_count,
            "total": total_tools,
            "missing": total_tools - installed_count,
        }

    def _resolve_saved_cloud_profile(self, settings: Dict[str, Any]) -> Optional[Dict[str, str]]:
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
                provider = str(
                    selected.get("provider") or settings.get("api_type") or "openai"
                ).strip()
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

    async def _check_explainer(self, report: DiagnosticReport) -> None:
        """Verify local Ollama service connectivity and configured Cloud API credentials."""
        prefs = PreferencesStore(data_dir=self.data_dir, db_path=self.db_path)
        settings = prefs.all()
        ollama_url = _normalize_ollama_url(settings.get("ollama_base_url"))

        # Ollama check
        try:
            async with httpx.AsyncClient(timeout=httpx.Timeout(0.25, connect=0.1)) as client:
                resp = await client.get(f"{ollama_url}/api/tags")
                if resp.status_code == 200:
                    models = [m.get("name") for m in resp.json().get("models", []) if m.get("name")]
                    model_preview = f": {', '.join(models[:3])}" if models else ""
                    report.checks.append(
                        DiagnosticCheck(
                            name="Ollama Local LLM",
                            category="Explainer",
                            status="ok",
                            message=(
                                f"Connected to Ollama at {ollama_url} "
                                f"({len(models)} models available{model_preview})"
                            ),
                            details={"models": models, "base_url": ollama_url},
                        )
                    )
                else:
                    report.checks.append(
                        DiagnosticCheck(
                            name="Ollama Local LLM",
                            category="Explainer",
                            status="info",
                            message=(
                                f"Ollama at {ollama_url} returned HTTP {resp.status_code} "
                                "(optional backend)"
                            ),
                            details={"base_url": ollama_url, "status_code": resp.status_code},
                        )
                    )
        except Exception:
            report.checks.append(
                DiagnosticCheck(
                    name="Ollama Local LLM",
                    category="Explainer",
                    status="info",
                    message=f"Ollama service is not running on {ollama_url} (optional backend)",
                    details={"base_url": ollama_url},
                )
            )

        # Cloud API Keys check (saved settings/profiles first, then environment fallback)
        saved_profile = self._resolve_saved_cloud_profile(settings)
        if saved_profile:
            if saved_profile["source"] == "cloud_keys":
                message = (
                    f"Saved cloud profile '{saved_profile['profile']}' configured "
                    f"(provider={saved_profile['provider']}, model={saved_profile['model']})"
                )
            else:
                message = (
                    "Saved cloud settings configured "
                    f"(provider={saved_profile['provider']}, model={saved_profile['model']})"
                )
            report.checks.append(
                DiagnosticCheck(
                    name="Cloud LLM Keys",
                    category="Explainer",
                    status="ok",
                    message=message,
                    details=saved_profile,
                )
            )
            return

        env_cyguide_key = (os.getenv("CYGUIDE_API_KEY") or "").strip()
        if env_cyguide_key and not is_placeholder_key(env_cyguide_key):
            provider = os.getenv("CYGUIDE_API_TYPE") or settings.get("api_type") or "openai"
            model = os.getenv("CYGUIDE_API_MODEL") or settings.get("api_model") or "gpt-4o"
            report.checks.append(
                DiagnosticCheck(
                    name="Cloud LLM Keys",
                    category="Explainer",
                    status="ok",
                    message=f"CYGUIDE_API_KEY set (provider={provider}, model={model})",
                    details={
                        "source": "env",
                        "env_var": "CYGUIDE_API_KEY",
                        "provider": provider,
                        "model": model,
                    },
                )
            )
        else:
            cloud_keys = [
                "GROQ_API_KEY",
                "OPENAI_API_KEY",
                "ANTHROPIC_API_KEY",
                "OPENROUTER_API_KEY",
                "GROK_API_KEY",
                "GEMINI_API_KEY",
            ]
            configured_keys = [
                k for k in cloud_keys if (v := os.getenv(k)) and not is_placeholder_key(v)
            ]
            if configured_keys:
                report.checks.append(
                    DiagnosticCheck(
                        name="Cloud LLM Keys",
                        category="Explainer",
                        status="ok",
                        message=f"Configured API keys: {', '.join(configured_keys)}",
                        details={"source": "env", "env_vars": configured_keys},
                    )
                )
            else:
                report.checks.append(
                    DiagnosticCheck(
                        name="Cloud LLM Keys",
                        category="Explainer",
                        status="info",
                        message=(
                            "No cloud LLM credentials configured in settings or environment "
                            "(optional backend)"
                        ),
                    )
                )

    @staticmethod
    def format_terminal_report(report: DiagnosticReport) -> str:
        """Format the diagnostic report for terminal display."""
        lines = []
        lines.append("=" * 68)
        lines.append("  [+]  CYGUIDE SYSTEM & ENVIRONMENT DIAGNOSTICS")
        lines.append("=" * 68)
        lines.append(f"  Timestamp : {report.timestamp}")
        lines.append(f"  Platform  : {report.system_info.get('platform', 'unknown')}")
        lines.append(
            f"  Python    : {report.system_info.get('python_version', 'unknown')} ({report.system_info.get('executable', '')})"
        )
        lines.append("-" * 68)

        # Group by category
        categories = ["System", "Database", "Tools", "Explainer"]
        for cat in categories:
            cat_checks = [c for c in report.checks if c.category == cat]
            if not cat_checks:
                continue

            header_icon = {
                "System": "[SYS]",
                "Database": "[DB] ",
                "Tools": "[TOOL]",
                "Explainer": "[AI] ",
            }.get(cat, "[*]  ")

            lines.append(f"\n{header_icon} {cat.upper()}")
            for c in cat_checks:
                if c.status == "ok":
                    badge = "[✓]"
                elif c.status == "warning":
                    badge = "[!]"
                elif c.status == "error":
                    badge = "[✗]"
                else:
                    badge = "[-]"
                lines.append(f"  {badge:<4} {c.name:<24} : {c.message}")

        lines.append("\n" + "=" * 68)
        tool_stat = f"{report.tool_counts.get('installed', 0)}/{report.tool_counts.get('total', 0)} security tools installed"
        if report.healthy:
            lines.append(f"  STATUS: HEALTHY ({tool_stat})")
        else:
            lines.append(f"  STATUS: ATTENTION REQUIRED ({tool_stat})")
        lines.append("=" * 68)

        return "\n".join(lines)

    @staticmethod
    def check_tool_health(registry: "ToolRegistry") -> Dict[str, Dict[str, Any]]:
        """Check health and installation status of all tools in the registry."""
        health: Dict[str, Dict[str, Any]] = {}

        # 1. Capture load errors
        for name, err in registry.load_errors.items():
            health[name] = {
                "status": "error",
                "healthy": False,
                "message": f"Plugin load error: {err}",
                "binary": None,
                "hint": "Check tool manifest and adapter implementation",
            }

        # 2. Check registered tools
        for name in registered_names(registry):
            if name in health:
                continue
            tool_data = lookup_tool(registry, name)
            adapter = tool_data.get("adapter") if tool_data else None
            manifest = tool_data.get("manifest") if tool_data else None

            is_installed = False
            if adapter:
                try:
                    is_installed = adapter.validate_install()
                except Exception:
                    is_installed = False
            if not is_installed:
                is_installed = shutil.which(name) is not None

            target_bin = (
                manifest.meta.binary if manifest and getattr(manifest, "meta", None) else name
            )
            binary_path = shutil.which(target_bin) if is_installed else None
            hint = INSTALLATION_HINTS.get(
                name, f"Install '{name}' using your system package manager."
            )

            if is_installed:
                binary_label = (
                    binary_path
                    if binary_path
                    else ("Python module" if name == "dnspython" else "PATH")
                )
                health[name] = {
                    "status": "ok",
                    "healthy": True,
                    "message": f"Installed ({binary_label})",
                    "binary": binary_path,
                    "hint": None,
                }
            else:
                health[name] = {
                    "status": "missing",
                    "healthy": False,
                    "message": "Not installed (missing from PATH)",
                    "binary": None,
                    "hint": hint,
                }

        return health

    @staticmethod
    def validate_db_path(path: str) -> Tuple[bool, str]:
        """Validate database path writability and basic SQLite integrity synchronously."""
        import sqlite3

        expanded = os.path.abspath(os.path.expanduser(path.strip()))
        parent = os.path.dirname(expanded)
        if parent:
            try:
                os.makedirs(parent, exist_ok=True)
            except Exception as e:
                return False, f"Cannot create database directory {parent}: {e}"
        try:
            if os.path.exists(expanded):
                with open(expanded, "a+b"):
                    pass
            else:
                with open(expanded, "wb"):
                    pass
            conn = sqlite3.connect(expanded)
            conn.execute("PRAGMA quick_check;")
            conn.close()
            size_kb = os.path.getsize(expanded) / 1024
            return True, f"Database path valid & writable ({size_kb:.1f} KB at {expanded})"
        except Exception as e:
            return False, f"Database test failed: {e}"


# Module-level convenience functions
async def run_diagnostics(
    db_path: Optional[str] = None,
    tools_dir: Optional[str] = None,
    data_dir: Optional[str] = None,
) -> DiagnosticReport:
    return await DiagnosticEngine(db_path=db_path, tools_dir=tools_dir, data_dir=data_dir).run()
