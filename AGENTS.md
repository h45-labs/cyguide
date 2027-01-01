# CyGuide — Agent Directives & Repo Standards

Inherits the Workspace Baseline ([`~/workspace/AGENTS.md`](file:///home/harsh/workspace/AGENTS.md)). This file specifies only **CyGuide-specific** seams, constraints, and verification gates.

## 1. Context & Discovery
- **What next?** Read [roadmap #40](https://github.com/h45-labs/cyguide/issues/40) and its live child issues. Prioritize urgent regressions, then follow the index order. Check dependencies, comments, assignees, linked changes and local migration edits. Recommend one open, unblocked task with its link, rationale, first action and completion evidence. If blocked, name the prerequisite. If GitHub is inaccessible, say what remains unverified. Never assign work from historical checkboxes alone.
- **Migration handoff.** Check [#47](https://github.com/h45-labs/cyguide/issues/47) and cross-repository blockers in [#40](https://github.com/h45-labs/cyguide/issues/40). Report the next upstream prerequisite alongside independent local work. A candidate can be tested before the migration merges.
- **Issue work:** Use the [roadmap](docs/developer/ROADMAP.md) for scope. Link integrated evidence on completion and keep the roadmap issue current.
- **Disclosed Knowledge Pointers:**
  - For terminal UI changes, follow [DESIGN.md](DESIGN.md), the [implementation standards](docs/developer/ui/README.md) and the [verification checklist](docs/developer/ui/verification.md). Apply them to changed controls immediately. Record remaining gaps by screen.
  - *For UI virtualization, Textual workers, and CSS dialect rules:* read `.agents/knowledge/ui.md`.
  - *For SSRF, prompt-injection tags, and subprocess scrubbing:* read `.agents/knowledge/security.md`.
  - *For hermetic fixtures and headless pilot patterns:* read `.agents/knowledge/testing.md`.
  - *For `ether-core` engine contracts and known anti-patterns:* read `.agents/knowledge/engine.md` and `.agents/knowledge/anti-patterns.md`.

- Preserve both modes and CLI compatibility. Keep general execution and investigation changes upstream in Ether.
- Test interruption and AI-free operation through the learner interface. Inspect logs, history, caches and exports for secrets. Preserve dependency and import checks. Use Blacksmith runners only.

## 2. Layer DAG & Seams
Dependencies flow strictly downward:
```
Presentation (cyguide/ui/, cyguide/cli/, cyguide/__main__.py)
  ↓
Coordination & Pedagogy (cyguide/coordination/, cyguide/pedagogy/)
  ↓
Upstream Headless Engine (ether-core: ether.*, tools/*)
```
- **Presentation Rules (`cyguide/ui/`):** Route all actions through `PowerWorkspaceFacade`, `LearningSession`, or `DashboardService` (`cyguide/coordination/dashboard.py`), and keep checkpoint persistence (`cyguide/coordination/checkpoints.py`), config management (`cyguide/coordination/config_service.py`), report generation (`cyguide/coordination/reporter.py`), app runtime coordination (`cyguide/coordination/runtime.py`), and course loading (`CourseSource` in `cyguide/pedagogy/courses.py`) behind their coordination/pedagogy seams. Keep subprocess spawning, SQLite queries, disk I/O, and LLM prompt construction out of widgets.
- **Established Seams:**
  - `InvestigationSession` (`cyguide/coordination/session.py`): unifies Power Mode and Learning Mode lifecycles.
  - `ExplainerBackend` (`cyguide/pedagogy/explainer.py`): streams AI responses across local Ollama and cloud providers.
  - `CommandRunner` / `ToolAdapter` (`ether-core`): upstream execution and tool plugin contracts.
- **Adapter Authoring:** When scaffolding or validating `ether-core` tool plugins, load the `ether-devkit` skill.

### File Protection Tiers
| Tier | Scope | Policy |
| :--- | :--- | :--- |
| **Upstream** | `ether-core` (`ether.*`, `tools/*`) | Upstream engine; extend in `oss/ether`, never duplicate inside `cyguide/`. |
| **Tier 1** | `cyguide/paths.py`, `cyguide/coordination/*`, `cyguide/pedagogy/*` | Core pedagogical, path, and facade contracts (`.github/CODEOWNERS`); preserve narrow interfaces. |
| **Tier 2** | `cyguide/ui/`, `docs/`, `scripts/`, `tests/` | Screens, widgets, styles, tests, and tooling. |

## 3. CyGuide-Specific Security & UI Performance
- **Env Scrubbing:** `sanitize_subprocess_env()` strips `CYGUIDE_*`, LLM API keys, `AWS_*`, `GITHUB_*`, `VAULT_TOKEN`, and SSH keys.
- **Prompt Boundaries:** Wrap untrusted scanner output in `<untrusted_scan_output>...</untrusted_scan_output>` and escape any closing `</untrusted_scan_output>` before prompt interpolation.
- **Textual 60 FPS Rules:** Use bounded ring buffers (`collections.deque(maxlen=5000)`), set `markup=False` on raw stdout widgets, micro-batch stream repaints (~20–30 FPS), yield with `await asyncio.sleep(0)` / `0.01`, run long tasks in `@work(exclusive=True)`, wrap optional desktop imports in `try/except ImportError`, and use Textual CSS (`text-style: italic`).

## 4. Verification Gates & Hermetic Tests
Run `uv sync --extra dev` from `oss/cyguide` to install the pinned Ether source. Use `.venv/bin/` for the checks below. Run `.venv/bin/python -m pytest` as well, since the marker groups omit unmarked tests. For packaging, dependency changes or release work, follow [integration and rollback](docs/developer/ROADMAP.md#integration-and-rollback).
- **Lint & Format:** `.venv/bin/ruff check .` and `.venv/bin/ruff format --check .` (line length 100, `py311`).
- **Tiered Pytest Matrix:**
  - `.venv/bin/pytest -m tier0`: AST architectural rules (`tests/unit/test_architecture.py`) — run before every push.
  - `.venv/bin/pytest -m fast`: Fast unit logic and state machines.
  - `.venv/bin/pytest -m proof`: Headless Textual pilot workflows (`tests/integration/test_tui_workflow_proof.py`).
- **Hermetic Isolation:** Rely on `isolate_cyguide_data_dir`, `GraphStore(":memory:")` (closed in teardown), `FakeCommandRunner`, and `FastMockExplainer`. Keep tests free of `~/.cyguide` writes, live network calls, or real scanner binaries.

## 5. Domain Vocabulary
See [`GLOSSARY.md`](GLOSSARY.md) as the single source of truth for CyGuide domain terms (Home, Learn, Practice, Workspace, Session, Action, Finding, Entity graph). Interactive `PowerWorkspaceFacade` instances default to `GatePolicy.UNRESTRICTED` while preserving explicit `GatePolicy.SAFE` and `EngagementScope` enforcement when configured.
