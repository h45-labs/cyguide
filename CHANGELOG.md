# Changelog

All notable changes to the CyGuide project are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Added
- **Unified Algorithmic Deep Module**: Bitwise Patricia Radix Trie (`IPRadixTrie`), Disjoint-Set Union (`DisjointSet`), MinHash locality-sensitive hashing (`MinHash`), dynamic programming 0/1 Knapsack token optimizer (`knapsack_01`), and probabilistic query filter (`BloomFilter`) provided by upstream `ether` and re-exported in `cyguide.common`.
- **Graph Intelligence Engine**: In-memory graph analytics engine (`GraphAnalyticsEngine`) from upstream `ether` (integrated via `cyguide.coordination.power_facade`) computing Brandes betweenness centrality for choke-point detection, Tarjan's strongly connected components (SCC) for cyclic attack loops, shortest attack path traversals, and blast-radius compromise calculations.
- **Headless CLI 2.0 (`cyg`)**: Fully decoupled POSIX command architecture with domain subcommands (`workspace`, `session`, `tool`, `lab`, `doctor`) supporting rich terminal formatting and universal `--json` serialization for automated pipelines.
- **Embedded Mock Practice Server**: Local loopback web server (`cyg lab start`) and `.cyglab` universal checkpoint archives for hermetic, verifiable offline training exercises.
- **Streamlined Test Architecture**: Universal adapter fuzzing, AST architectural layer DAG guards, and property-based mathematical verification suites.

### Changed
- **Phase 1 UI Sign-Off**: Completed personal UI review across Home, Learn, Practice, Power Mode, Learning Mode, and Settings with inline checkpoint management (`#71`–`#76`).
- **Phase 1.5 Architecture & UI Modularization (`#77`–`#81`)**:
  - Extracted coordination and reporting seams: `cyguide/coordination/checkpoints.py`, `cyguide/coordination/config_service.py`, `cyguide/coordination/reporter.py`, and `cyguide/coordination/runtime.py`.
  - Extracted `cyguide/ui/widgets/command_palette.py` and `cyguide/ui/widgets/scrollbar.py`, split screen stylesheets into `cyguide/ui/styles/*.tcss`, and aligned screen filenames (`home.py`, `dashboard.py`).
  - Removed the unused `pyperclip` dependency and import-time compatibility patches.
  - Defaulted interactive `PowerWorkspaceFacade` execution policy to `GatePolicy.UNRESTRICTED` while preserving explicit `GatePolicy.SAFE` / `EngagementScope` enforcement.
  - Enforced Phase 1.5 AST architecture guards and consolidated verification suites (`#81`).
  - Deepened core seams post-Phase 1.5: centralized `StoragePaths.for_database` (removed unused `migrations.py` shim), extracted `PracticeBoardState` and dashboard detail snapshots, unified Ollama/cloud probing and atomic config-apply in `config_service.py`/`runtime.py`, extracted shared `ScratchpadPane` and `TutorCopilotPane` widgets plus responsive layout helpers in `widgets/panes.py`, and moved session tab restoration and command flag preparation into `PowerWorkspaceFacade`.
  - Consolidated the test suite (44.5% fewer Textual pilot boots) and unified documentation to a single-source-of-truth layout.

---

## [1.11.0](https://github.com/h45-labs/cyguide/compare/v1.10.1...v1.11.0) (2026-11-21)


### Features

* **core:** optimize algorithms, expand CLI, and harden platform architecture ([2bfd1d1](https://github.com/h45-labs/cyguide/commit/2bfd1d18e329eef3b5709397555429566bb0bf7d))


### Bug Fixes

* **docker:** remove obsolete assets/wordlists copy instruction ([#32](https://github.com/h45-labs/cyguide/issues/32)) ([350c1cb](https://github.com/h45-labs/cyguide/commit/350c1cba376c00baf221304e64b1922083eff33f))

---

## [1.0.0] - Initial Platform Release

### Added
- **Dual-Mode Terminal User Interface**: Interactive operator workbench (Power Mode) and pedagogical curriculum explorer (Learning Mode) built on Textual and Rich.
- **Pluggable Security Tool Ecosystem**: Dynamic plugin discovery and line-by-line streaming parsers for 11 security tools: `nmap`, `gobuster`, `nikto`, `whois`, `subfinder`, `nuclei`, `ffuf`, `searchsploit`, `sqlmap`, `netexec`, and `dnspython`.
- **Stateful SQLite Findings Graph**: Persistent relational entity graph (`GraphStore`) tracking hosts, services, endpoints, vulnerabilities, and credentials with deterministic Primary Identity Keys (PIK).
- **Subprocess Security & SSRF Defense**: Subprocess environment scrubbing stripping cloud and API credentials, strict link-local and cloud metadata IP/DNS blocking, and declarative CIDR scope enforcement.
- **Session Portability & Forensic Reporting**: Atomic zero-copy session export and import via SQLite `ATTACH DATABASE`, standalone `.cyglab` checkpoints, and automated Markdown report generation.
- **Multi-Provider AI Mentoring**: Local offline Ollama integration alongside cloud AI providers (OpenAI, Anthropic, Gemini, DeepSeek, Groq) with prompt boundary sanitization and token budget caps.
