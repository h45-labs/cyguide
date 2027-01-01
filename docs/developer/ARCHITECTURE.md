# CyGuide architecture

[Glossary](../../GLOSSARY.md) · [Decision map](planning-decisions.md) · [Release checks](ROADMAP.md#integration-and-rollback)

## Current application

CyGuide is a terminal application for independent cybersecurity learners. Learners can explore a tool in Learning Mode or practise independently in Power Mode. Both modes use the same Ether execution infrastructure. The [engine split](https://github.com/h45-labs/cyguide/issues/47#issuecomment-8118260820) is integrated on `dev`. A clean installation against a published Ether wheel is a separate release check.

The following map shows the live paths and module ownership through the application.

| Concern / Entry point | CyGuide owner | Downstream contract / Notes |
| --- | --- | --- |
| Textual app, paths & CLI router | [`CyGuideApp`](../../cyguide/app.py), [`StoragePaths`](../../cyguide/paths.py), and [CLI router](../../cyguide/cli/router.py) | CLI calls `coordination/` and `LearningSession` without importing Textual screens or executing import-time UI patches. `StoragePaths.for_database` centralizes DB-relative paths; `CyGuideApp` hosts navigation, exposes read-through `store`/`registry`/`explainer` properties, and delegates runtime state to `runtime.py`. |
| Personal Home & Practice Dashboard | [`HomeScreen`](../../cyguide/ui/screens/home.py), [`DashboardScreen`](../../cyguide/ui/screens/dashboard.py), and [`DashboardService`](../../cyguide/coordination/dashboard.py) | `DashboardService` reads the catalogue and active workspaces independently, builds workspace/session/organize detail snapshots, validates saved destinations, and restores recipe selections by name; `PracticeBoardState` owns batch delete/organize selection state. |
| [`LearningSession`](../../cyguide/pedagogy/learning.py) | `cyguide/pedagogy/learning.py` | Prepares a recipe, reviews inputs, handles preflight, tracks a running exercise, builds lesson tutor prompts and default checkpoint names, and manages notes. Calls [supervised execution](../../cyguide/coordination/ether/execution.py) with an explicit caller, target and argument tokens. |
| [`PowerWorkspaceFacade`](../../cyguide/coordination/power_facade.py) | `cyguide/coordination/power_facade.py` | Associates work with sessions and tabs (`restore_session_tabs`, `PreparedSubmission` flag extraction), handles output, cancellation and interactive prompts. Interactive `PowerWorkspaceFacade` defaults to `GatePolicy.UNRESTRICTED` while Ether still enforces registered tool adapters and explicit policies when configured. |
| [`WorkspaceRepository`](../../cyguide/coordination/workspace_repository.py) | `cyguide/coordination/workspace_repository.py` | Groups personal sessions and manages lifecycle against Ether `GraphStore` and [local checkpoint rules](DATABASE.md). |
| [`Tutor`](../../cyguide/pedagogy/explainer.py) | `cyguide/pedagogy/explainer.py` | Prepares optional explanations and handles configured local or external model providers, independent of tool completion. |
| Lab checkpoints (`.cyglab`) | [`checkpoints.py`](../../cyguide/coordination/checkpoints.py) | Single decoder, schema migration, `0o600` atomic write, symlink rejection, and corrupt-file isolation. `LearningSession`, UI modals, and CLI call it directly. |
| Configuration, probing & key profiles | [`config_service.py`](../../cyguide/coordination/config_service.py) + `PreferencesStore` | Owns `KeyProfileManager`, `PROVIDER_PRESETS`, unified Ollama/cloud probing (`probe_ollama_tags`, `run_tab_diagnostics`), path validation, and atomic reset; `ConfigModal` stays pure UI. |
| Runtime lifecycle & tool health | [`runtime.py`](../../cyguide/coordination/runtime.py) | Owns subprocess shell-env probing, tool-health polling, atomic config-apply transactions (`apply_normalized_config`), and store/registry/explainer hot-swap off `CyGuideApp`. |
| Exports & reports | [`reporter.py`](../../cyguide/coordination/reporter.py) | Owns session/notes export naming and Markdown report writing. |
| Rendering, widgets & styles | [`presentation.py`](../../cyguide/ui/presentation.py), [`panes.py`](../../cyguide/ui/widgets/panes.py), [`scratchpad.py`](../../cyguide/ui/widgets/scratchpad.py), [`tutor_copilot.py`](../../cyguide/ui/widgets/tutor_copilot.py), [`command_palette.py`](../../cyguide/ui/widgets/command_palette.py), [`scrollbar.py`](../../cyguide/ui/widgets/scrollbar.py), [`ui/styles/*.tcss`](../../cyguide/ui/styles/) | Pure schema ordering/formatting in `presentation.py`; shared responsive pane layout/focus in `widgets/panes.py`; shared async scratchpad (`ScratchpadPane`/`ScratchpadController`) and Tutor streaming (`TutorCopilotPane`/`TutorCopilotController`); command palette in `widgets/command_palette.py`; `ThinScrollBarRender` in `widgets/scrollbar.py`; per-screen TCSS loaded via `CSS_PATH`. |
| Textual compatibility patches | [`compat.py`](../../cyguide/ui/compat.py) | Explicit `setup_textual_compat()` bootstrap called once at TUI entry with no import-time side effects. |
| Execution, adapters, schemas & graph storage | Upstream [Ether](https://github.com/h45-labs/ether) (`ether-core`) | Accessed only through `cyguide/coordination/ether/` and `PowerWorkspaceFacade` (enforced by [`tests/unit/test_ether_boundary.py`](../../tests/unit/test_ether_boundary.py)). |

### Following a learner action

1. Discovery reads the Ether registry. Tool metadata, an installed executable and an applicable recipe answer different questions. Use `cyg tool list`, `cyg tool info NAME` and `cyg doctor` to distinguish them.
2. In Learning Mode, `LearningSession` resolves a selected recipe and checks prerequisites. Keep the target separate from arguments so repeated flags and quoted values survive the trip to Ether.
3. The learner initiates execution. Direct registered actions through Ether. Preserve the distinction between explicit personal Power Mode input and an authorized registered action. Never turn missing adapters or rejected arguments into implicit shell execution.
4. The interface displays streamed output and a terminal result. A successful operation can yield no structured findings. [Invocation tests](../../tests/integration/test_invocation_contract.py) cover both modes using synthetic tools.
5. Personal practice may retain notes, events and graph data. Use a lab checkpoint to restore learning state or a session export to inspect stored observations.

### Tool recipes

The CLI loads [bundled recipe cards](../../content/README.md#tool-recipes-in-learn) once at launch. The Learn catalogue searches their titles and displays counts. Learning Mode renders the same cards in the Recipes tab. The cards contain only a name and a description. Selecting one scrolls to its text without touching the workflow recipe index, flags or execution session. Existing workflow recipes supplied by a manifest take precedence for that tool.

The Learn preview and recipe list read completion marks through `DashboardService`. [RecipeProgress](../../cyguide/common/recipe_progress.py) stores tool and recipe names in the local data directory. Marks change only when the learner toggles them. In-memory apps keep marks in memory.

### Local courses

`CourseSource` ([`cyguide/pedagogy/courses.py`](../../cyguide/pedagogy/courses.py)) is an optional protocol passed to `CyGuideApp` and `LearningSession`. `LearningSession.open_courses()` loads `Provider`, `Course`, and plain-text `Lesson` models on demand into a `CourseBook`. CyGuide saves the last lesson and explicit completion marks by provider, course and lesson ID in the local data directory. In-memory runs keep this state in memory.

[`CourseBrowserScreen`](../../cyguide/ui/screens/course_browser.py) shares [the two-pane catalogue](../../cyguide/ui/screens/catalogue.py) with Learn. Browsing a syllabus leaves the reading position unchanged. Providers can supply a short course description. The preview falls back to the opening line of the first lesson.

[`LearningModeScreen`](../../cyguide/ui/screens/learning.py) renders lessons from the loaded `CourseBook` alongside the AI Tutor and Notes, using **`↑/↓`** and **`Enter`** to switch lessons, **`M`** to toggle completion, and **`Esc`** to return to Courses. Tool identifiers on lessons are informational. Reading works without recipes and never launches tools. Data loading stays outside widgets.

The normal `cyg` launch supplies [BundledStudySource](../../cyguide/pedagogy/study.py). It reads the [offline study exercises](../../content/README.md) on demand in a worker thread. Setuptools maps the data directory into `cyguide/content/recipes/` in the wheel. Each file becomes one plain-text lesson. Tool metadata and command arguments stay outside this format.

Embedded callers can supply their own source or omit it to hide Courses. The [JSON fixtures](../../tests/fixtures/courses/) exercise [provider isolation](../../tests/integration/test_provider_lessons.py) and stay outside the wheel.

### State and privacy

[Path resolution](../../cyguide/paths.py) and [preferences](../../cyguide/common/preferences.py) belong to CyGuide. Use a separate data directory for tests. Treat settings, reports, logs and checkpoints as sensitive. The local SQLite database is personal storage.

Tool output and imported content are untrusted. Keep subprocesses out of widgets. Route permitted tool work through the gateway and keep untrusted text delimited in tutor prompts. Personal AI configuration may send context to an external service. The [security policy](../../.github/SECURITY.md) describes reporting and review scope.

### Ether integration boundary

[CyGuide #48](https://github.com/h45-labs/cyguide/issues/48) keeps SDK changes in [coordination/ether](../../cyguide/coordination/ether/) and the existing [PowerWorkspaceFacade](../../cyguide/coordination/power_facade.py). The [import test](../../tests/unit/test_ether_boundary.py) lists every allowed direct import by file and symbol. Run it when moving an SDK dependency.

| Owner | Responsibility and exceptions |
| --- | --- |
| [Discovery](../../cyguide/coordination/ether/discovery.py) | Registry loading, search, installation checks, optional lesson metadata, asset expansion and preflight. The registry and preflight submodules supply legacy recipes, target guidance, editor checks and interactive remedies that SDK summaries omit. Discovery grants no authority. |
| [Execution](../../cyguide/coordination/ether/execution.py) | Local app and CLI entry points bind the caller. Learning passes token lists and a separate target to the supervised service. It queues output, cancels the owning operation and checks the terminal result before emitting completion. Power submissions retain their original input mode. |
| PowerWorkspaceFacade | Owns the interactive gateway, job IDs, subscriptions, cancellation and session lifetime. The SDK run method cannot provide live tab callbacks, task registration or terminal suspension. The facade imports runner and suspension protocols, network display information and Power schemas for these features. |
| [Persistence](../../cyguide/coordination/ether/persistence.py) | Initializes stores, selects a workspace-scoped Learning attempt and imports or exports checkpoint graphs. Reset creates a fresh attempt. CyGuide owns the checkpoint metadata table. WorkspaceRepository, diagnostics, reports, the session protocol and pedagogy retain public store, session and registry types for trusted in-process work. |
| [Evidence](../../cyguide/coordination/ether/evidence.py) | Call `recover_evidence` with the authorized, reopened SDK and the original session and action IDs. Capture must have been enabled for the original action. Only SDK-verified complete or incomplete records carry a manifest. Missing and invalid records remain distinct. Permission failures propagate. |
| Shared types and utilities | The Power screen and widget use only `JobStatus` and `JobStatusEnum`. The context builder uses `BaseFinding`, `WorkspaceContext` and the gateway's variable resolver. Learning uses `CallerIdentity` for typing. The common module retains Ether's pure algorithms. The app and CLI have no direct SDK imports. |

### Change ownership

Keep new general-purpose adapters, execution features, schema definitions and graph migrations in [Ether](https://github.com/h45-labs/ether). For a dependency change, update the verified source, refresh the [schema registry](SCHEMA_REGISTRY.md) and repeat the [wheel and invocation checks](ROADMAP.md#integration-and-rollback). Check [repository protection tiers](../../AGENTS.md#file-protection-tiers) before changing coordination or pedagogy.

## Architectural decisions

[ADR-01 through ADR-19 and original diagrams](https://github.com/h45-labs/cyguide/blob/b22bd204f7b71106237d8c41ae1df2c0c9827f5f/docs/developer/ARCHITECTURE.md#10-architectural-decision-records-adrs) preserve the original design rationale. Some refer to a bundled engine, older paths and proposed investigation features. For current responsibilities, see [Current application](#current-application) and the [decision map](planning-decisions.md).
