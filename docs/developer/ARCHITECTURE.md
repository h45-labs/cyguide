# CyGuide architecture

[Glossary](../../GLOSSARY.md) · [Decision map](planning-decisions.md) · [Release checks](ROADMAP.md#integration-and-rollback)

## Current application

CyGuide is a terminal application for independent cybersecurity learners. Learners can explore a tool in Learning Mode or practise independently in Power Mode. Both modes use the same Ether execution infrastructure. The [engine split](https://github.com/h45-labs/cyguide/issues/47#issuecomment-8118260820) is integrated on `dev`. A clean installation against a published Ether wheel is a separate release check.

The following map shows the current paths through the application.

| Entry point | CyGuide responsibility | Downstream contract |
| --- | --- | --- |
| [Textual app](../../cyguide/app.py) and [CLI router](../../cyguide/cli/router.py) | Construct local context, select a workflow and present results | Use coordination and pedagogy interfaces for tool work |
| [Personal Home](../../cyguide/ui/screens/learner_home.py) | Open Learn and Practice, show active destinations and resume without replay | [DashboardService](../../cyguide/coordination/dashboard.py) reads the catalogue and active workspaces independently, validates saved destinations and restores recipe selections by name. The Power facade publishes job status changes |
| [LearningSession](../../cyguide/pedagogy/learning.py) | Prepare a recipe, review inputs, handle preflight, track a running exercise and manage notes | [Supervised execution](../../cyguide/coordination/ether/execution.py) with an explicit caller, target and argument tokens |
| [PowerWorkspaceFacade](../../cyguide/coordination/power_facade.py) | Associate work with sessions and tabs, handle output, cancellation and interactive prompts | Ether gateway, execution and storage |
| [WorkspaceRepository](../../cyguide/coordination/workspace_repository.py) | Group personal sessions and manage lifecycle | Ether GraphStore and [local checkpoint rules](DATABASE.md) |
| [Tutor](../../cyguide/pedagogy/explainer.py) | Prepare optional explanations and handle configured model providers | Local or external model, independent of tool completion |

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

## Target architecture

Agreed on 2027-01-01 for Phase 1.5 ([#78](https://github.com/h45-labs/cyguide/issues/78)) from the [#77](https://github.com/h45-labs/cyguide/issues/77) read-only audit. Existing modules (`CourseSource`, `PowerWorkspaceFacade`, `WorkspaceRepository`, `cyguide/coordination/ether/*`) stay in place where separation adds no value; upstream execution, adapters, schemas and graph storage remain in Ether.

### Call paths

- **CLI (`cyguide/cli/`):** `router.py` and command modules call `cyguide/coordination/` (`checkpoints.py`, `config_service.py`, `diagnostics.py`, `reporter.py`, `ether/*`) and `LearningSession` without importing Textual screens or executing import-time UI patches.
- **Textual UI (`cyguide/app.py`, `cyguide/ui/screens/`):** `CyGuideApp` hosts navigation and screen lifecycles and delegates runtime state (shell-env probing, tool-health cache, store/registry/explainer hot-swap) to `cyguide/coordination/runtime.py`. Screens route all state changes through `LearningSession`, `PowerWorkspaceFacade`, `DashboardService`, `CourseSource`, `config_service.py`, `checkpoints.py`, and `reporter.py`.

### Responsibility ownership

| Concern | Target owner | Notes |
| --- | --- | --- |
| Session transitions & screen routing | `CyGuideApp` (`cyguide/app.py`) + `DashboardService` | Preserves shortcuts, resume-without-replay and CLI compatibility. |
| Lab checkpoint storage & `.cyglab` decoding | `cyguide/coordination/checkpoints.py` | Single decoder, schema migration (absorbs `migrations.py`), `0o600` atomic write, symlink rejection, corrupt-file isolation. `LearningSession` hydrates/extracts live state through it; UI modals and CLI call it directly. |
| Configuration, key profiles & validation | `cyguide/coordination/config_service.py` + `PreferencesStore` | Absorbs `KeyProfileManager`, `PROVIDER_PRESETS`, path/probe validation and atomic apply/reset; `ConfigModal` stays pure UI. Deletes 6 unused `*ConfigProvider` classes and 7 dead `CyGuideApp` palette forwarders. |
| Runtime lifecycle, shell-env & tool health | `cyguide/coordination/runtime.py` | Moves subprocess shell probing, tool-health polling and store/registry/explainer hot-swap off `CyGuideApp`. `CyGuideApp` retains read-through properties (`store`, `registry`, `explainer`) during migration. |
| Rendering & styles | `cyguide/ui/screens/`, `cyguide/ui/widgets/`, `cyguide/ui/presentation.py`, `cyguide/ui/styles/` | Pure presentation/schema-order formatting moves to `presentation.py`; export naming/writing moves to `reporter.py`; `style.css` splits into per-screen TCSS loaded via `CSS_PATH`; `ThinScrollBarRender` moves to `cyguide/ui/widgets/scrollbar.py`. |
| Textual compatibility patches | `cyguide/ui/compat.py` | Explicit single bootstrap call at TUI entry (no import-time side effects); internal helpers named per upstream Textual issue. |
| Background tasks & cancellation | `LearningSession` (Learning) / `PowerWorkspaceFacade` (Power) / Textual `@work(exclusive=True)` (UI) | Long work never blocks the UI loop; cancellation propagates to the owning Ether execution handle. |
| Execution, adapters, schemas & graph storage | Upstream [Ether](https://github.com/h45-labs/ether) (`ether-core`) | Accessed only through `cyguide/coordination/ether/` and `PowerWorkspaceFacade` (enforced by `tests/unit/test_ether_boundary.py`). |

### Planned extractions for [#79](https://github.com/h45-labs/cyguide/issues/79)

Each slice lands independently with behavior tests and is reversible via a single PR revert:

| Slice | Problem | Target interface & compatibility | Verification | Rollback |
| --- | --- | --- | --- | --- |
| **Repo & naming hygiene** | Untracked root clutter (`output/`, `tmp/`, `scratchpad.md`, `.scratch/`, `examples/`), tracked generated `docs/benchmarks/preview.html`, inverted screen filenames (`home.py`=`DashboardScreen`, `learner_home.py`=`HomeScreen`), unused `pyperclip`, `command_pallete.png` typo. | Clean `.gitignore`, rename `home.py` → `dashboard.py` & `learner_home.py` → `home.py` (updating `SCREENS` and `_SCREEN_MAP`), drop `pyperclip`. | `ruff`, `tier0`, `verify_wheel.py`, link check. | Revert commit; no data-format impact. |
| **Lab checkpoint archive** | Dual sync/async `.cyglab` decoders, `UnboundLocalError` in `list_checkpoints` on corrupt files, shadowed `_resolve_tool_context` in `learning.py`, UI/CLI coupled to `LearningSession` statics. | `cyguide/coordination/checkpoints.py` exposes save/load/list/rename/delete; preserves `.cyglab` schema & legacy column fallbacks; removes shadowed `_resolve_tool_context`. | Checkpoint unit/corrupt-file/symlink tests + `learning` suite. | Revert commit; `.cyglab` format unchanged. |
| **Configuration & dead providers** | `ConfigModal` (2,236 LOC) owns `KeyProfileManager`, apply/reset, and 278 LOC of dead `*ConfigProvider` classes. | `config_service.py` owns profile/preset/apply/reset interface; `ConfigModal` delegates to it; deletes dead providers and `CyGuideApp` forwarders. | Settings/config unit + pilot tests. | Revert commit; `preferences.json` schema unchanged. |
| **Textual compat & scrollbar** | Importing `ThinScrollBarRender` triggers 1,100 LOC of import-time Textual monkeypatches; 3 redundant explicit calls. | Pure `cyguide/ui/widgets/scrollbar.py`; explicit `setup_textual_compat()` called once at TUI startup. | `tests/unit/ui/test_textual_compat.py` + startup tests. | Revert commit. |
| **App shell & runtime** | `cyguide/app.py` (1,235 LOC, #1 Python churn hotspot) mixes palette UI, subprocess shell probing, tool health and store/explainer hot-swap. | `ui/widgets/command_palette.py` + `coordination/runtime.py`; `CyGuideApp` preserves read-through `store`/`registry`/`explainer` properties. | Startup, palette, diagnostics & `proof` tests. | Revert commit. |
| **Screen helpers & TCSS** | Duplicated export slugging in `learning.py`/`power.py`, inline schema formatting in `home.py`, 4,638-LOC `style.css` monolith. | `reporter.py` owns export naming/writing; `presentation.py` owns schema ordering/formatting; `cyguide/ui/styles/` per-screen TCSS via `CSS_PATH`. | `tier0`, `fast`, `proof`, wheel packaging check (CSS included). | Revert commit. |

## Architectural decisions

[ADR-01 through ADR-19 and original diagrams](https://github.com/h45-labs/cyguide/blob/b22bd204f7b71106237d8c41ae1df2c0c9827f5f/docs/developer/ARCHITECTURE.md#10-architectural-decision-records-adrs) preserve the original design rationale. Some refer to a bundled engine, older paths and proposed investigation features. For current responsibilities, see [Current application](#current-application) and the [decision map](planning-decisions.md).
