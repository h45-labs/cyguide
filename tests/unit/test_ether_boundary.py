"""Pin the SDK exceptions documented in the CyGuide architecture."""

import ast
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2] / "cyguide"
JOB_TYPES = {"ether.schemas.power.JobStatus", "ether.schemas.power.JobStatusEnum"}
STORE = "ether.GraphStore"
SESSION = "ether.ExecutionSession"
REGISTRY = "ether.ToolRegistry"

ALLOWED = {
    "common/__init__.py": {
        f"ether.common.algorithms.{name}"
        for name in ("BloomFilter", "DisjointSet", "IPRadixTrie", "MinHash", "knapsack_01")
    },
    "coordination/diagnostics.py": {STORE, REGISTRY},
    "coordination/session.py": {STORE, SESSION, REGISTRY},
    "coordination/workspace_repository.py": {STORE, SESSION},
    "coordination/reporter.py": {STORE},
    "coordination/power_facade.py": JOB_TYPES
    | {
        STORE,
        SESSION,
        REGISTRY,
        "ether.ActionGateway",
        "ether.Executor",
        "ether.GatePolicy",
        "ether.GraphAnalyticsEngine",
        "ether.sanitize_subprocess_env",
        "ether.core.session.CommandRunner",
        "ether.core.session.TerminalSuspendContext",
        "ether.gateway.network.get_lhost_info",
        "ether.schemas.power.ActionRequest",
        "ether.schemas.power.WorkspaceContext",
    },
    "pedagogy/context_builder.py": {
        STORE,
        SESSION,
        "ether.ActionGateway",
        "ether.BaseFinding",
        "ether.schemas.power.WorkspaceContext",
    },
    "pedagogy/learning.py": {STORE, SESSION, REGISTRY, "ether.schemas.power.CallerIdentity"},
    "ui/screens/power.py": JOB_TYPES,
    "ui/widgets/power.py": JOB_TYPES,
}


@pytest.mark.tier0
def test_ether_imports_stay_at_documented_boundaries():
    violations = []
    for path in ROOT.rglob("*.py"):
        name = path.relative_to(ROOT).as_posix()
        if name.startswith("coordination/ether/"):
            continue
        for node in ast.walk(ast.parse(path.read_text())):
            if isinstance(node, ast.ImportFrom) and not node.level:
                imports = [f"{node.module}.{item.name}" for item in node.names]
            elif isinstance(node, ast.Import):
                imports = [item.name for item in node.names]
            else:
                continue
            for symbol in imports:
                if symbol.split(".")[0] == "ether" and symbol not in ALLOWED.get(name, set()):
                    violations.append(f"{name}:{node.lineno} {symbol}")
    assert not violations, violations
