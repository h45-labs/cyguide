# Contributing to CyGuide

Thank you for your interest in contributing to CyGuide!

For the engine split, start with [the integration boundary](docs/developer/ARCHITECTURE.md#ether-integration-boundary) and [wheel verification](docs/developer/ROADMAP.md#integration-and-rollback). Tool adapters and finding schemas live in [Ether](https://github.com/h45-labs/ether).

For terminal UI changes, use the [design system](DESIGN.md) and verify the keyboard path at the [review sizes](DESIGN.md#layout).

1. **[Verification & Automated CI](docs/user/CONTRIBUTING.md#5-running-verification--continuous-integration)**: Running pytest, Ruff, and `./scripts/verify.sh`.
2. **[Code Standards & Ergonomics](docs/user/CONTRIBUTING.md#6-code-standards--developer-ergonomics)**: Ruff linting, formatting, and pre-commit hooks.
3. **[Conventional Commits](docs/user/CONTRIBUTING.md#7-pull-request--commit-standards)**: Commit message formatting and PR guidelines.
