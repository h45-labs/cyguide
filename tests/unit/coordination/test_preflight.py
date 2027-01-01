"""Unit and workflow tests for preflight dependency, asset, and parameter verification."""

import shlex
from types import SimpleNamespace
from typing import Optional

import pytest
from ether.gateway.preflight import PreflightVerifier
from ether.gateway.scope import EngagementScope
from ether.registry.registry import ToolRegistry

from cyguide.ui.screens.preflight_modal import PreflightModal


class FakeToolAdapter:
    def __init__(self, name: str, is_installed: bool = True, binary: Optional[str] = None):
        self.name = name
        self._installed = is_installed
        self.binary = binary or name

    def validate_install(self) -> bool:
        return self._installed


from functools import lru_cache


@lru_cache(maxsize=1)
def _cached_tool_catalog() -> ToolRegistry:
    registry = ToolRegistry()
    registry.load_tools()
    return registry


class FakeRegistry:
    def __init__(self, tools: dict | None = None):
        self.catalog = _cached_tool_catalog()
        self._tools = (
            tools
            if tools is not None
            else {name: FakeToolAdapter(name) for name in self.catalog.tools}
        )

    def get_tool(self, name: str):
        if name in self._tools:
            return {"adapter": self._tools[name], "manifest": self.catalog.tools[name]["manifest"]}
        return None


def lab_verifier(registry=None, **kwargs):
    return PreflightVerifier(
        registry=registry,
        scope=EngagementScope(allow_loopback=True),
        dns_resolver=lambda _: ["192.0.2.1"],
        **kwargs,
    )


def test_preflight_missing_tool():
    verifier = lab_verifier()
    report = verifier.verify(tool_name="", target="127.0.0.1")
    assert not report.is_valid
    assert any(
        i.category == "binary" and "No security tool selected" in i.title for i in report.errors
    )


def test_preflight_binary_missing_provides_install_hint():
    fake_adapter = FakeToolAdapter("gobuster", is_installed=False)
    registry = FakeRegistry({"gobuster": fake_adapter})
    verifier = lab_verifier(registry=registry)

    report = verifier.verify(tool_name="gobuster", target="http://127.0.0.1:8888")
    assert not report.is_valid
    binary_errors = [i for i in report.errors if i.category == "binary"]
    assert len(binary_errors) == 1
    assert "gobuster" in binary_errors[0].title
    assert "apt install gobuster" in binary_errors[0].remediation_hint
    assert binary_errors[0].can_auto_remedy
    assert binary_errors[0].remedy_action == "copy_install_command"


def test_preflight_dnspython_always_valid():
    verifier = lab_verifier()
    report = verifier.verify(tool_name="dnspython", target="example.com")
    assert not any(i.category == "binary" for i in report.issues)


def test_preflight_empty_target_and_remedy():
    fake_adapter = FakeToolAdapter("nmap", is_installed=True)
    registry = FakeRegistry({"nmap": fake_adapter})
    verifier = lab_verifier(registry=registry)

    report = verifier.verify(tool_name="nmap", target="")
    assert not report.is_valid
    target_errors = [i for i in report.errors if i.category == "target"]
    assert len(target_errors) == 1
    assert target_errors[0].can_auto_remedy
    assert target_errors[0].remedy_action == "set_default_target"

    # Apply remedy
    new_target, new_flags, feedback = verifier.apply_remedy(
        target_errors[0], target="", flags="-sV"
    )
    assert new_target == "127.0.0.1"
    assert "127.0.0.1" in feedback


def test_preflight_unexpanded_placeholder_variable():
    verifier = lab_verifier()
    report = verifier.verify(tool_name="nmap", target="$TARGET")
    assert not report.is_valid
    assert any("Unexpanded variable placeholder" in i.title for i in report.errors)


def test_preflight_web_tool_missing_http_scheme():
    fake_adapter = FakeToolAdapter("gobuster", is_installed=True)
    registry = FakeRegistry({"gobuster": fake_adapter})
    verifier = lab_verifier(registry=registry)

    report = verifier.verify(tool_name="gobuster", target="192.168.1.100")
    assert not report.is_valid
    scheme_errors = [i for i in report.errors if i.category == "target"]
    assert len(scheme_errors) == 1
    assert "requires an HTTP/HTTPS URL" in scheme_errors[0].title
    assert scheme_errors[0].can_auto_remedy

    # Apply remedy
    new_target, _, feedback = verifier.apply_remedy(
        scheme_errors[0], target="192.168.1.100", flags=""
    )
    assert new_target == "http://192.168.1.100"
    assert "Updated target to" in feedback


def test_preflight_network_tool_with_url_warning():
    fake_adapter = FakeToolAdapter("nmap", is_installed=True)
    registry = FakeRegistry({"nmap": fake_adapter})
    verifier = lab_verifier(registry=registry)

    report = verifier.verify(tool_name="nmap", target="https://192.168.1.50:8443/login")
    assert report.is_valid  # Warnings are non-blocking
    assert report.has_warnings
    warns = [i for i in report.warnings if i.category == "target"]
    assert len(warns) == 1
    assert "expects a host or IP" in warns[0].title

    # Apply remedy
    new_target, _, feedback = verifier.apply_remedy(
        warns[0], target="https://192.168.1.50:8443/login", flags=""
    )
    assert new_target == "192.168.1.50"
    assert "Stripped URL scheme" in feedback


def test_preflight_sudo_ban_in_learning_mode():
    verifier = lab_verifier()
    report = verifier.verify(tool_name="nmap", target="127.0.0.1", flags="sudo -sS -Pn")
    assert not report.is_valid
    sec_errors = [
        i for i in report.errors if i.category == "security" and i.remedy_action == "remove_sudo"
    ]
    assert len(sec_errors) == 1
    assert "sudo" in sec_errors[0].title.lower()

    # Apply remedy
    _, new_flags, feedback = verifier.apply_remedy(
        sec_errors[0], target="127.0.0.1", flags="sudo -sS -Pn"
    )
    assert "sudo" not in new_flags
    assert new_flags == "-sS -Pn"


def test_preflight_ssrf_blocked_metadata_target():
    verifier = lab_verifier()
    report = verifier.verify(tool_name="nmap", target="169.254.169.254")
    assert not report.is_valid
    sec_errors = [i for i in report.errors if i.category == "security"]
    assert any("blocked by security policy" in i.title for i in sec_errors)


def test_preflight_missing_wordlist_and_recovery(tmp_path):
    verifier = lab_verifier(
        FakeRegistry({"gobuster": FakeToolAdapter("gobuster")}), wordlists_dir=str(tmp_path)
    )
    target = "http://127.0.0.1:8888"
    path = tmp_path / "fixture.txt"
    flags = f"-w {path}"
    report = verifier.verify("gobuster", target, flags)
    (issue,) = [i for i in report.errors if i.category == "wordlist"]
    assert not issue.can_auto_remedy
    assert str(path) in issue.title
    path.write_text("sample\n")
    assert verifier.verify("gobuster", target, flags).is_valid

    fallback = verifier.verify("gobuster", target, "-w {wordlist:missing_fixture}")
    assert any(i.category == "wordlist" and "minimal.txt" in i.title for i in fallback.warnings)


def test_preflight_quick_check():
    registry = FakeRegistry({name: FakeToolAdapter(name) for name in ("nmap", "gobuster")})

    def check(name, target, flags):
        return PreflightVerifier.quick_check(name, target, flags, registry=registry)

    assert check("nmap", "127.0.0.1", "sudo -sS") is not None
    assert check("nmap", "", "-sS") is not None
    assert check("nmap", "169.254.169.254", "-sS") is not None
    assert check("gobuster", "192.168.1.1", "dir") is not None
    assert check("nmap", "http://192.168.1.1", "-sV") is not None
    assert check("nmap", "192.168.1.1", "-sV") is None


@pytest.mark.asyncio
async def test_learning_session_preflight_integration(in_memory_store):
    from unittest.mock import MagicMock

    from ether.core.session import ExecutionSession

    from cyguide.pedagogy.learning import LearningSession

    store = in_memory_store
    fake_adapter = FakeToolAdapter("nmap", is_installed=True)
    registry = FakeRegistry({"nmap": fake_adapter})
    execution = ExecutionSession(store, MagicMock(), registry, MagicMock())

    session = LearningSession(store=store, registry=registry, execution=execution)
    session.active_tool = "nmap"
    session.preflight_verifier.dns_resolver = lambda _: ["192.0.2.1"]

    # Preflight check with empty target
    report = session.verify_preflight(target="", flags="-sV")
    assert not report.is_valid
    assert len(report.errors) == 1

    # Apply remedy via session seam
    issue = report.errors[0]
    new_t, new_f, msg = session.apply_preflight_remedy(issue, target="", flags="-sV")
    assert new_t == "scanme.nmap.org"

    # Verify with updated target passes
    report_pass = session.verify_preflight(target=new_t, flags=new_f)
    assert report_pass.is_valid


def test_preflight_modal_remedy_interaction():
    from unittest.mock import MagicMock

    from textual.app import App

    class DummyApp(App):
        pass

    app = DummyApp()
    fake_adapter = FakeToolAdapter("gobuster", is_installed=True)
    registry = FakeRegistry({"gobuster": fake_adapter})
    verifier = lab_verifier(registry=registry)

    # Report with missing scheme
    report = verifier.verify("gobuster", target="127.0.0.1", flags="")
    modal = PreflightModal(
        report=report,
        verifier=verifier,
        active_tool="gobuster",
        initial_target="127.0.0.1",
        initial_flags="",
    )
    modal._app = app
    modal._refresh_ui = MagicMock()

    assert not modal.report.is_valid
    # Trigger remedy for missing scheme
    modal._handle_remedy(0)
    assert modal.current_target == "http://127.0.0.1"
    assert modal.report.is_valid


def test_catalog_default_targets_guidance_and_recipes():
    from ether.gateway.preflight import get_tool_target_guidance

    from cyguide.coordination.ether.discovery import get_learning_recipes
    from cyguide.pedagogy.learning import RecipeBinding

    registry = FakeRegistry()
    assert registry.catalog.tools
    verifier = lab_verifier(registry)
    for name in registry.catalog.tools:
        report = verifier.verify(name, target="")
        (issue,) = [i for i in report.errors if i.category == "target"]
        assert issue.remedy_action == "set_default_target"
        target, flags, _ = verifier.apply_remedy(issue, target="", flags="")
        assert target
        checked = verifier.verify(name, target, flags)
        assert checked.is_valid, (name, checked.errors)
        manifest = registry.catalog.tools[name]["manifest"]
        for index, recipe in enumerate(get_learning_recipes(manifest)):
            resolved = RecipeBinding.resolve(manifest, target, recipe_idx=index)
            checked = verifier.verify(name, target, shlex.join(resolved.flags))
            assert checked.is_valid, (name, recipe.name, checked.errors)

        guidance = get_tool_target_guidance(name, registry)
        assert bool(guidance)
        assert "Target Scope" in guidance
        assert "Permissible & Effective Targets" in guidance
        assert "Strictly Prohibited & Dangerous Targets" in guidance
        assert "Operational Precautions & Ethics" in guidance


@pytest.mark.parametrize(
    ("name", "target", "flags"),
    [
        ("nmap", "192.0.2.1", ["-sV", "{target}"]),
        ("gobuster", "http://192.0.2.1", ["{url}"]),
        ("dnspython", "example.test", ["{domain}"]),
    ],
)
def test_recipe_preflight_validity(name, target, flags):
    from cyguide.pedagogy.learning import RecipeBinding

    registry = FakeRegistry({name: FakeToolAdapter(name)})
    manifest = SimpleNamespace(
        meta=SimpleNamespace(name=name),
        learning=SimpleNamespace(recipes=[SimpleNamespace(flags=flags)]),
    )
    resolved = RecipeBinding.resolve(manifest=manifest, target=target, recipe_idx=0)
    assert resolved.flags == [*flags[:-1], target]
    report = lab_verifier(registry).verify(name, target, shlex.join(resolved.flags))
    assert report.is_valid, report.errors
