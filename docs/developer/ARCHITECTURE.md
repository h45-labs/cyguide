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

### Local courses

`CourseSource` ([`cyguide/pedagogy/courses.py`](../../cyguide/pedagogy/courses.py)) is an optional protocol passed to `CyGuideApp` and `LearningSession`. `LearningSession.open_courses()` loads `Provider`, `Course`, and plain-text `Lesson` models on demand into an in-memory `CourseBook`, retaining per-provider course and per-course lesson reading positions for the active session.

[`CourseScreen`](../../cyguide/ui/screens/courses.py) renders lessons from the loaded `CourseBook` with keyboard navigation (**←/→** between lessons, **C** to cycle courses, **P** to cycle providers, **Esc** to return to the tool browser). Tool identifiers on lessons are informational. Reading works without recipes and never launches tools. Data loading stays outside widgets.

A normal installation has no configured `CourseSource`. Local JSON course fixtures under [tests](../../tests/fixtures/courses/) exercise [course navigation and isolation](../../tests/integration/test_provider_lessons.py). They stay outside the wheel and do not define a public import format.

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
