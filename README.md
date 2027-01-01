<p align="center">
  <h1 align="center">CyGuide</h1>
  <p align="center"><b>Terminal-first cybersecurity learning powered by Ether.</b></p>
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

CyGuide is an open-source terminal application for learning and practising cybersecurity independently. Ether powers tool execution. Explore registered tools in Learning Mode, practice independently in Power Mode, and optionally ask an AI tutor for explanations. You can start without an account or AI subscription.

**Open [Home](docs/user/USER_MANUAL.md#personal-home)** with `uv run cyg`. Press **L** for Learn, **P** for Practice, **S** for Settings, or **F1** for Help. **Esc** returns from Learn to Home; on Practice, **Esc** cancels any active mode (delete, organize, or history) first and returns to Home from normal mode. Use the arrows to choose a tool category or recent session. On later launches, press **Enter** on **Resume** to reopen your latest work.

Learn opens the tool catalogue. Practice opens the workspace dashboard. See the [roadmap](docs/developer/ROADMAP.md) for the personal learning priorities.

<p align="center">
  <a href="assets/demo.mp4">
    <img src="assets/powermode.png" alt="CyGuide Power Mode demo" width="100%">
  </a>
  <br>
  <a href="assets/demo.mp4">Watch the terminal walkthrough</a>
</p>

---

## Start learning

Use a local lab or an explicitly authorized target. Personal practice works without an account. Tool executables may require separate installation.

| Goal | Where to start |
| --- | --- |
| Understand a tool | In Learning Mode, choose a recipe, review its arguments and inspect the result. |
| Practice independently | In Power Mode, manage concurrent tasks and inspect related findings. |
| Return to a lab | Save a personal Learning Mode checkpoint or reopen a local workspace. |
| Teach a class | Follow the [local lab guide](docs/user/ACADEMIC_LAB_GUIDE.md) and review selected artifacts together. |

## Current interface

### 1. Power Mode (Multi-Tab Concurrent Workbench)
Run multiple asynchronous security tools concurrently, interact with live target graphs, and resolve `$TARGET`, `$PORT`, and `$SERVICE` variables on the fly:
<p align="center">
  <img src="assets/powermode.png" alt="CyGuide Power Mode" width="100%">
</p>

### 2. Dashboard Hub (Workspace & Session Management)
Group personal practice sessions by workspace and return to saved work.
<p align="center">
  <img src="assets/dashboard.png" alt="CyGuide Dashboard Hub" width="100%">
</p>

### 3. Guided Learning Mode & Interactive Tool Browser
Review tool settings, take notes and save personal checkpoints. AI explanations are optional.
<p align="center">
  <img src="assets/learning_mode.png" alt="CyGuide Guided Learning Mode" width="100%">
</p>
<p align="center">
  <img src="assets/learning_mode_tools.png" alt="CyGuide Learning Mode Tool Selection" width="100%">
</p>

### 4. In-App Diagnostics & Unified Command Palette
Use the command palette to inspect tool availability and configure the application.
<p align="center">
  <img src="assets/tool_health.png" alt="CyGuide Tool Health Diagnostics" width="100%">
</p>
<p align="center">
  <img src="assets/command_palette.png" alt="CyGuide Command Palette" width="100%">
</p>

### 5. Command line
Run diagnostics and manage local sessions without opening the terminal interface.
<p align="center">
  <img src="assets/cli.png" alt="CyGuide CLI Interface & Subcommands" width="100%">
</p>

---

## Quickstart

For the published package, install with `pipx install cyguide`. To run this checkout with the [verified Ether source](docs/developer/ROADMAP.md#integration-and-rollback), use the following commands from the repository root.

```bash
uv sync --extra dev
uv run cyg --help
uv run cyg --no-ai
```

Run `cyg doctor` to inspect local dependencies. The `--no-ai` flag disables the tutor. Tools may still access the network.

## Architecture and documentation

CyGuide owns the terminal interface, learning workflow and session coordination. [Ether](https://github.com/h45-labs/ether) provides registered tools, supervised execution, finding models and graph storage. The development checkout uses `ether-core==0.1.5` from a specific verified revision. Published package compatibility has its own release check.

- [Documentation hub](docs/README.md) · [User manual](docs/user/USER_MANUAL.md) · [Glossary](GLOSSARY.md)
- [Architecture](docs/developer/ARCHITECTURE.md) · [Storage](docs/developer/DATABASE.md) · [Benchmarks](docs/benchmarks/README.md)
- [Roadmap](docs/developer/ROADMAP.md) · [Contributing](CONTRIBUTING.md) · [Security](.github/SECURITY.md)

---

## Author & Maintainer

**CyGuide** was built by **Harshwardhan Patil ([@h45sh](https://github.com/h45sh))** at **[h45 Labs](https://h45sh.com)**.

---

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## Brand & Trademark

The source code in this repository is open source under its respective license. The **h45 Labs** name, **CyGuide** name, logos, and visual marks are trademarks of **h45 Labs** (`h45sh.com`). Forks and derivative distributions may freely use and modify the code under the license terms, provided they rebrand and do not imply official endorsement by h45 Labs.

