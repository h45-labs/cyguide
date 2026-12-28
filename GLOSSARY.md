# CyGuide glossary

These terms describe the [accepted design](docs/developer/planning-decisions.md). See the [roadmap](docs/developer/ROADMAP.md) for delivery status.

## Access

- **Environment** — Personal or institutional context that owns the active identity, preferences and permissions. Changing between Learn and Practice keeps the same environment.
- **Provider** — External system implementing the CyGuide Integration Protocol (CIP). Its operator is immaterial to the client. An AI provider is a separate, optional service.
- **Profile** — Public configuration for discovering and displaying an institution. Importing one grants no access.
- **Institutional session** — Authenticated access scoped to a trusted institution, issuer and subject. A temporary session leaves no saved account. This differs from the existing SQLite investigation Session and Ether's running ExecutionSession.
- **Capability** — Versioned behaviour supported by the client and provider. Availability also requires authorization.
- **Policy** — Restrictions on an environment or activity. Policies can only narrow existing permissions.

## Learning

- **Learn** — Planned label for Learning Mode, including guided exploration and courses.
- **Practice** — Planned label for Power Mode, preserving independent tool use.
- **Course** — Provider-ordered lessons, optionally grouped into modules. The tool registry cannot determine membership or ordering.
- **Lesson** — An ordered collection of activities. A lesson can require zero tools.
- **Activity** — A typed, versioned interaction implemented by CyGuide. An exercise can request a learner response. A tool activity can request an authorized action through Ether.
- **Checkpoint** — Progress acknowledged by the provider. Pending work is visible separately and can be lost on exit.

## Assessment

- **Attempt** — One isolated assessment run with its own identifier, policy and original deadline.
- **Evidence** — Disclosed, authorized records attributable to one attempt, including any collection gaps. A parsed finding is optional.
- **Receipt** — Provider acknowledgement of a specific submission. It establishes delivery only. A grade is a separate academic decision.

## Personal practice and Ether

- **Workspace** — A local grouping of sessions. A workspace can organize one practice lab. It does not confer institutional access.
- **Session** — A local timeline of actions and findings. A session archive can transfer stored records. It cannot reconstruct every terminal interaction.
- **Lab checkpoint** — A personal `.cyglab` file for restoring Learning Mode state. Unlike a provider checkpoint, it is written to disk and controlled by the learner.
- **Registered tool** — An Ether integration with a manifest and adapter. Registration, installation, permission to run and availability of a lesson are separate checks.
- **Recipe** — Optional tool metadata that helps a learner prepare arguments. A recipe is independent of the provider's course order.
- **Action** — A request to perform work. Ether's gateway applies execution policy. An ExecutionSession manages running work and output.
- **Finding** — A structured observation in an [Ether schema](docs/developer/SCHEMA_REGISTRY.md). The schema's primary identity key (PIK) fields identify the observation for merging. Findings are optional.
- **Entity graph** — Related findings stored as nodes and edges by Ether's GraphStore. The graph describes observations, while the timeline records activity.
- **Submission** — Answers, selected artifacts and allowed evidence sent to a verified destination under the assessment policy.
