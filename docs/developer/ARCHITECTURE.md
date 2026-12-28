# CyGuide architecture

[Glossary](../../GLOSSARY.md) · [Decision map](planning-decisions.md) · [Release checks](ROADMAP.md#integration-and-rollback)

## Current application

CyGuide is a terminal-first learning client. Learners can explore a tool in Learning Mode or practise independently in Power Mode. Both modes use the same Ether execution infrastructure. The [engine split](https://github.com/h45-labs/cyguide/issues/47#issuecomment-8118260820) is integrated on `dev`. A clean installation against a published Ether wheel is a separate release check.

The following map shows the current paths through the application. [ADR-21 onward](#adr-21-learning-application) describes the target design, including features that have not shipped.

| Entry point | CyGuide responsibility | Downstream contract |
| --- | --- | --- |
| [Textual app](../../cyguide/app.py) and [CLI router](../../cyguide/cli/router.py) | Construct local context, select a workflow and present results | Use coordination and pedagogy interfaces for tool work |
| [LearningSession](../../cyguide/pedagogy/learning.py) | Prepare a recipe, review inputs, handle preflight, track a running exercise and manage notes | [Supervised execution](../../cyguide/coordination/ether/execution.py) with an explicit caller, target and argument tokens |
| [PowerWorkspaceFacade](../../cyguide/coordination/power_facade.py) | Associate work with sessions and tabs, handle output, cancellation and interactive prompts | Ether gateway, execution and storage |
| [WorkspaceRepository](../../cyguide/coordination/workspace_repository.py) | Group personal sessions and manage lifecycle | Ether GraphStore and [local checkpoint rules](DATABASE.md) |
| [Tutor](../../cyguide/pedagogy/explainer.py) | Prepare optional explanations and handle configured model providers | Local or external model, independent of tool completion |

### Following a learner action

1. Discovery reads the Ether registry. Tool metadata, an installed executable and an applicable recipe answer different questions. Use `cyg tool list`, `cyg tool info NAME` and `cyg doctor` to distinguish them.
2. In Learning Mode, `LearningSession` resolves a selected recipe and checks prerequisites. Keep the target separate from arguments so repeated flags and quoted values survive the trip to Ether.
3. The learner initiates execution. Direct registered actions through Ether. Preserve the distinction between explicit personal Power Mode input and an authorized registered action. Never turn missing adapters or rejected arguments into implicit shell execution.
4. The interface displays streamed output and a terminal result. A successful operation can yield no structured findings. [Invocation tests](../../tests/integration/test_invocation_contract.py) cover both modes using synthetic tools.
5. Personal practice may retain notes, events and graph data. Use a lab checkpoint to restore learning state or a session export to inspect stored observations. Neither artifact establishes assessment integrity.

### Fictional course preview

The [development preview](../../examples/courses/preview.py) supplies a [CourseSource](../../cyguide/pedagogy/courses.py) to the ordinary application. From the checkout, run `uv run python -m examples.courses.preview`. This uses a temporary CyGuide data directory. Do not save personal work there.

1. From the dashboard press **Ctrl+L**, then **Ctrl+O** or choose **Courses** in the tool browser.
2. Read the Atlas observation. Move with **←** and **→**. Press **P** to compare Birch's reversed lesson order. Press **C** to cycle courses within the selected provider.
3. Press **Esc** to return to the tool browser. Reopen Courses to resume within the same learning session.

`LearningSession.open_courses()` requests ordered providers on first use. The book keeps the selected course per provider and lesson per provider/course pair in memory. Tool identifiers are informational. Reading neither requires recipes nor launches tools. Data loading stays outside widgets.

Only the preview reads the two fictional JSON files. They are development fixtures outside the wheel and do not define a public import format. A normal installation has no configured course source. [#57](https://github.com/h45-labs/cyguide/issues/57) will add authorized retrieval and expiry handling. Never use the preview's whole-book cache for protected catalogs without enforcing the online access policy.

Run `.venv/bin/python -m pytest -q tests/integration/test_provider_lessons.py` to reproduce the keyboard, isolation and missing-recipe checks.

### State and privacy

[Path resolution](../../cyguide/paths.py) and [preferences](../../cyguide/common/preferences.py) belong to CyGuide. Use a separate data directory for tests. Treat settings, reports, logs and checkpoints as sensitive. The local SQLite database is personal storage. Do not reuse these persistence paths for protected learning content.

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

[ADR-01 through ADR-19 and original diagrams](https://github.com/h45-labs/cyguide/blob/060753926c4e8b213710d75d4e0c2872fe15d767/docs/developer/ARCHITECTURE.md#10-architectural-decision-records-adrs) preserve the original design rationale. Some refer to a bundled engine, older paths and proposed investigation features. The ownership table above and the accepted decisions below take precedence.

### ADR-20 Examination evidence and institutional authority

Accepted 2026-12-27 · [Decision map](planning-decisions.md)

**Context.** An institution may teach a tool absent from Ether's official bundle. A learner may use a valid method that no parser recognizes. Basing completion on findings would discard useful work and make the curriculum depend on parser coverage.

**Decision.** The institution supplies the activity, allowed integrations, collection policy and submission destination. Ether supervises authorized registered tools and supplies execution evidence under the agreed integration contract. CyGuide conducts the attempt, captures the permitted evidence, collects answers and delivers the submission. The institution determines academic correctness, including any automated grading.

**Consequences.** An attempt can contain many actions and zero findings. Record missing or redacted evidence explicitly. Keep optional tutor output and model inferences separate from the examination record. A delivery receipt establishes submission status only. Reinterpreting a file later cannot change a grade in CyGuide.

**Acceptance example.** Two learners use a privately registered text formatter with no structured extraction. One retries after a failure. For a policy allowing timestamps and submitted files only, each submission contains only that attempt's permitted data. Neither includes a transcript, inferred methodology or score. The same workflow must work offline from AI services.

### ADR-21 Learning application

Accepted 2026-12-28 · [Glossary](../../GLOSSARY.md) · [Decision map](planning-decisions.md)

Maintaining a second investigation engine would duplicate Ether. CyGuide owns education and independent practice. Ether owns general investigation, tool registration, execution, process supervision, parsing and execution safeguards. Keep existing workflows while evolving these four modules incrementally.

| Module | Interface and responsibility |
| --- | --- |
| Presentation | Textual Home, Learn, Practice and Settings render state and submit learner intent through existing facades. Keep the active environment visible. |
| Session coordination | Select the environment, scope identity and runtime state, resolve in-flight operations and enforce policy before every transition or action. |
| Learning engine | Navigate ordered activities, explain supported tools and request authorized execution through Ether. Curriculum works independently of discovery. |
| Provider connector | Hide discovery, authentication, capability negotiation, retrieval and synchronization behind one interface shared by fixtures and remote providers. |

Personal Learn and Practice remain usable without an institution or AI. Preserve shortcuts and CLI compatibility. Prototype keyboard navigation before changing visual layouts. Keep policy checks below presentation so alternate entry points cannot bypass them.

### ADR-22 Provider integration

Accepted 2026-12-28

One client must work with independently operated backends. Publish the CyGuide Integration Protocol (CIP) as HTTPS JSON with OpenAPI, JSON Schema, examples and conformance checks in this repository. Cover discovery, identity, profiles, capabilities, curriculum, policies, responses, progress, typed errors and compatibility. Defer assessment operations to an extension.

A confirmed HTTPS URL, portable profile or preconfigured distribution enters the same discovery flow. Use `/.well-known/cyguide.json` to identify the institution, API base and authentication configuration. Confirm actual domains in protected UI. Verify signed profiles against independently provisioned authorities separately from application integrity. Require revalidation on issuer or destination changes. Suspend protected operations on trust failure, including redirects to unverified origins. Allow private networks with valid trust configuration.

Use the system browser and [native authorization code flow](https://www.rfc-editor.org/rfc/rfc8252) with S256 PKCE as a public OIDC client. Validate transaction binding, exact issuer, token signature, audience, expiry and nonce. Never collect institutional passwords. Optional [device authorization](https://www.rfc-editor.org/rfc/rfc8628) requires equivalent verified identity. External systems own authentication policy, access, enrollment, hosting and grading. CyGuide requires no central account, directory, SSO broker or vendor-specific logic.

Keep a runnable fictional backend with independent dependencies outside the client wheel. Demonstrate two providers and deterministic test identities. It serves integration testing and documentation. Production operation belongs to the adopter.

### ADR-23 Curriculum compatibility

Accepted 2026-12-28

Providers adopt features at different times. Version CIP independently from application releases and version activity types individually. Keep changes additive within a protocol major, document support windows and refuse incompatible versions clearly. Check required capabilities before starting. Never silently skip required work.

A course orders lessons directly or through modules. Begin with formatted text, registered tool interaction, guided exercises and responses. Validate bounded declarative content and neutralize terminal controls. Reject executable extensions, arbitrary scripts and implicit shell fallback. Opening a lesson never runs a tool. Require explicit confirmation and intersect Ether, application, environment and activity permissions. A missing adapter blocks that action without hiding unrelated lessons.

Fetch authorized material on demand. The backend decides access and completion. Display pending work separately until acknowledgement and resume from the last confirmed checkpoint. Stop protected access when authorization cannot be confirmed. Offline installation and personal practice remain possible.

### ADR-24 Session privacy

Accepted 2026-12-28

Scope institutional state by trusted institution, issuer and subject. Never merge by email. Keep short-lived access tokens in memory and durable credentials in secure OS storage only. Fall back to memory and require sign-in again. Temporary use saves no account identity or credentials. On switching, resolve active work, cancel outstanding requests, reject late replies and clear protected runtime state. On removal warn about unsent work, revoke where supported and erase local profile, references, preferences and credentials. Preserve other environments and remote records.

Persist public profiles and permitted preferences only by default alongside secure credentials. Keep protected catalogs, lessons, questions, histories, responses, outputs, AI conversations and pending evidence in memory. Exclude them from logs, temporary files, crash reports, local session databases, caches and exports. Require explicit selection for personal files. Disable automatic telemetry. Offer user-reviewed, sanitized diagnostics. This limits application persistence. It cannot prevent screen capture, terminal scrollback, OS swap or a modified client.

Institutional AI is off by default. Require authorization for each provider and each category of context, including local models. Never inherit personal keys or forward content automatically. Personal use remains independent of institutional restrictions.

### ADR-25 Distribution and assessment limits

Accepted 2026-12-28 · Extends ADR-20

Distribute one unchanged application directly or through institutional mirrors. Public profiles may supply constrained artwork, name, theme, terminology and support links. Retain CyGuide attribution and protected security UI. Reject secrets, scripts, arbitrary styling and installation instructions that run code. Users or managed administrators control upgrades. A backend may reject incompatible versions without installing software.

For future assessments disclose collection and destination before consuming an attempt. Enforce supported application restrictions and refuse unsupported mandatory ones. Collect only permitted evidence, exclude tutor inferences and keep attempts separate. Treat client evidence as untrusted. Supervision, infrastructure, academic decisions and independent integrity checks remain external.

Recover acknowledged work from the provider after reauthentication. Preserve the original deadline through downtime. Never replay commands. Expired attempts allow submission recovery only. Use stable submission identifiers, status checks and verified receipts to avoid duplicates. A crash can lose unacknowledged work under the memory-only policy. Do not promise durable offline queues.
