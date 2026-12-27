"""Hermetic discovery and preflight contracts."""

from types import SimpleNamespace

import pytest

from cyguide.coordination.ether.discovery import (
    Preflight,
    check_installations,
    get_learning_recipes,
    get_tool_target_guidance,
    learning_tools,
    lookup_tool,
)

pytestmark = pytest.mark.fast


def test_optional_learning_metadata():
    manifest = SimpleNamespace(
        meta=SimpleNamespace(name="demo", category="Lab", one_line_summary="Sample")
    )
    registry = SimpleNamespace(
        list_tools=lambda: ["demo", "absent"],
        get_tool=lambda name: {"manifest": manifest} if name == "demo" else None,
    )
    assert lookup_tool(registry, "absent") is None
    assert list(learning_tools(registry, "sample")) == [("demo", manifest)]
    assert get_learning_recipes(manifest) == []
    manifest.learning = SimpleNamespace(flags=[{"flag": "--example"}])
    assert list(learning_tools(registry, "example")) == [("demo", manifest)]
    manifest.modes = {"learning": False}
    assert list(learning_tools(registry, "")) == []


def test_installation_check_uses_summary_without_loading_adapters():
    registry = SimpleNamespace(
        list_tools=lambda: ["demo"],
        get_tool_summary=lambda name, include_profiles: (
            {"binary": "demo", "installed": False} if name == "demo" else None
        ),
    )
    assert check_installations(registry) == {"demo": {"binary": "demo", "installed": False}}
    assert check_installations(registry, "unknown") == {}


def test_preflight_blocks_missing_tool_and_preserves_remedy():
    preflight = Preflight(SimpleNamespace())
    report = preflight.verify("", "example.test")
    assert report.issues[0].severity == "error"
    assert preflight.quick_check("demo", "", "sudo")
    issue = SimpleNamespace(remedy_action="remove_sudo", remedy_payload=None)
    target, flags, feedback = preflight.apply_remedy(issue, "example.test", "sudo --help")
    assert (target, flags) == ("example.test", "--help")
    assert feedback


def test_tool_cli_without_curriculum(capsys):
    import json

    from cyguide.cli.commands.tool import handle_tool
    from cyguide.cli.context import EXIT_MISSING_DEP, EXIT_SUCCESS

    meta = SimpleNamespace(name="demo", binary="demo", description="Example")
    manifest = SimpleNamespace(meta=meta, input={}, output={})
    registry = SimpleNamespace(
        list_tools=lambda: ["demo"],
        get_tool=lambda name: {
            "manifest": manifest,
            "adapter": SimpleNamespace(validate_install=lambda: False),
        },
        get_tool_summary=lambda name, include_profiles: {"binary": "demo", "installed": False},
    )
    context = SimpleNamespace(is_json=True, get_tool_registry=lambda: registry)
    args = SimpleNamespace(tool_action="list", tool_name="demo")
    assert handle_tool(args, context) == EXIT_SUCCESS
    assert json.loads(capsys.readouterr().out)[0]["recipes_count"] == 0
    args.tool_action = "info"
    assert handle_tool(args, context) == EXIT_SUCCESS
    assert json.loads(capsys.readouterr().out)["recipes"] == []
    args.tool_action = "check"
    assert handle_tool(args, context) == EXIT_MISSING_DEP
    assert json.loads(capsys.readouterr().out)["all_installed"] is False


def test_guidance_uses_supplied_registry():
    manifest = SimpleNamespace(
        meta=SimpleNamespace(description="Demo lesson"), input={"target_types": ["domain"]}
    )
    registry = SimpleNamespace(get_tool=lambda name: {"manifest": manifest})
    assert "Demo lesson" in get_tool_target_guidance("demo", registry)
