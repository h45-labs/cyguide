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
