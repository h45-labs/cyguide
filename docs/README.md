# CyGuide documentation

CyGuide teaches cybersecurity through guided tool use and independent practice in a terminal. Start with the personal workflow below. These pages follow the development checkout. An installed release may differ, so check `cyg --version` and `cyg --help` before following a command example.

## Start a personal lab

1. Follow the [installation guide](user/USER_MANUAL.md). In a development checkout, run `uv sync --extra dev` and activate `.venv`.
2. Run `cyg doctor` to check local dependencies. A registered integration may still need a separate executable.
3. Run `cyg lab start` in one terminal. Leave the loopback target running.
4. Run `cyg --no-ai` in another terminal. Open Learning Mode and use only a target you have permission to test. Stop the local server with Ctrl+C when finished.

| Task | Read |
| --- | --- |
| Configure tools, optional AI, keyboard shortcuts and CLI commands | [User manual](user/USER_MANUAL.md) |
| Run an offline class exercise and review a learner's results | [Classroom lab guide](user/ACADEMIC_LAB_GUIDE.md) |
| Distinguish workspaces, activities, findings and evidence | [Glossary](../GLOSSARY.md) |
| Preview fictional provider lessons from a checkout | [Learning Mode preview](developer/ARCHITECTURE.md#fictional-course-preview) |
| Understand which changes belong in Ether | [Architecture](developer/ARCHITECTURE.md) |
| Work with local sessions, settings and checkpoints | [Storage](developer/DATABASE.md) |
| Interpret structured findings | [Generated Ether schema registry](developer/SCHEMA_REGISTRY.md) |
| Reproduce performance measurements | [Benchmark report](benchmarks/README.md) · [Standalone dashboard](benchmarks/preview.html) |
| Develop, test and submit a change | [Contributor guide](user/CONTRIBUTING.md) · [Security policy](../.github/SECURITY.md) |

## Institutional integration is planned

The [decision map](developer/planning-decisions.md) establishes what CyGuide will support. The [CyGuide Integration Protocol](developer/ARCHITECTURE.md#adr-22-provider-integration) will connect one application to independently operated backends. Institutional sign-in, protected course delivery and assessment submissions are future capabilities. Personal checkpoints and exported sessions cannot provide those guarantees.

The [roadmap](developer/ROADMAP.md) describes readiness criteria. [GitHub #40](https://github.com/h45-labs/cyguide/issues/40) tracks current priorities and integrated evidence. Use the [changelog](../CHANGELOG.md) for release history.
