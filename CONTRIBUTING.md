# Contributing to CyGuide

Thank you for your interest in contributing to CyGuide!

For the engine split, start with [the integration boundary](docs/developer/ARCHITECTURE.md#ether-integration-boundary) and [wheel verification](docs/developer/ROADMAP.md#integration-and-rollback). Tool adapters and finding schemas live in [Ether](https://github.com/h45-labs/ether).

For terminal UI changes, start with [DESIGN.md](DESIGN.md), follow the [UI standards](docs/developer/ui/README.md) and record the results of the [screen checks](docs/developer/ui/verification.md).

1. **[Verification & Automated CI](docs/developer/CONTRIBUTING.md#5-running-verification--continuous-integration)**: Running pytest, Ruff, and `./scripts/verify.sh`.
2. **[Code Standards & Ergonomics](docs/developer/CONTRIBUTING.md#6-code-standards--developer-ergonomics)**: Ruff linting, formatting, and pre-commit hooks.
3. **[Conventional Commits](docs/developer/CONTRIBUTING.md#7-pull-request--commit-standards)**: Commit message formatting and PR guidelines.
