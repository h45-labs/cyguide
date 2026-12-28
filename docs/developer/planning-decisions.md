# CyGuide decision map

[Glossary](../../GLOSSARY.md) · [Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md)

Use [roadmap #40](https://github.com/h45-labs/cyguide/issues/40) and the [delivery order](ROADMAP.md#delivery) to plan work. Check integrated tests and release documentation before describing a feature as shipped.

| Area | Decision |
| --- | --- |
| Navigation | Learn opens Learning Mode and Practice opens Power Mode in the planned [personal dashboard](https://github.com/h45-labs/cyguide/issues/52). Preserve existing keyboard shortcuts and CLI commands. Both modes must work without an account or AI. |
| [Local courses](ARCHITECTURE.md#fictional-course-preview) | Course data sets the lesson order. Reading a lesson requires no tool or recipe. Tool references never launch commands. |
| [Execution](ARCHITECTURE.md#ether-integration-boundary) | Ether owns general investigation and tool execution. Check registration, installation and permission separately. Never fall back to a shell for an unknown or disallowed tool. |
| Tutoring | Explanations are optional. Learners can complete a tool run without a model or structured findings. |
