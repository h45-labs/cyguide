# Contributing to CyGuide

Start with the [live roadmap](https://github.com/h45-labs/cyguide/issues/40) and [decision map](planning-decisions.md). The [glossary](../../GLOSSARY.md) defines terms shared across the two modes.

## 1. Choose the owning project

CyGuide owns the terminal interface, coordination, and pedagogy. [Ether](https://github.com/h45-labs/ether) (`ether-core`, pinned at `0.1.5` in `pyproject.toml`) owns the engine, finding schemas, and tool adapters. Follow the [current integration boundary](ARCHITECTURE.md#ether-integration-boundary) and [`tests/unit/test_ether_boundary.py`](../../tests/unit/test_ether_boundary.py) for CyGuide changes.

## 2. Tool Plugins & Finding Schemas (Upstream in Ether)

Security tool plugins (`manifest.toml`, `adapter.py`) and Pydantic `BaseFinding` schemas live upstream in [Ether](https://github.com/h45-labs/ether). CyGuide discovers and invokes registered Ether tools through [`cyguide/coordination/ether/discovery.py`](../../cyguide/coordination/ether/discovery.py) and [`cyguide/coordination/ether/execution.py`](../../cyguide/coordination/ether/execution.py), and syncs [`docs/developer/SCHEMA_REGISTRY.md`](SCHEMA_REGISTRY.md) from the installed `ether.schemas` package via `scripts/generate_schema_registry.py`.

> [!TIP]
> Consult [`docs/developer/SCHEMA_REGISTRY.md`](SCHEMA_REGISTRY.md) for the complete reference of active finding schemas and Primary Identity Keys (PIKs).

## 3. Headless-First Development Workflow

For terminal changes, use the [shared control rules](ui/components.md) and [verification checklist](ui/verification.md). Include test results and rendered evidence for each affected screen.

Before testing UI changes inside the Textual TUI, verify coordination and pedagogy behavior in headless isolation using `ether.GraphStore(":memory:")`, `FakeCommandRunner`, `FastMockExplainer`, and `isolate_cyguide_data_dir` (see [`tests/conftest.py`](../../tests/conftest.py) and [`tests/integration/conftest.py`](../../tests/integration/conftest.py)). Keep tests independent of installed scanner binaries, `~/.cyguide`, and live network calls.

## 4. Code Governance & Tiered Protection Policy

To protect architectural boundaries and stability, CyGuide follows a tiered governance model (enforced via [`.github/CODEOWNERS`](../../.github/CODEOWNERS) and [`AGENTS.md`](../../AGENTS.md)):

### Upstream Engine (`ether-core`)
* `ether.*` and `tools/*` live in [Ether](https://github.com/h45-labs/ether). Extend them upstream; never duplicate engine modules or adapters inside `cyguide/`.

### CODEOWNERS Protected (`@h45sh` Review Required)
* `cyguide/paths.py`: Centralized application data path resolution (`StoragePaths`).
* `cyguide/coordination/`: `checkpoints.py`, `config_service.py`, `dashboard.py`, `diagnostics.py`, `power_facade.py`, `reporter.py`, `runtime.py`, `session.py`, `workspace_repository.py`, and `ether/` integration bridges.
* `cyguide/pedagogy/`: `context_builder.py`, `courses.py`, `explainer.py`, `lab_server.py`, `learning.py`, `llm_provider.py`, and `study.py`.
* `.github/workflows/`, `.github/SECURITY.md`, `.github/CODEOWNERS`, `Dockerfile`, and `pyproject.toml`.

### Presentation, CLI, Docs & Tooling
* `cyguide/ui/`: Textual CSS styling (`styles/*.tcss`), compatibility and presentation helpers (`compat.py`, `dialogs.py`, `presentation.py`), layouts, screens, and widgets (`widgets/panes.py`, `widgets/scratchpad.py`, `widgets/tutor_copilot.py`, `widgets/command_palette.py`, `widgets/scrollbar.py`, and supporting controls).
* `cyguide/cli/`: CLI router, context, formatters, and subcommands.
* `docs/`, `scripts/`, and `tests/`.

## 5. Running Verification & Continuous Integration

From the checkout, install the development environment (which pulls the pinned Ether 0.1.5 source from `pyproject.toml`) and run the verification suite:

```bash
uv sync --extra dev
source .venv/bin/activate
ruff check .
ruff format --check .
./scripts/verify.sh
```

`./scripts/verify.sh` runs `pytest -m tier0 -q`, the full `pytest` suite (including unmarked tests), `python3 -m pip check`, `scripts/generate_schema_registry.py --check`, `ruff check .`, `ruff format --check .`, `pip-audit` (non-blocking warning for unpublished `ether-core==0.1.5`), and `python3 -m cyguide doctor --json`.

CI runs on Blacksmith Ubuntu runners (`.github/workflows/ci.yml`) across Python 3.11 and 3.12, executing Ruff lint/format, `pip-audit`, schema registry verification, wheel packaging (`python -I scripts/verify_wheel.py`), `./scripts/verify.sh`, `cyg doctor --json`, and performance benchmark checks.

Use [the wheel checks](ROADMAP.md#integration-and-rollback) (`python -I scripts/verify_wheel.py`) for dependency or packaging changes. The headless workflows in [`test_tui_workflow_proof.py`](../../tests/integration/test_tui_workflow_proof.py) exercise startup and navigation. Keep synthetic fixtures independent of installed binaries and optional learning metadata.

## 6. Code Standards & Developer Ergonomics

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

Pre-commit runs Ruff linting, Ruff formatting, YAML/TOML syntax checks, and verifies that `docs/developer/SCHEMA_REGISTRY.md` matches the installed `ether.schemas` models.

### C. Type Annotations & Static Safety

* **Ether integration (`cyguide/coordination/ether/`)**: Strict type annotations are expected for all function signatures and data models.
* **Subprocess Arguments**: Never invoke subshells (`shell=True`). Always construct commands as structured argument lists (`List[str]`).

---

## 7. Pull Request & Commit Standards

### A. Conventional Commits

We follow the [Conventional Commits](https://www.conventionalcommits.org/) specification for commit messages and PR titles. This enables automated release notes generation:

| Prefix | Description | Example |
| :--- | :--- | :--- |
| `feat:` | A new user-facing capability or command (triggers minor release) | `feat: add workspace export encryption` |
| `fix:` | A bug fix (triggers patch release) | `fix: resolve aiosqlite race in event bus` |
| `docs(user):` | User-facing documentation changes | `docs(user): add Diataxis how-to guide for AI setup` |
| `docs(internal):` | Internal developer documentation / architecture updates | `docs(internal): refine engine seam boundaries` |
| `refactor:` | Code restructuring without behavior changes | `refactor: extract subnet parsing into utils` |
| `test:` | Adding or improving tests | `test: verify tool selection without learning metadata` |
| `ci:` | Changes to CI workflows or build scripts | `ci: add CodeQL security analysis workflow` |
| `chore:` | Maintenance, dependencies, or internal tooling | `chore: update dev dependencies` |

> [!TIP]
> **Release PR Hygiene**: Release Please generates user-facing release notes from `feat:`, `fix:`, and `perf:` commits. Internal developer documentation, test refactoring, and roadmap checklists should use `docs(internal):`, `test:`, or `chore:` so that release PRs remain focused on software deliverables and do not get bloated with internal documentation diffs.

### B. Pull Request & Documentation Guidelines

1. **Use the PR Template**: Fill out all sections of [`.github/PULL_REQUEST_TEMPLATE.md`](../../.github/PULL_REQUEST_TEMPLATE.md), noting the architectural ownership of your changes.
2. **One Feature per PR**: Keep changes focused and atomic to simplify review and rollbacks.
3. **No Decorative Emojis**: Documentation and code comments must remain clean and readable in standard terminal displays without decorative emojis.
4. **No Ephemeral Metrics in Documentation**: Avoid hardcoding transient metrics (such as exact test counts or temporary task numbers) in permanent documentation. Describe architectural invariants, capabilities, and system contracts instead to avoid documentation rot.
5. **Code Ownership Approval**: Any modifications touching CODEOWNERS-protected paths (`cyguide/paths.py`, `cyguide/coordination/`, `cyguide/pedagogy/`, CI/packaging files) automatically assign `@h45sh` as a required reviewer via [`.github/CODEOWNERS`](../../.github/CODEOWNERS).


