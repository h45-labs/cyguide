<p align="center">
  <h1 align="center">CyGuide</h1>
  <p align="center"><b>The deterministic terminal workstation & pedagogical lab for cybersecurity tools.</b></p>
  <p align="center">by <a href="https://h45sh.com">h45 Labs</a></p>
  <p align="center">
    <a href="https://pypi.org/project/cyguide/">PyPI</a> ·
    <a href="docs/README.md">Documentation Hub</a> ·
    <a href="docs/developer/ROADMAP.md">Roadmap</a> ·
    <a href="CONTRIBUTING.md">Contributing</a> ·
    <a href=".github/SECURITY.md">Security Policy</a> ·
    <a href="assets/demo.mp4">Video Walkthrough</a> ·
    <a href="https://h45sh.com/products/cyguide">Website</a>
  </p>
</p>

<p align="center">
  <a href="https://github.com/h45-labs/cyguide/actions/workflows/ci.yml"><img src="https://github.com/h45-labs/cyguide/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="https://github.com/h45-labs/cyguide/actions/workflows/codeql.yml"><img src="https://github.com/h45-labs/cyguide/actions/workflows/codeql.yml/badge.svg" alt="CodeQL"></a>
  <a href="https://pypi.org/project/cyguide/"><img src="https://img.shields.io/pypi/v/cyguide.svg" alt="PyPI"></a>
  <a href="https://pypi.org/project/cyguide/"><img src="https://img.shields.io/pypi/pyversions/cyguide.svg" alt="Python"></a>
  <a href="https://github.com/h45-labs/cyguide/pkgs/container/cyguide"><img src="https://img.shields.io/badge/docker-ghcr.io-blue.svg" alt="Docker"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-green.svg" alt="License: MIT"></a>
</p>

CyGuide transforms penetration testing and security learning from disorganized terminal tabs into an integrated, stateful terminal workstation. It orchestrates industry-standard security tools (`nmap`, `gobuster`, `nikto`, `whois`, `subfinder`, `dnspython`, `searchsploit`, `ffuf`, `nuclei`, `sqlmap`, `netexec`), normalizes their outputs into a live entity graph, resolves contextual target variables dynamically, and provides real-time explanations through local (Ollama) or cloud AI models—backed by strict subprocess isolation, SSRF gating, and token spend guardrails.

<p align="center">
  <a href="assets/demo.mp4">
    <img src="assets/powermode.png" alt="CyGuide Power Mode Terminal Workstation Demo" width="100%">
  </a>
  <br>
  <a href="assets/demo.mp4">🎬 <b>Watch the Full Terminal Workstation Video Walkthrough (assets/demo.mp4)</b></a>
</p>

---

## Why CyGuide?

* **No More Terminal Tab Chaos**: Run multiple reconnaissance tools concurrently with dedicated tabs, active job monitoring, and instant output review.
* **Stateful Entity Graph**: Discoveries (hosts, open ports, endpoints, DNS records, vulnerabilities) automatically link together in a deterministic graph using SHA-256 Primary Identity Keys (PIKs).
* **Universal Variable Injection**: Click any node in your target tree to bind variables (`$TARGET`, `$PORT`, `$SERVICE`) into subsequent commands without retyping IP addresses.
* **Deterministic Execution & Safety Guardrails**: Non-shell subprocess execution vectors (`asyncio.create_subprocess_exec`), Link-Local/cloud metadata SSRF gating (`169.254.0.0/16`), and child environment secret scrubbing protect operator credentials.
* **Offline-First AI Tutor with Token Guardrails**: Get immediate, structured breakdowns of scan results and security recommendations powered by local Ollama models or cloud APIs, guarded by token spend caps (`max_tokens: 1500`), automatic 429 rate-limit backoff, and sensitive artifact redaction.
* **Portable Engagement Archives**: Export investigations into standalone `.db` archives and Markdown reports (`cyg session export`). Instructors can import (`cyg session import`) and replay a student's exact methodology step-by-step.

---

## Workstation Interface

CyGuide features two distinct terminal operational modes and an integrated diagnostic suite:

### 1. Power Mode (Multi-Tab Concurrent Workbench)
Run multiple asynchronous security tools concurrently, interact with live target graphs, and resolve `$TARGET`, `$PORT`, and `$SERVICE` variables on the fly:
<p align="center">
  <img src="assets/powermode.png" alt="CyGuide Power Mode" width="100%">
</p>

### 2. Dashboard Hub (Workspace & Session Management)
Organize complex penetration tests and CTFs into discrete workspaces and isolated sessions with full archive, rename, and export support (`Ctrl+N`, `Ctrl+S`):
<p align="center">
  <img src="assets/dashboard.png" alt="CyGuide Dashboard Hub" width="100%">
</p>

### 3. Guided Learning Mode & Interactive Tool Browser
Explore tool recipes, inspect command flags before execution, and receive AI-guided security breakdowns and hardening steps. Features universal multi-tool lab progression (retaining per-tool flags/targets as you switch between tools), unified knowledge graph tracking (`Ctrl+G`), lab notes with direct Markdown export, and full lab session quicksave checkpoints (`.cyglab`, `Ctrl+S` / `Ctrl+O`):
<p align="center">
  <img src="assets/learning_mode.png" alt="CyGuide Guided Learning Mode" width="100%">
</p>
<p align="center">
  <img src="assets/learning_mode_tools.png" alt="CyGuide Learning Mode Tool Selection" width="100%">
</p>

### 4. In-App Diagnostics & Unified Command Palette
Inspect security binary availability on `$PATH` in real time with `Ctrl+P` -> **Tool Health**, and configure AI providers, database paths, and custom plugins:
<p align="center">
  <img src="assets/tool_health.png" alt="CyGuide Tool Health Diagnostics" width="100%">
</p>
<p align="center">
  <img src="assets/command_pallete.png" alt="CyGuide Command Palette" width="100%">
</p>

### 5. Domain-Driven CLI & Headless Operations (`cyg` CLI)
Audit system readiness, inspect security tool ecosystems, manage workspaces, and export forensic graphs directly from your terminal:
<p align="center">
  <img src="assets/cli.png" alt="CyGuide CLI Interface & Subcommands" width="100%">
</p>

---

## Architecture Overview

CyGuide is built on top of [`ether-core`](https://github.com/h45-labs/ether) (`ether-core==0.1.5`), separating presentation and pedagogy from deterministic process supervision:

```text
┌────────────────────────────────────────────────────────────────────────┐
│                      Textual TUI & Pedagogy Layer                      │
│  • cyguide/ui/          Dashboard Hub, Guided Learning Mode, Power Mode│
│  • cyguide/pedagogy/    .cyglab checkpoints, curriculum & Ollama tutor │
│  • cyguide/cli/         cyg lab, session, workspace, tool & doctor CLI │
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Coordination & Common Contracts
┌───────────────────────────────────▼────────────────────────────────────┐
│                    cyguide/coordination/ & common/                     │
│  • Workspace/engagement mapping, AI guardrail routing & session helpers│
└───────────────────────────────────┬────────────────────────────────────┘
                                    │ Supervised Execution & GraphStore
┌───────────────────────────────────▼────────────────────────────────────┐
│                        ether-core (== 0.1.5)                           │
│  • ActionGateway (SSRF & Scope Policy)  • LogSpooler (64KB Disk Spool) │
│  • GraphStore (SQLite WAL + SHA-256 PIKs) • Pluggable Tool Adapters    │
└────────────────────────────────────────────────────────────────────────┘
```

* **`cyguide/ui` & `cyguide/pedagogy`**: Keyboard-driven Textual TUI, `.cyglab` lab quicksave checkpoints, Markdown note export, and local Ollama / cloud AI tutor with token spend caps.
* **`cyguide/coordination` & `cyguide/common`**: Session lifecycle, engagement scope enforcement, and configuration helpers.
* **`cyguide/cli`**: Headless `cyg` commands (`cyg lab start`, `cyg doctor`, `cyg session`, `cyg workspace`, `cyg tool`).
* **`ether-core` Substrate**: Upstream process supervision, `ActionGateway`, `GraphStore` (SQLite WAL + PIK deduplication), and tool adapters.

---

## Quickstart

The commands below install the latest published release. For the unreleased engine migration, use `uv sync --extra dev` from the checkout. This selects the [verified Ether revision](docs/developer/ROADMAP.md#integration-and-rollback) without a sibling checkout.

```bash
pipx install cyguide
cyg doctor
cyg lab start
```

To read the [sample provider courses](docs/user/USER_MANUAL.md#provider-courses) from this checkout, run `uv run cyg courses examples/courses/atlas.json examples/courses/birch.json`. No scanner or AI account is needed.

For full installation options (Docker, PyPI, source, `./scripts/install_deps.sh`, native OS package managers), AI configuration (Ollama & cloud), `cyg session` / `cyg lab` commands, and keyboard shortcuts, see the **[CyGuide User Manual](docs/user/USER_MANUAL.md)**.

---

## Documentation Hub

Our complete documentation is organized using the **[Diátaxis Framework](docs/README.md)**:

* **[User Manual](docs/user/USER_MANUAL.md)**: Installation, tool dependencies, TUI workflows, CLI commands, and hotkeys.
* **[Documentation Master Hub](docs/README.md)**: Central portal with role-based reading paths.
* **[Architecture & Domain Context](docs/developer/ARCHITECTURE.md)** · **[Database](docs/developer/DATABASE.md)** · **[Schema Registry](docs/developer/SCHEMA_REGISTRY.md)** · **[Roadmap](docs/developer/ROADMAP.md)**
* **[Contributing Guide](docs/user/CONTRIBUTING.md)** · **[Security Policy](.github/SECURITY.md)**

---

## Author & Maintainer

**CyGuide** was built by **Harshwardhan Patil ([@h45sh](https://github.com/h45sh))** at **[h45 Labs](https://h45sh.com)**.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Brand & Trademark

The source code in this repository is open source under its respective license. The **h45 Labs** name, **CyGuide** name, logos, and visual marks are trademarks of **h45 Labs** (`h45sh.com`). Forks and derivative distributions may freely use and modify the code under the license terms, provided they rebrand and do not imply official endorsement by h45 Labs.

