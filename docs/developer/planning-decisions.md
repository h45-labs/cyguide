# CyGuide decision map

Accepted 2026-12-27 · [ADR-20](ARCHITECTURE.md#adr-20-examination-evidence-and-institutional-authority) · [Roadmap](ROADMAP.md)

These decisions describe intended behavior. Treat a capability as shipped only when integrated tests and release documentation establish it.

| ID | Decision |
| --- | --- |
| C1 | CyGuide is an open-source learning and examination client. Independent providers supply their own backends, curricula and institutional services. Educators should be able to define activities without writing adapters. |
| C2 | Courses, lessons and examinations belong to the provider's curriculum. A course may use no tools. Tool manifests do not determine curriculum order or assessment criteria. |
| C3 | Every executable tool must have an Ether manifest and adapter and be authorized for the activity. Private registrations are valid. Official inclusion and structured extraction are optional. |
| C4 | An institution can restrict an examination to approved tools and versions. An unknown or disallowed command must not trigger an implicit shell fallback. |
| C5 | Institutions choose per examination which answers, artifacts, learner explanations, commands, arguments, streams, timestamps, retries, corrections and failures to collect. Explain collection before the attempt. Minimize collection and apply redaction, access and retention controls. |
| C6 | Attribute evidence to the individual attempt. Preserve order, provenance and capture gaps. Record observable events separately from the learner's explanation of their method. Deliver the submission to the designated institution. |
| C7 | The institution owns answer keys, rubrics, verification, partial credit, AI grading policy, appeals, results and dashboards. Automated evaluation can run on its backend. CyGuide supplies evidence without computing scores or recommending adjustments. |
| C8 | Optional tutoring and interpretation serve learning. Exclude Ether AI conclusions from examination evidence used for marking. Completion and submission work without AI or structured findings. |
| C9 | Use [roadmap #40](https://github.com/h45-labs/cyguide/issues/40) and independently verifiable child issues for delivery. Keep strategy and rationale in Git. Introduce clusters only when several tasks require coordination across milestones. |

## Superseded proposals

Earlier proposals placed a hybrid grader, confidence ranges and instructor analytics inside CyGuide. C7 assigns those choices to institutions, including any preference for deterministic formal examinations. C3 replaces the proposal to run arbitrary unregistered tools. An unfamiliar tool can be independently registered and produce no findings.
