"""Security tool ecosystem inspection and validation CLI command handler."""

from typing import Any

from cyguide.cli.context import (
    EXIT_MISSING_DEP,
    EXIT_SUCCESS,
    EXIT_USAGE_ERROR,
    CliContext,
)
from cyguide.cli.formatters import (
    print_error,
    print_info,
    print_json,
    print_success,
    print_table,
)
from cyguide.coordination.ether.discovery import check_installations, describe_tool, list_tools


def handle_tool(args: Any, context: CliContext) -> int:
    """Route tool subcommands."""
    subaction = getattr(args, "tool_action", None)
    if not subaction:
        print_error("Missing tool action. Use: list, check, or info.")
        return EXIT_USAGE_ERROR

    registry = context.get_tool_registry()

    if subaction == "list":
        return _tool_list(registry, context)
    elif subaction == "check":
        return _tool_check(args, registry, context)
    elif subaction == "info":
        return _tool_info(args, registry, context)
    else:
        print_error(f"Unknown tool action: {subaction}")
        return EXIT_USAGE_ERROR


def _tool_list(registry, context: CliContext) -> int:
    """List all registered tools and their installation status."""
    tool_items = list_tools(registry)

    if context.is_json:
        print_json(tool_items)
        return EXIT_SUCCESS

    if not tool_items:
        print_info("No security tool plugins discovered.")
        return EXIT_SUCCESS

    rows = []
    for item in tool_items:
        status_str = "Installed" if item["installed"] else "Missing"
        rows.append(
            [
                item["name"],
                item["version"],
                item["binary"],
                status_str,
                str(item["recipes_count"]),
                item["description"][:45] + ("..." if len(item["description"]) > 45 else ""),
            ]
        )

    print_table(
        title="Discovered Security Tool Plugins",
        columns=[
            ("Tool", "cyan"),
            ("Version", "white"),
            ("Binary", "dim"),
            ("Status", "none"),
            ("Recipes", "yellow"),
            ("Description", "dim"),
        ],
        rows=rows,
    )
    return EXIT_SUCCESS


def _tool_check(args: Any, registry, context: CliContext) -> int:
    """Check binary availability for one or all tools. Returns 127 if missing."""
    target_tool = getattr(args, "tool_name", None)
    results = check_installations(registry, target_tool)
    if target_tool and not results:
        print_error(f"Tool '{target_tool}' is not registered.")
        return EXIT_USAGE_ERROR
    all_installed = all(result["installed"] for result in results.values())

    if context.is_json:
        print_json({"all_installed": all_installed, "tools": results})
        return EXIT_SUCCESS if all_installed else EXIT_MISSING_DEP

    rows = []
    for name, res in results.items():
        status_str = "Available" if res["installed"] else "Missing (127)"
        rows.append([name, res["binary"], status_str])

    print_table(
        title="Tool Binary Installation Check",
        columns=[
            ("Tool", "cyan"),
            ("Expected Binary", "white"),
            ("Status", "none"),
        ],
        rows=rows,
    )

    if not all_installed:
        print_error("One or more required tool binaries are missing from PATH.")
        return EXIT_MISSING_DEP

    print_success("All checked tool binaries are installed and available.")
    return EXIT_SUCCESS


def _tool_info(args: Any, registry, context: CliContext) -> int:
    """Display comprehensive metadata and recipes for a specific tool."""
    tool_name = args.tool_name
    info = describe_tool(registry, tool_name)
    if not info:
        print_error(f"Tool '{tool_name}' not found.")
        return EXIT_USAGE_ERROR

    recipes = info["recipes"]
    if context.is_json:
        print_json({**info, "recipes": [r.model_dump() for r in recipes]})
        return EXIT_SUCCESS

    print_info(f"Tool: {info['name']} (v{info['version']})")
    print_info(f"Description: {info['description']}")
    print_info(
        f"Binary: {info['binary']} | Status: {'Installed' if info['installed'] else 'Missing'}"
    )
    print_info(f"Accepts: {', '.join(info['accepts']) or 'None'}")
    print_info(f"Emits: {', '.join(info['emits']) or 'None'}")

    recipe_rows = []
    for r in recipes:
        wire = (
            getattr(r.theory, "packet_wire_summary", r.description) if r.theory else r.description
        )
        flags_str = " ".join(r.flags) if r.flags else ""
        recipe_rows.append(
            [
                r.name,
                getattr(r, "difficulty", "Beginner"),
                flags_str,
                wire[:50],
            ]
        )

    print_table(
        title=f"Curriculum Recipes for {info['name']}",
        columns=[
            ("Recipe Name", "cyan"),
            ("Difficulty", "yellow"),
            ("Flags", "white"),
            ("Summary", "dim"),
        ],
        rows=recipe_rows,
    )
    return EXIT_SUCCESS
