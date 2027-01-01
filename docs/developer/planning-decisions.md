# CyGuide decision map

[Glossary](../../GLOSSARY.md) · [Architecture](ARCHITECTURE.md) · [Roadmap](ROADMAP.md)

Use [roadmap #40](https://github.com/h45-labs/cyguide/issues/40) and the [delivery order](ROADMAP.md#delivery) to plan work. Check integrated tests and release documentation before describing a feature as shipped.

| Area | Decision |
| --- | --- |
| [UI standards](ui/README.md) | Apply the [visual reference](../../DESIGN.md) to changed controls and verify each redesigned screen against the [checklist](ui/verification.md#screen-checklist). |
| [Navigation](ui/interactions.md) | Home opens the Learn catalogue or Practice dashboard. A tool opens Learning Mode and a session opens Power Mode. Preserve existing shortcuts, CLI commands and operation without an account or AI. |
| [Local courses](ARCHITECTURE.md#local-courses) | Course data sets the lesson order. Reading a lesson requires no tool or recipe. Tool references never launch commands. |
| [Execution](ARCHITECTURE.md#ether-integration-boundary) | Ether owns general investigation and tool execution. Check registration, installation and permission separately. Never fall back to a shell for an unknown or disallowed tool. |
| [Module ownership (#78)](ARCHITECTURE.md#current-application) | `.cyglab` persistence is owned by `coordination/checkpoints.py`, configuration/key profiles by `coordination/config_service.py`, and app runtime lifecycle by `coordination/runtime.py`. UI screens remain thin, `style.css` is split into per-screen TCSS under `ui/styles/`, Textual patching is explicit in `ui/compat.py`, screen filenames are aligned (`home.py` / `dashboard.py`), and the root stays free of generated or scratch artifacts. |
| Tutoring | Explanations are optional. Learners can complete a tool run without a model or structured findings. |
