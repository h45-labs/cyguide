# Contributing to CyGuide: Developer & Plugin Guide

Thank you for your interest in contributing to CyGuide! This guide covers our architectural model, the plugin specification for adding new security tools, our headless-first testing workflow, and code governance policies.

---

## 1. Architectural Philosophy: Smart Adapter / Stupid Framework

CyGuide owns the terminal interface, coordination and pedagogy. [Ether](https://github.com/h45-labs/ether) owns the engine, schemas and tool plugins. For changes to those components use Ether's contributor instructions. Sections 2–5 below describe the legacy bundled layout for historical reference. Follow the [current integration boundary](../developer/ARCHITECTURE.md#ether-integration-boundary) for CyGuide changes.

## 2. Anatomy of a Tool Plugin

Every security tool plugin lives in its own subdirectory under `tools/<tool_name>/` and requires two files:

```text
tools/<tool_name>/
├── __init__.py
├── manifest.toml    # Metadata, execution constraints, and learning recipes
└── adapter.py       # Command generation and stdout parsing logic
```

> [!TIP]
> **Automated Scaffolding & Validation**: You can automatically bootstrap a new adapter and validate existing plugins using the official **[CyGuide DevKit & Agent Skill (`cyguide-devkit`)](https://github.com/h45-labs/cyguide-devkit)**:
> ```bash
> pip install cyguide-devkit
> cyguide-devkit new mytool --target-dir . --category "Web Application Analysis"
> cyguide-devkit validate tools/mytool
> ```

### A. The Declarative Manifest (`manifest.toml`)

The manifest informs CyGuide's registry about tool capabilities, inputs, and outputs:

```toml
[meta]
name = "mytool"
description = "Fast web directory and virtual host scanner"
one_line_summary = "Enumerate endpoints and paths on web targets"
category = "Web Reconnaissance"
categories = ["web", "enumeration"]
binary = "mytool"

[modes]
learning = true
power = true

[input]
accepts = ["network.service", "web.endpoint"]

[output]
produces = ["web.endpoint", "web.vulnerability"]

[learning]
enabled = true

[[learning.recipes]]
name = "Quick Path Discovery"
description = "Scan standard paths on target web server"
flags = ["-u", "$TARGET", "-w", "/usr/share/wordlists/dirb/common.txt"]
```

### B. The Tool Adapter (`adapter.py`)

Adapters inherit from `ToolAdapter` in `cyguide.engine.adapter` and implement three core methods:

```python
import shlex
import shutil
from typing import Any, AsyncIterator, Dict, List
from cyguide.engine.adapter import ToolAdapter
from cyguide.schemas.base import BaseFinding
from cyguide.schemas.web import WebEndpoint


class MyToolAdapter(ToolAdapter):
    def validate_install(self) -> bool:
        """Check if the external CLI binary is available on PATH."""
        return shutil.which("mytool") is not None

    def build_command(self, target: BaseFinding, params: Dict[str, Any]) -> List[str]:
        """Construct the CLI arguments safely as an argument list (preventing shell injection)."""
        raw_flags = params.get("raw_flags", "")
        flag_args = shlex.split(raw_flags) if raw_flags else []
        url = self.extract_url(target) or ""
        return ["mytool", "-u", url] + flag_args

    async def parse_output(
        self, raw_stdout: str, target: BaseFinding, context: Dict[str, Any] = None
    ) -> AsyncIterator[BaseFinding]:
        """Parse raw stdout into validated BaseFinding schemas."""
        for line in raw_stdout.splitlines():
            cleaned = self.strip_ansi(line).strip()
            if "200 OK" in cleaned:
                path = cleaned.split()[0]
                yield WebEndpoint.create(
                    url=path,
                    host_ip=self.extract_host(target),
                    status_code=200,
                )
```

---

## 3. Standard Finding Schemas & Primary Identity Keys (PIKs)

To enable tool chaining (e.g. `nmap` discovering a port, triggering `gobuster` or `ffuf` on that port), all findings inherit from `BaseFinding` and declare a deterministic **Primary Identity Key (PIK)**.

| Schema Type | Finding Class | PIK Identifying Fields |
| :--- | :--- | :--- |
| `network.host` | `NetworkHost` | `{"ip": "<ip_address>"}` |
| `network.service` | `NetworkService` | `{"host_ip": "<ip>", "port": <port>, "protocol": "<proto>"}` |
| `web.endpoint` | `WebEndpoint` | `{"url": "<url>"}` |
| `dns.record` | `DnsRecord` | `{"domain": "<domain>", "type": "<type>", "value": "<val>"}` |
| `vulnerability.found` | `VulnerabilityFound` | `{"host_ip": "<ip>", "vuln_id": "<cve_or_id>"}` |

> [!TIP]
> Consult [`docs/developer/SCHEMA_REGISTRY.md`](../developer/SCHEMA_REGISTRY.md) for the complete reference of all 18 active schemas.

---

## 4. Headless-First Development Workflow

Before testing your adapter inside the Textual TUI, verify the **Executor → Adapter → GraphStore** pipeline in headless isolation using an in-memory SQLite database:

```python
# scripts/test_mytool_headless.py
import asyncio
from cyguide.engine.store import GraphStore
from cyguide.engine.executor import Executor
from cyguide.schemas.web import WebEndpoint
from tools.mytool.adapter import MyToolAdapter


async def test_run():
    store = GraphStore(":memory:")
    await store.initialize()

    adapter = MyToolAdapter()
    executor = Executor(store)

    # Run against a mock target or local test server
    target = WebEndpoint.create(url="http://127.0.0.1:8000")
    cmd = adapter.build_command(target, {})
    print(f"Executing: {' '.join(cmd)}")

    await store.close()


if __name__ == "__main__":
    asyncio.run(test_run())
```

---

## 5. Code Governance & Tiered Protection Policy

To protect system determinism and database stability, CyGuide follows a three-tiered change governance model:

### Tier 1: Core Foundation (Strict Review Required)
> [!IMPORTANT]
> These files define core engine contracts. Breaking changes here can silently corrupt the entity graph or break all registered adapters. Modifications require full test validation and consensus.
* `cyguide/schemas/base.py`: The `BaseFinding` and `Relation` models.
* `cyguide/engine/store.py`: Upsert logic, PIK SHA-256 calculation, and database schemas.
* `cyguide/common/canonicalize.py`: Value and schema normalization rules.
* `cyguide/engine/registry.py`: Dynamic tool discovery and manifest loader.
* `cyguide/paths.py`: Centralized application data path resolution.

### Tier 2: Adapter & Executor Pipeline (Review Recommended)
* `cyguide/engine/executor.py`: Subprocess streams, timeouts, and process group management.
* `cyguide/engine/gateway.py`: Action validation and CIDR scope policies.
* Individual tool adapters under `tools/*/adapter.py`.
* Database migration routines in `store.py`.

### Tier 3: Presentation, Content & Documentation (Fast Track)
* `cyguide/ui/`: Textual CSS styling (`style.css`), layouts, screens, and widgets.
* `docs/`: User and developer documentation.
* `scripts/`: Development and maintenance helper scripts.
* Learning mode recipes in `tools/*/manifest.toml`.

---

## 6. Running Verification & Continuous Integration

From the checkout, install the development environment and run the full suite. The pinned source provides Ether 0.1.5 with retained evidence recovery.

```bash
uv sync --extra dev
source .venv/bin/activate
ruff format --check .
./scripts/verify.sh
```

Use [the wheel checks](../developer/ROADMAP.md#integration-and-rollback) for dependency or packaging changes. The headless workflows in [test_tui_workflow_proof.py](../../tests/integration/test_tui_workflow_proof.py) exercise startup and navigation. Keep synthetic fixtures independent of installed binaries and optional learning metadata.

## 7. Code Standards & Developer Ergonomics

### A. Linting and Formatting (Ruff)

CyGuide uses [Ruff](https://github.com/astral-sh/ruff) as its single authoritative linter and code formatter. All pull requests must pass automated lint and format checks in CI:

```bash
# Check code for lint issues and import order
ruff check .

# Automatically apply safe lint fixes
ruff check . --fix

# Verify code formatting (100 character line length)
ruff format --check .

# Automatically reformat all code
ruff format .
```

### B. Pre-Commit Git Hooks

To catch style and schema discrepancies locally before committing, install our pre-commit hooks:

```bash
# Install development dependencies into your virtualenv
uv sync --extra dev
source .venv/bin/activate

# Install the git hook scripts
pre-commit install

# Manually trigger all hooks against all files
pre-commit run --all-files
```

Pre-commit runs Ruff linting, Ruff formatting, YAML/TOML syntax checks, and verifies that `docs/developer/SCHEMA_REGISTRY.md` matches your schema models.

### C. Type Annotations & Static Safety

* **Ether integration (`cyguide/coordination/ether/`)**: Strict type annotations are expected for all function signatures and data models.
* **Subprocess Arguments**: Never invoke subshells (`shell=True`). Always construct commands as structured argument lists (`List[str]`).

---

## 8. Pull Request & Commit Standards

### A. Conventional Commits

We follow the [Conventional Commits](https://www.conventionalcommits.org/) specification for commit messages and PR titles. This enables automated release notes generation:

| Prefix | Description | Example |
| :--- | :--- | :--- |
| `feat:` | A new user-facing capability or command (triggers minor release) | `feat: add workspace export encryption` |
| `tool:` | A new or updated security tool adapter | `tool: add ffuf web fuzzer adapter` |
| `fix:` | A bug fix (triggers patch release) | `fix: resolve aiosqlite race in event bus` |
| `docs(user):` | User-facing documentation changes | `docs(user): add Diataxis how-to guide for AI setup` |
| `docs(internal):` | Internal developer documentation / architecture updates | `docs(internal): refine engine seam boundaries` |
| `refactor:` | Code restructuring without behavior changes | `refactor: extract subnet parsing into utils` |
| `test:` | Adding or improving tests | `test: add unit tests for nmap parser` |
| `ci:` | Changes to CI workflows or build scripts | `ci: add CodeQL security analysis workflow` |
| `chore:` | Maintenance, dependencies, or internal tooling | `chore: update dev dependencies` |

> [!TIP]
> **Release PR Hygiene**: Release Please generates user-facing release notes from `feat:`, `fix:`, and `perf:` commits. Internal developer documentation, test refactoring, and roadmap checklists should use `docs(internal):`, `test:`, or `chore:` so that release PRs remain focused on software deliverables and do not get bloated with internal documentation diffs.

### B. Pull Request & Documentation Guidelines

1. **Use the PR Template**: Fill out all sections of [`.github/PULL_REQUEST_TEMPLATE.md`](../../.github/PULL_REQUEST_TEMPLATE.md), noting the architectural tier of your changes.
2. **One Feature per PR**: Keep changes focused and atomic to simplify review and rollbacks.
3. **No Decorative Emojis**: Documentation and code comments must remain clean and readable in standard terminal displays without decorative emojis.
4. **No Ephemeral Metrics in Documentation**: Avoid hardcoding transient metrics (such as exact test counts or temporary task numbers) in permanent documentation. Describe architectural invariants, capabilities, and system contracts instead to avoid documentation rot.
5. **Code Ownership Approval**: Any modifications touching Tier 1 pedagogical/facade files automatically assign `@h45sh` as a required reviewer via [`.github/CODEOWNERS`](../../.github/CODEOWNERS).


