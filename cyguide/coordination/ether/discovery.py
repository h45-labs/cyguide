"""Registry discovery and preflight operations absent from Ether.search_tools."""

from collections.abc import Iterator
from inspect import signature
from typing import Any

from ether import ToolRegistry
from ether.gateway.preflight import (
    PreflightIssue,
    PreflightReport,
    PreflightVerifier,
)
from ether.gateway.preflight import (
    get_tool_target_guidance as _guidance,
)
from ether.registry.adapter import clear_binary_cache
from ether.registry.manifest import Manifest


def lookup_tool(registry: ToolRegistry, name: str) -> dict[str, Any] | None:
    """Resolve a registered tool, including its lazy adapter."""
    return registry.get_tool(name)


def get_learning_recipes(manifest: Any) -> list[Any]:
    """Legacy learning metadata is optional on SDK manifests."""
    return getattr(getattr(manifest, "learning", None), "recipes", None) or []


def _search_terms(manifest: Manifest) -> Iterator[str]:
    yield manifest.meta.one_line_summary
    yield manifest.meta.category
    for recipe in get_learning_recipes(manifest):
        yield recipe.name
        yield recipe.description or ""
        yield " ".join(getattr(recipe, "flags", None) or [])
    learning = getattr(manifest, "learning", None)
    for flag in getattr(learning, "flags", None) or []:
        yield flag.get("flag", "")
        yield flag.get("explanation", "")


def learning_tools(
    registry: ToolRegistry, query: str, *, extra_matches: frozenset[str] = frozenset()
) -> Iterator[tuple[str, Manifest]]:
    """Include tools without a curriculum unless explicitly excluded by mode."""
    query = query.lower()
    for name in registry.list_tools():
        entry = lookup_tool(registry, name)
        if not entry:
            continue
        manifest = entry["manifest"]
        modes = getattr(manifest, "modes", None)
        if modes is not None and not modes.get("learning"):
            continue
        if (
            (name in extra_matches and not get_learning_recipes(manifest))
            or query in name.lower()
            or any(query in term.lower() for term in _search_terms(manifest))
        ):
            yield name, manifest


def is_installed(registry: ToolRegistry, name: str) -> bool:
    summary = registry.get_tool_summary(name, include_profiles=False)
    return bool(summary and summary["installed"])


def check_installations(
    registry: ToolRegistry, name: str | None = None
) -> dict[str, dict[str, Any]]:
    """Refresh the SDK binary cache only for an explicit installation check."""
    clear_binary_cache()
    results = {}
    for key in [name] if name else sorted(registry.list_tools()):
        summary = registry.get_tool_summary(key, include_profiles=False)
        if summary:
            results[key] = {"binary": summary["binary"], "installed": summary["installed"]}
    return results


def describe_tool(registry: ToolRegistry, name: str) -> dict[str, Any] | None:
    entry = lookup_tool(registry, name)
    if not entry:
        return None
    manifest = entry["manifest"]
    return {
        "name": manifest.meta.name,
        "version": getattr(manifest.meta, "version", "1.0.0"),
        "description": manifest.meta.description,
        "binary": manifest.meta.binary,
        "installed": entry["adapter"].validate_install(),
        "accepts": manifest.input.get("accepts", []) if isinstance(manifest.input, dict) else [],
        "emits": manifest.output.get("produces", manifest.output.get("emits", []))
        if isinstance(manifest.output, dict)
        else [],
        "recipes": get_learning_recipes(manifest),
    }


def list_tools(registry: ToolRegistry) -> list[dict[str, Any]]:
    items = []
    for name in sorted(registry.list_tools()):
        info = describe_tool(registry, name)
        if info:
            items.append(
                {
                    key: info[key]
                    for key in ("name", "version", "description", "binary", "installed")
                }
                | {"recipes_count": len(info["recipes"])}
            )
    return items


def get_tool_target_guidance(tool_name: str, registry: ToolRegistry | None = None) -> str:
    if "registry" in signature(_guidance).parameters:
        return _guidance(tool_name, registry=registry)
    # Ether 0.1.4 can generate guidance only for its bundled registry.
    guidance = _guidance(tool_name)
    entry = lookup_tool(registry, tool_name) if registry else None
    if entry:
        description = entry["manifest"].meta.description
        if description and description not in guidance:
            return f"{description}\n\n{guidance}"
    return guidance


class Preflight:
    """Keep SDK policy defaults and remediation rules in Ether."""

    def __init__(self, registry: ToolRegistry):
        self._verifier = PreflightVerifier(registry=registry)

    def verify(
        self, tool_name: str, target: str, flags: str = "", recipe_idx: int | None = None
    ) -> PreflightReport:
        return self._verifier.verify(
            tool_name=tool_name, target=target, flags=flags, recipe_idx=recipe_idx
        )

    def apply_remedy(
        self, issue: PreflightIssue, target: str, flags: str = ""
    ) -> tuple[str, str, str | None]:
        return self._verifier.apply_remedy(issue=issue, target=target, flags=flags)

    @staticmethod
    def quick_check(tool_name: str, target: str, flags: str = "") -> str | None:
        return PreflightVerifier.quick_check(tool_name, target, flags)


def tool_names(registry: ToolRegistry) -> list[str]:
    return registry.list_tools()


def load_registry(tools_dir: str | None) -> ToolRegistry:
    registry = ToolRegistry(tools_dir=tools_dir)
    registry.load_tools()
    return registry


def expand_assets(token: str) -> str:
    from ether.registry import substitute_wordlist_macros

    return substitute_wordlist_macros(token)[0]


def load_error_count(registry: ToolRegistry) -> int:
    return len(registry.load_errors)
