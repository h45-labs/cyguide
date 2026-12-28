# CyGuide decision map

Updated 2026-12-28 · [Glossary](../../GLOSSARY.md) · [ADR-21–25](ARCHITECTURE.md#adr-21-learning-application) · [ADR-20](ARCHITECTURE.md#adr-20-examination-evidence-and-institutional-authority) · [Roadmap](ROADMAP.md)

These decisions describe intended behavior. Treat a capability as shipped only when integrated tests and release documentation establish it.

| ID | Decision |
| --- | --- |
| C1 | CyGuide is a terminal-first cybersecurity learning client powered by Ether. Personal learning and practice work independently. Assessment delivery follows institutional learning. Independent providers supply their own backends, curricula and institutional services. Educators should be able to define activities without writing adapters. |
| C2 | Courses, lessons and examinations belong to the provider's curriculum. A course may use no tools. Tool manifests do not determine curriculum order or assessment criteria. |
| C3 | Every executable tool must have an Ether manifest and adapter and be authorized for the activity. Private registrations are valid. Official inclusion and structured extraction are optional. |
| C4 | An institution can restrict an examination to approved tools and versions. An unknown or disallowed command must not trigger an implicit shell fallback. |
| C5 | Institutions choose per examination which answers, artifacts, learner explanations, commands, arguments, streams, timestamps, retries, corrections and failures to collect. Explain collection before the attempt. Minimize collection and apply redaction, access and retention controls. |
| C6 | Attribute evidence to the individual attempt. Preserve order, provenance and capture gaps. Record observable events separately from the learner's explanation of their method. Deliver the submission to the designated institution. |
| C7 | The institution owns answer keys, rubrics, verification, partial credit, AI grading policy, appeals, results and dashboards. Automated evaluation can run on its backend. CyGuide supplies evidence without computing scores or recommending adjustments. |
| C8 | Optional tutoring and interpretation serve learning. Exclude Ether AI conclusions from examination evidence used for marking. Completion and submission work without AI or structured findings. |
| C9 | Use [roadmap #40](https://github.com/h45-labs/cyguide/issues/40) and independently verifiable child issues for delivery. Keep strategy and rationale in Git. Introduce clusters only when several tasks require coordination across milestones. |
| C10 | Learn and Practice preserve the existing modes. Ether owns general investigation and execution. Keep transport, identity and policy out of presentation. |
| C11 | One application connects through CIP. Keep public branding separate from authority, expose actual domains and ship a fictional reference backend separately from the client wheel. |
| C12 | Negotiate protocol and activity versions independently. Reject unsupported mandatory activities. Policies only narrow access. |
| C13 | Institutional content is online only. Separate identities, credentials and runtime state. Keep protected data out of persistent client storage. Resume acknowledged progress from the provider. |
| C14 | Institutional AI requires explicit approval of provider and shared context. Personal secrets stay personal. No automatic telemetry. |
| C15 | Recover assessments from confirmed server state without replay or deadline reset. Verify receipts on retries. Unacknowledged memory-only work can be lost. |

## Superseded proposals

Earlier proposals placed a hybrid grader, confidence ranges and instructor analytics inside CyGuide. C7 assigns those choices to institutions, including any preference for deterministic formal examinations. C3 replaces the proposal to run arbitrary unregistered tools. An unfamiliar tool can be independently registered and produce no findings.
