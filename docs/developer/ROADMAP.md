# CyGuide roadmap

[Decision map](planning-decisions.md) · [Architecture](ARCHITECTURE.md#adr-20-examination-evidence-and-institutional-authority) · [GitHub issues](https://github.com/h45-labs/cyguide/issues)

## Strategic outcomes

- **Provider-led learning.** Independent institutions can deliver courses through the same client. Lessons can stand alone or use approved Ether integrations.
- **Reliable examinations.** A learner can complete and submit work with a privately registered tool even when it yields no findings.
- **Institutional control.** The institution selects the evidence policy and receives an attributable submission. It owns evaluation, marking and reporting.

## Delivery

[Roadmap #40](https://github.com/h45-labs/cyguide/issues/40) owns live ordering, dependencies and integrated evidence. These stages describe readiness, with no release dates or version promises. Personal improvements can ship independently.

| Milestone | Exit criterion | Work |
| --- | --- | --- |
| 0 · Alignment | Scope, glossary, decisions and historical reconciliation agree with the live queue. | [#46](https://github.com/h45-labs/cyguide/issues/46) |
| 1 · Learning preview | Two fictional providers in Learning Mode, independent of tool discovery. Validate versioned activities and prototype Home, Learn, Practice and Settings. | [#42](https://github.com/h45-labs/cyguide/issues/42), [#51](https://github.com/h45-labs/cyguide/issues/51), [#52](https://github.com/h45-labs/cyguide/issues/52) |
| 2 · Integration preview | Publish CIP schemas. Verify discovery, capability negotiation and isolated OIDC sign-in against the runnable reference backend. | [#53](https://github.com/h45-labs/cyguide/issues/53), [#54](https://github.com/h45-labs/cyguide/issues/54), [#55](https://github.com/h45-labs/cyguide/issues/55), [#56](https://github.com/h45-labs/cyguide/issues/56) |
| 3 · Institutional beta | Retrieve protected lessons, run authorized exercises, acknowledge responses, resume progress and complete accessible, branded navigation. | [#57](https://github.com/h45-labs/cyguide/issues/57), [#58](https://github.com/h45-labs/cyguide/issues/58), [#59](https://github.com/h45-labs/cyguide/issues/59), [#60](https://github.com/h45-labs/cyguide/issues/60) |
| 4 · Institutional stable | Verify compatibility, privacy and the complete installed workflow. Publish integration guidance and conformance tests. | [#61](https://github.com/h45-labs/cyguide/issues/61) |
| 5 · Assessment preview | Disclose permitted evidence, recover isolated attempts and verify idempotent delivery even with zero findings. | [#43](https://github.com/h45-labs/cyguide/issues/43), [#44](https://github.com/h45-labs/cyguide/issues/44), [#45](https://github.com/h45-labs/cyguide/issues/45) |

**Acceptance journey.** From a clean install, connect, authenticate, open a tool-free lesson, confirm an authorized tool action, respond, receive acknowledgement, restart and resume. Run without AI. Exercise two identities, unsupported activities, missing tools, malformed content, unauthorized actions, expiry, interruption, temporary cleanup and return to personal practice. Inspect persistent storage. Use deterministic fixtures and Blacksmith CI.

## Historical reconciliation

Reviewed against dev at [0607539](https://github.com/h45-labs/cyguide/commit/0607539) for [#46](https://github.com/h45-labs/cyguide/issues/46). Preserve the snapshot below for provenance. Its release headings and checkboxes do not schedule work.

| Earlier proposal | Disposition and owner |
| --- | --- |
| Engine split, invocation and installed candidate | Integrated via [#41](https://github.com/h45-labs/cyguide/issues/41), [#48](https://github.com/h45-labs/cyguide/issues/48) and [#47](https://github.com/h45-labs/cyguide/issues/47). Ether owns adapters, execution, graph and process safety. The published dependency gate remains below. |
| Workbench, CLI, diagnostics, layout, preflight and checkpoints | Preserve personal behaviour. CyGuide owns navigation compatibility in [#52](https://github.com/h45-labs/cyguide/issues/52) and [#60](https://github.com/h45-labs/cyguide/issues/60). Keep personal archives out of institutional recovery. |
| Course tracks, quizzes, evaluation and instructor reports | Providers supply curriculum. Reuse ordered lessons and fictional fixtures in [#42](https://github.com/h45-labs/cyguide/issues/42) and [#51](https://github.com/h45-labs/cyguide/issues/51). Defer quizzes. External grading supersedes built-in evaluation, analytics and ranking. |
| PTY, interactive terminals and background performance | Defer PTY pending upstream support. Keep current CI and benchmarks. Revisit profiling and concurrency when a measured learner workflow needs them. |
| Syntax highlighting, certificate views, screenshots, search, diffs, Git history, scripting and report exports | Defer education-specific views. General investigation improvements belong upstream. No implicit shell fallback. |
| Autonomous cockpit, agents, cross-session approvals, advisors, journals, group collaboration and graph rollups | Outside the client roadmap. Preserve isolation. Optional educational tutoring remains subject to [#58](https://github.com/h45-labs/cyguide/issues/58). Defer model evaluation datasets. |
| Import isolation and input safety | Retain architecture and Ether import tests. Extend with [#51](https://github.com/h45-labs/cyguide/issues/51), [#58](https://github.com/h45-labs/cyguide/issues/58) and [#61](https://github.com/h45-labs/cyguide/issues/61). |
| Linux binary, profile bundling, distribution packages, promotion and launch | Defer until institutional verification. Preserve existing channels. Keep reference dependencies separate. |

## Migration and release criteria

**Compatibility before release.** [Ether #204](https://github.com/h45-labs/ether/issues/204) established the SDK contract. Recheck the [invocation tests](#invocation-tests) after changing either mode. [Ether #205](https://github.com/h45-labs/ether/issues/205#issuecomment-8117572475) verified the [#48 candidate](#ether-wheel-handoff). Repeat affected checks on the integrated revision. Unrelated Ether milestones can proceed independently.

### Integration and rollback

The migration targets Python 3.11 and 3.12 with `ether-core==0.1.5`. For development run `uv sync --extra dev`. CI reads the source from [pyproject.toml](../../pyproject.toml), which selects [2cf3bfe](https://github.com/h45-labs/ether/commit/2cf3bfeb101def1d4a27280608e0710ced79ec2f). Older 0.1.5 builds can lack recovery and 0.1.4 is unsupported. Recheck the version and repeat this proof when upgrading.

Build from a clean checkout. With `ETHER_WHEEL` set to the absolute path of the verified Ether wheel, run the following for each supported interpreter.

```bash
proof=$(mktemp -d)
uv build --wheel --out-dir "$proof/dist"
uv venv --python 3.12 "$proof/env"
uv pip install --python "$proof/env/bin/python" "$ETHER_WHEEL" "$proof"/dist/*.whl pytest pytest-asyncio
uv pip check --python "$proof/env/bin/python"
"$proof/env/bin/python" -I scripts/verify_wheel.py
sha256sum "$ETHER_WHEEL" "$proof"/dist/*.whl
```

The [wheel check](../../scripts/verify_wheel.py) runs from a temporary directory with isolated data. It verifies installed imports, CLI startup, JSON diagnostics, both modes, discovery and restart recovery. Attach the revisions, hashes, dependency versions, full suite and CI results to [#47](https://github.com/h45-labs/cyguide/issues/47). Link the [invocation proof](https://github.com/h45-labs/cyguide/issues/41) and [external wheel proof](https://github.com/h45-labs/ether/issues/205#issuecomment-8117572475).

Release Please remains manual. Before dispatch, verify that the published Ether wheel satisfies the same checks without the source override. The release workflow repeats this check before PyPI upload. Keep the migration unreleased until that succeeds. Back up the data directory before upgrading. For rollback, stop CyGuide, preserve the new data separately, reinstall the previous published client in a fresh environment and restore the matching backup. Revert the integration through a reviewed change if needed. Do not assume that the bundled engine can read migrated sessions.

### Invocation tests

For [#41](https://github.com/h45-labs/cyguide/issues/41), run `.venv/bin/python -m pytest -q tests/integration/test_invocation_contract.py` from CyGuide with the candidate Ether wheel installed. The [fixture](../../tests/integration/conftest.py) registers a synthetic formatter and intercepts process creation. It checks repeated flags, quoted whitespace, Unicode and rejection of a manifest without an adapter in Learning and Power modes.

The migration branch passed these tests on Python 3.12.12 with `ether-core` 0.1.5 built from [Ether dev at 2cf3bfe](https://github.com/h45-labs/ether/commit/2cf3bfeb101def1d4a27280608e0710ced79ec2f) (wheel SHA-256 `504bde5fff1cd45cfe8df1ba06b7770eef2c1f92901fd81007c00ebe73365d86`). The earlier 0.1.4 run covered only part of the contract. These checks cover registered tool submissions. Examination policy and clean installation remain separate checks under [#43](https://github.com/h45-labs/cyguide/issues/43) and [#47](https://github.com/h45-labs/cyguide/issues/47).

### Ether wheel handoff

For [#48](https://github.com/h45-labs/cyguide/issues/48), use CyGuide revision `dadbe9a6a4aa814977842d5ea3507010a9f7d968` on `refactor/rebase-on-ether-core` and the Ether revision above. See the [integration boundary](ARCHITECTURE.md#ether-integration-boundary) for import exceptions and the [recovery fixture](../../tests/integration/test_evidence_recovery.py) for session checks. The local CyGuide 1.11.0 candidate wheel had SHA-256 `3dff03500f78b4c6305c66f1eddd4bf8209894ac5be86be22c4ffb9f595b8ac8`. All 55 packaged Python files matched the candidate. Record new digests when rebuilding.

From the candidate checkout, set `ETHER_WHEEL` to the absolute path of the verified 0.1.5 wheel. The following commands copy only the fixtures into an isolated test directory.

```sh
mkdir -p .scratch
proof=$(mktemp -d "$PWD/.scratch/ether205.XXXXXX")
uv build --wheel --out-dir "$proof/dist"
uv venv --python 3.12 "$proof/env"
uv pip install --python "$proof/env/bin/python" "$ETHER_WHEEL" "$proof"/dist/*.whl pytest==9.2.0 pytest-asyncio==1.5.0
mkdir "$proof/fixtures" "$proof/home"
cp tests/integration/conftest.py tests/integration/test_invocation_contract.py \
   tests/integration/test_evidence_recovery.py tests/unit/coordination/test_discovery.py "$proof/fixtures/"
cd "$proof/fixtures"
printf '[pytest]\nasyncio_default_fixture_loop_scope = function\nmarkers = fast\n' > pytest.ini
export HOME="$proof/home" CYGUIDE_DATA_DIR="$proof/home/.cyguide"
"$proof/env/bin/python" -I -c 'import cyguide, ether; print(cyguide.__file__, ether.__file__); assert hasattr(ether.Ether, "recover_action_evidence")'
"$proof/env/bin/python" -I -m pytest -q
```

Both packages loaded from the isolated environment. The fixtures intercept process creation and exercise preflight refusal, authorization, cancellation, exact arguments, output capture and recovery in a fresh process. Capture is opt-in. The integrated tests require recovery support and fail on 0.1.4. Older builds marked 0.1.5 may also lack recovery.

Track the baseline comparison and workflow reconciliation under [#47](https://github.com/h45-labs/cyguide/issues/47). [Ether #205](https://github.com/h45-labs/ether/issues/205) owns integrated wheel verification. The local candidate does not establish published package support or examination policy.

## Historical planning snapshot

The following material preserves the earlier plan and in-progress migration notes. Its checkboxes, dates and priorities are historical. The [decision map](planning-decisions.md) supersedes conflicting proposals, including built-in grading, quiz accuracy analytics and curriculum tied to tool manifests. See [historical reconciliation](#historical-reconciliation) for dispositions.

## Architectural Notice: Engine Decoupling into Ether

The following diagram describes a proposed split from the v1.11.0 baseline. It does not establish released support for PTY or other capabilities in **Ether** ([`https://github.com/h45-labs/ether`](https://github.com/h45-labs/ether)).

```text
+-------------------------------------------------------------------------------+
|                       CyGuide (Presentation & Pedagogy)                       |
|   - Dual-Mode Textual TUI (Power Workbench & Learning Mode Mega-Course)       |
|   - Socratic AI Explanation Tutor & Socratic Hint Generation                  |
|   - Student Lab Practice Sandbox (.cyglab Checkpoints & Theory Briefings)     |
|   - Agentic Cockpit UI & Human-In-The-Loop (HITL) Steering                    |
+-------------------------------------------------------------------------------+
                                        |
                            (pip install ether / IPC)
                                        v
+-------------------------------------------------------------------------------+
|                         Ether (Headless Engine Kernel)                        |
|   - Asynchronous Execution Supervisor & POSIX PTY Allocation (pyte)           |
|   - Deterministic GraphStore (SQLite WAL + SHA-256 PIKs + Graph Analytics)   |
|   - Pluggable Policy Isolation (SAFE Lab Gateway vs UNRESTRICTED Beast Mode)  |
|   - Native Model Context Protocol (MCP) Server & Zero-Token Graph Diffs       |
|   - Pluggable Tool Adapters & DAG Pipeline Engine                             |
+-------------------------------------------------------------------------------+
```

All low-level execution primitives (PTY emulation, IPC daemon, packet crafting, AD protocol engine, offline vector RAG) are now tracked and engineered in **Ether**. CyGuide focuses entirely on the **presentation layer, operator experience, interactive pedagogy, and consuming Ether as an upstream dependency**.

---

## Master Task Statistics & Progress

| Phase / Category | Status | Total Tasks | Completed `[x]` | Pending `[ ]` | Progress |
| :--- | :---: | :---: | :---: | :---: | :---: |
| **Phase 1: Core Foundation** | **Completed** | 8 | 8 | 0 | 100% |
| **Phase 2: Intelligence & Expansion** | **Completed** | 8 | 8 | 0 | 100% |
| **Phase 3: Polish, Portability & Delivery** | **Completed** | 15 | 15 | 0 | 100% |
| **Power Mode Operator Workbench** | **Completed** | 30 | 30 | 0 | 100% |
| **v1.8.0: Showcase, Textual Resilience & Automated Release** | **Completed** | 4 | 4 | 0 | 100% |
| **v1.9.0 (Phase 3.5): Engine, Dataflow & Concurrency** | **Completed** | 22 | 22 | 0 | 100% |
| **v1.9.1: Finding Stream Debouncing & Tree Node Caps** | **Completed** | 2 | 2 | 0 | 100% |
| **v1.10.0: Learning Mode Mega-Course, Schema 2.0 & Tools** | **Completed** | 32 | 32 | 0 | 100% |
| **v1.11.0: Algorithmic Core, Diagnostics & Graph Intelligence** | **Completed (Release Ready)** | 16 | 16 | 0 | 100% |
| **v1.12.0: Ether Integration, TUI Performance & Lab Curriculum** | **Active Next Phase** | 12 | 0 | 12 | 0% |
| **v2.0.0: Mature Flagship Release & Public Launch** | **Planned (Spec Ready)** | 12 | 0 | 12 | 0% |
| **Phase 4: Tactical Research Cockpit UI & HITL Steering** | **Planned (Future)** | 14 | 1 | 13 | 7% |
| **Phase 5: Multi-Agent Cockpit UI & Collaborative Intel** | **Planned (Future)** | 6 | 0 | 6 | 0% |
| **Total Project Tasks** | **In Progress** | **181** | **138** | **43** | **76%** |

---

## Chronological Phase Progression

```text
[ Phase 1: Core Foundation ] ────── Smart-Adapter Model, SQLite GraphStore, PIKs, TUI Shell
              |
[ Phase 2: Intelligence ] ──────── Ollama/Cloud Explainer, 5 Security Tools, Recommendation Rules
              |
[ Phase 3: Polish & Delivery ] ──── Diagnostics CLI & Modal, Portability (Export/Import), Hardening
              |
[ v1.8.0: Showcase & Resilience ] ─ VHS Demo, Textual 0.89+ Crash Resilience, Release Please Automation
              |
[ v1.9.0 / Phase 3.5: Engine ] ─── Stream Throttling, Disk Spooling, Tab/Queue Sync, Tree Usability
              |
[ v1.10.0: Mega-Course & Tools ] ── 6+ Adapters (dnspython, searchsploit, ffuf, nuclei), Schema 2.0, Theory Tabs, Wordlists, Local Lab
              |
[ v1.11.0: Algorithmic Core & Logs ] ─ Radix Trie, Knapsack, Graph Intelligence, Crash Traps, Lab Checkpoints, VHS Preview
              |
[ Engine Decoupling ] ───────────── Transfer Low-Level Engine & Process Supervisor to Standalone Ether
              |
[ v1.12.0: Ether Integration ] ──── Rebase on Ether, PTY Terminal Widget, Advanced Web/Recon Tracks, Quizzes
              |
[ v2.0.0: Flagship Launch ] ────── Standalone Binaries, Structured SARIF/Markdown & Typst Reports, Dulwich Git Diffs, DuckDB
              |
[ Phase 4: Tactical Cockpit ] ──── Agentic Cockpit UI, Live Reasoning Feed, HITL Risk Approval Drawer, Steering
              |
[ Phase 5: Multi-Agent Swarm UI ] ─ Subagent Swarm Visualizer, Student Collaboration, Executive Reports
```

---

### Delivered Platform Architecture & Core Foundations (Completed)

All baseline architectural foundations across presentation, pedagogical engine, diagnostics, and UI have been delivered and verified:

* **Smart-Adapter Architecture**: Implemented decoupled "Smart Adapter / Stupid Framework" isolating security CLI tools from engine logic ([`cyguide/engine/adapter.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/adapter.py)).
* **Reactive SQLite Graph Store**: Relational `GraphStore` with deterministic SHA-256 Primary Identity Key (PIK) upserting, edge auto-wiring, and WAL mode ([`cyguide/engine/store.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/store.py)).
* **Asynchronous Process Execution Engine**: Subprocess execution engine with real-time stream draining, output ring-buffering, and zero memory leaks ([`cyguide/engine/execution_session.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/execution_session.py)).
* **Dual-Mode Textual TUI**: Advanced Operator Workbench (Power Mode) and Guided Curriculum (Learning Mode) with 60 FPS fluid edge resizing and split panes ([`cyguide/ui/`](../../cyguide/ui)).
* **Security Tool Ecosystem**: 11 production adapters with typed finding parsers, structured manifests, and curriculum recipes: `nmap`, `gobuster`, `nikto`, `whois`, `subfinder`, `nuclei`, `ffuf`, `searchsploit`, `sqlmap`, `netexec`, and `dnspython` ([`tools/`](https://github.com/h45-labs/cyguide/tree/v1.11.0/tools)).
* **Unified Headless CLI 2.0**: Decoupled POSIX command architecture with domain modules (`cyg workspace`, `cyg session`, `cyg tool`, `cyg lab`, `cyg logs`, `cyg doctor`) and universal `--json` serialization ([`cyguide/cli/`](../../cyguide/cli)).
* **Centralized Diagnostic Logger & System Crash Trapping**: Atomic `0o600` rotating log handler with secret scrubbing, in-memory UI breadcrumb flight recorder, triple exception trap, and `cyg logs` inspection ([`cyguide/common/logging.py`](../../cyguide/common/logging.py), [`cyguide/cli/commands/logs.py`](../../cyguide/cli/commands/logs.py)).
* **Universal Lab Checkpoints & Practice Sandbox**: Standalone `.cyglab` checkpoint archive export/import with `0o600` permissions and offline practice target server on `127.0.0.1:8888` via `cyg lab start` ([`cyguide/pedagogy/lab_server.py`](../../cyguide/pedagogy/lab_server.py), [`cyguide/cli/commands/lab.py`](../../cyguide/cli/commands/lab.py)).
* **Algorithmic Deep Module**: Bitwise Patricia Radix Trie (`IPRadixTrie`), Disjoint-Set Union (`DisjointSet`), MinHash similarity, 0/1 Knapsack token optimizer (`knapsack_01`), and counting Bloom filter (`BloomFilter`) consolidated in [`cyguide/common/algorithms.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/common/algorithms.py).
* **Graph Intelligence Engine**: In-memory `GraphAnalyticsEngine` providing Brandes betweenness centrality, Tarjan strongly connected components (SCC), shortest attack paths, and blast radius calculation ([`cyguide/engine/graph_analytics.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/graph_analytics.py)).
* **Preflight Verification**: Pure validation engine with one-click remediation cards for missing packages, unseeded wordlists, or syntax issues ([`cyguide/engine/preflight.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/preflight.py)).
* **Defense-in-Depth Security**: Subprocess environment scrubbing stripping cloud and API credentials, strict link-local and cloud metadata IP/DNS blocking, and declarative CIDR scope enforcement ([`cyguide/engine/gateway.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/gateway.py)).
* **Session Portability & Universal Checkpoints**: Atomic zero-copy session export/import via SQLite `ATTACH DATABASE`, standalone `.cyglab` archives, and automated Markdown report generation ([`cyguide/coordination/reporter.py`](../../cyguide/coordination/reporter.py)).
* **Multi-Provider AI Fallback Engine**: Local offline Ollama integration alongside cloud AI providers (OpenAI, Anthropic, Gemini, DeepSeek, Groq) with prompt boundary sanitization and token budget caps ([`cyguide/pedagogy/explainer.py`](../../cyguide/pedagogy/explainer.py)).
* **Autonomous Agent Collective Memory Engine**: Monotonically compounding knowledge distillation system (`.agents/knowledge/`) enforcing line budget invariants and automated reference audits ([`scripts/agg.py`](../../scripts/agg.py)).
* **Automated Regression Guard & Visual Assets Pipeline**: Continuous CI benchmark regression barrier ([`scripts/generate_benchmark_report.py`](../../scripts/generate_benchmark_report.py)) and Charm VHS recording automation ([`assets/cli.tape`](../../assets/cli.tape)).

---

### Milestone: v1.11.0 — Algorithmic Core, Diagnostics, Graph Intelligence & Checkpoints (Completed / Release Ready)

- [x] **Centralized Diagnostic Logger & System Crash Trapping (`cyg logs`)**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Reliability / Diagnostics
  - Implemented `SecureRotatingFileHandler` with atomic `0o600` permissions (TOCTOU race prevention), 5MB cap, and 3 backups in [`cyguide/common/logging.py`](../../cyguide/common/logging.py).
  - Built regex-based credential/bearer token scrubbing (`SanitizingLogFormatter`), in-memory UI breadcrumb flight recorder (`collections.deque(maxlen=200)`), and triple exception trap (`sys.excepthook`, `loop.set_exception_handler`, Textual `App.panic`/`App._handle_exception`).
  - Added operator CLI surface `cyg logs` (`-n`, `--crashes`, `--clear`, `--json`) and automated diagnostics audit in `cyg doctor` (`DiagnosticEngine._check_logs`).
- [x] **Universal Lab Checkpoints & Practice Sandbox (`cyg lab`)**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Learning / Portability
  - Implemented `.cyglab` checkpoint serialization, modal UI flows (`SaveCheckpointModal`, `LoadCheckpointModal`), and mock target HTTP server on `127.0.0.1:8888` via `cyg lab start` ([`cyguide/pedagogy/lab_server.py`](../../cyguide/pedagogy/lab_server.py), [`cyguide/cli/commands/lab.py`](../../cyguide/cli/commands/lab.py)).
- [x] **Attack Path & Blast-Radius Engine (`networkx`)**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Graph Analytics
  - Built an in-memory directed graph intelligence engine (`GraphAnalyticsEngine`) over SQLite nodes and edges to compute shortest attack paths (`find_shortest_attack_path`) from perimeter entrypoints to critical assets, calculate compromise blast radiuses (`calculate_blast_radius`), and integrate seamlessly with `PowerWorkspaceFacade` and optional `networkx` ([`cyguide/engine/graph_analytics.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/graph_analytics.py), [`tests/unit/test_graph_analytics.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/tests/unit/test_graph_analytics.py)).
- [x] **Graph Centrality, Choke Points & Strongly Connected Components**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Graph Analytics
  - Implemented Brandes' $O(V \cdot E)$ betweenness centrality (`calculate_betweenness_centrality`), Tarjan's $O(V + E)$ strongly connected components (`find_strongly_connected_components`), and transitive reachability closure matrix in [`cyguide/engine/graph_analytics.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/graph_analytics.py) to detect dual-homed pivot hosts, bridge nodes, and circular vulnerability dependencies.
- [x] **Bitwise Patricia Radix Trie (`IPRadixTrie`) & Fast SSRF/CIDR Gating**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Security / Performance
  - Implemented binary Patricia Radix Trie in [`cyguide/common/algorithms.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/common/algorithms.py) yielding sub-microsecond $O(W)$ longest-prefix matching for IPv4 (32-bit) and IPv6 (128-bit) addresses and CIDRs, elevating SSRF and metadata defense checks to 2.6M - 6.7M ops/sec.
- [x] **Table-Driven DFA ANSI Stream Parser (`dfa_strip_ansi`)**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Terminal / Performance
  - Replaced regex ANSI cleaning with table-driven ECMA-48 state machine in [`cyguide/common/__init__.py`](../../cyguide/common/__init__.py), eliminating regex engine invocation and rendering terminal stream ingestion 100% immune to catastrophic backtracking.
- [x] **0/1 Knapsack Context Window Token Optimizer (`knapsack_01`)**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: AI / Performance
  - Dynamic programming 0/1 Knapsack solver in [`cyguide/common/algorithms.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/common/algorithms.py) and [`cyguide/pedagogy/context_builder.py`](../../cyguide/pedagogy/context_builder.py) providing optimal finding utility subset selection within LLM token constraints.
- [x] **Probabilistic GraphStore Query Filter (`BloomFilter`)**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Database / Performance
  - Implemented optimal counting & standard Bloom filter in [`cyguide/common/algorithms.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/common/algorithms.py) and integrated into `GraphStore.upsert_findings_batch` ([`cyguide/engine/store.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/store.py)), skipping SQLite node lookups for novel finding IDs with 0% false negatives.
- [x] **Fluid Sidebar Geometry, Debounced Persistence & Layout Containment**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: UI/UX / Performance
  - Implemented 400ms trailing write-behind settings debounce in [`cyguide/app.py`](../../cyguide/app.py), deadband column filtering in [`cyguide/ui/widgets/resizer.py`](../../cyguide/ui/widgets/resizer.py), transition decoupling (`-resizing`, `-fast-stepping`), and breakpoint tier memoization in [`cyguide/ui/screens/learning.py`](../../cyguide/ui/screens/learning.py) and [`cyguide/ui/screens/power.py`](../../cyguide/ui/screens/power.py) achieving 60 FPS buttery-smooth pane transitions.
- [x] **Unify Split Workspace & Session Management (Deepening Candidate 4)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Architecture / IPC
  - Consolidate parallel entity operations currently split across `GraphStore` and `PowerWorkspaceFacade` in dashboard views into a single deep Workspace/Session repository seam ([`cyguide/coordination/workspace_repository.py`](../../cyguide/coordination/workspace_repository.py), [`tests/unit/coordination/test_workspace_repository.py`](../../tests/unit/coordination/test_workspace_repository.py)).
- [x] **Declarative CIDR Scope Enforcement**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Security
  - Added explicit CIDR boundary validation in `ActionGateway` (`allowed_cidrs: ["10.0.0.0/8"]`) rejecting out-of-scope targets and entity IPs before subprocess dispatch ([`cyguide/engine/gateway.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/gateway.py), [`tests/unit/test_gateway.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/tests/unit/test_gateway.py)).
- [x] **LLM Prompt Boundary Sandboxing**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: AI Safety
  - Enclose untrusted terminal output in ephemeral cryptographically randomized tokens (`<<<UNTRUSTED_SCAN_OUTPUT_{UUID}>>>`) with tag breakout neutralization to eliminate prompt injections.
- [x] **Automated CI Performance Regression Gate (`scripts/generate_benchmark_report.py --check`)**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Benchmarking / Quality Gate
  - Integrate benchmark checks into GitHub Actions PR workflow to automatically block merges on critical regressions across cold start, streaming ingestion, or SQLite batching ([`scripts/generate_benchmark_report.py`](../../scripts/generate_benchmark_report.py)).
- [x] **Automated VHS Terminal Assets Pipeline (`assets/cli.tape`)**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: Visual Assets / Community
  - Author automated Charm VHS recording tape (`assets/cli.tape`) and regenerate high-resolution, uncropped [assets/cli.png](../../assets/cli.png) with Catppuccin Mocha theme, colorful window decorations, and full CLI subcommand documentation.
- [x] **Autonomous Agent Collective Memory Engine (`.agents/`)**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Architecture / Agent System
  - Embed self-evolving memory architecture with strict line budgets (Tier 1 <= 250 lines, Tier 2 <= 150 lines), automated AST reference audits, and zero dead links ([`scripts/agg.py`](../../scripts/agg.py), [`.agents/knowledge/`](../../.agents/knowledge)).
- [x] **Preflight Verification & Remediation Engine**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Engine / User Experience
  - Implement comprehensive dependency, parameter, and target preflight verification with one-click automated remedy guidance across all 11 supported tool adapters ([`cyguide/engine/preflight.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/preflight.py)).

---

### Milestone: v1.12.0 — Ether Integration, TUI Performance & Advanced Lab Curriculum (Active Next Phase)

*Note on Engine Tasks:* Low-level PTY allocation, OS pseudo-terminals, Unix domain socket IPC daemon, and AES-256-GCM database encryption have been transferred to **Ether** ([`ether/ROADMAP.md`](../../../ether/ROADMAP.md)). CyGuide integrates these via client abstractions.

- [ ] **Rebase CyGuide Core onto Upstream Ether (`pip install ether`)**:
  - *Priority*: **P1** | *Complexity*: High | *Track*: Architecture
  - Replace internal bundled engine imports (`cyguide.engine.store`, `cyguide.engine.execution_session`, `cyguide.engine.gateway`, `cyguide.engine.registry`) with upstream `ether` package imports (`ether.core`, `ether.graph`, `ether.gateway`, `ether.registry`).
  - Update `pyproject.toml` to declare `ether>=0.1.0` dependency.
  - Bind `PowerWorkspaceFacade` and `LearningSession` to Ether's high-level session abstractions.
- [ ] **Unified CLI Architecture Refinement & Dedicated Launch Commands (`cyg`)**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: CLI / UX
  - Refine `cyg` CLI entrypoint and subcommand dispatch (`cyguide/cli/router.py`).
  - Implement direct mode launch shortcuts:
    - `cyg` or `cyg learn`: Launch directly into the Guided Learning Mode course and curriculum browser.
    - `cyg power` / `cyg term`: Launch directly into the Power Mode operator workspace.
    - `cyg doctor`: System, environment, toolchain, and database health verification.
    - `cyg session [list|export|import|delete]`: Forensic session management.
    - `cyg lab [start|stop|status]`: Embedded vulnerable lab practice sandbox.
  - Standardize flag precedence, exit codes (`EXIT_SUCCESS`, `EXIT_USAGE_ERROR`, `EXIT_RUNTIME_ERROR`), and `--json` serialization across all noun-verb command handlers.
- [ ] **Interactive PTY Terminal Widget Integration (Consuming Ether PTY)**:
  - *Priority*: **P1** | *Complexity*: High | *Track*: UI / Terminal
  - Implement Textual custom widget (`PTYTerminalPane`) that renders live terminal streams from Ether's supervised PTY.
  - Forward user keystrokes (`stdin`), handle interactive password/confirmation prompts (`sudo`, `ssh`, `[y/N]`), and dispatch terminal window resize events (`SIGWINCH`) to Ether on UI pane resizing.
- [ ] **Advanced Web Exploitation Curriculum Track**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Pedagogy / Learning Mode
  - Add comprehensive guided course track covering Server-Side Request Forgery (SSRF), SQL Injection (Boolean & Time-Based via `sqlmap`), and JWT validation bypass.
  - Author complete theory tabs, RFC references, and step-by-step guided instructions with local lab verification targets.
- [ ] **Network Reconnaissance & Vulnerability Assessment Track**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Pedagogy / Learning Mode
  - Add curriculum track covering CIDR subnet scanning (`nmap`), DNS zone transfers (`dnspython`), virtual host discovery (`ffuf`), and CVE profiling (`nuclei`).
- [ ] **In-TUI Knowledge Check & Interactive Quiz Engine**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: UI / Learning Mode
  - Build interactive modal quiz widget integrated into Learning Mode theory tabs.
  - Tests student conceptual understanding before allowing advancement to live tool execution stages; tracks score cards in `.cyglab` checkpoints.
- [ ] **In-TUI Syntax Highlighting for Loot & Exploits (`pygments`)**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: UI / Detail Dock
  - Integrate `pygments` lexers to provide rich syntax highlighting for captured credentials, extracted `.env`/config files, and exploit code snippets within the TUI detail and scratchpad views.
- [ ] **Native TLS/SSL Certificate Inspector View**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: UI / Detail Dock
  - Display parsed Subject Alternative Names (SANs), certificate issuer details, validity windows, and potential subdomain takeovers extracted by Ether's probe adapters directly in the Detail Dock.
- [ ] **Cross-Session Approval Context Swapping**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: UI/UX
  - Automatically swap the active TUI session context when approving suggestions originated from another session in the global graph.
- [ ] **Continuous Memory RSS & Heap Profiling (UI Layer)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Performance / Reliability
  - Profile sustained resident memory (RSS) and Textual DOM widget tree heap allocation over 50,000+ line scanner runs, verifying UI heap consumption stays under 3 MB.
- [ ] **Multi-Session Concurrent Background Benchmark (UI Layer)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Concurrency / Performance
  - Benchmark Textual event-loop responsiveness (target: 60 FPS) when 5+ background tools execute concurrently across active workbench tabs.
- [ ] **Student Lab Analytics & Instructor Assessment Export**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Pedagogy / BITS Pilani Pilot
  - Generate anonymized student lab performance summaries from `.cyglab` archives (time-to-complete, hint requests, quiz accuracy) for university course instructors.
- [ ] **Linux Privilege Escalation 101 Track (Preparation)**:
  - *Priority*: **P3** | *Complexity*: Medium | *Track*: Pedagogy / Learning Mode
  - Scaffold curriculum content for SUID binaries, cron job misconfigurations, and capability enumeration.

---

### Milestone: v2.0.0 — The Mature Flagship Platform & Public Launch (Planned)

- [ ] **Standalone Linux Binary Distribution (`cyguide-linux-x86_64`)**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Distribution
  - Configure GitHub Actions workflow building portable single-file binary releases via PyInstaller/Shiv with zero Python dependency requirements.
- [ ] **Structured Telemetry & Pentest Deliverable Export (`SARIF` + `Markdown` + Optional `Typst`)**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Reporting & Telemetry
  - *Architectural Decision (Eliminating WeasyPrint & Hardcoded PDF Bloat)*:
    - Avoid bundling heavy C-dependencies (`weasyprint`, Cairo, Pango) into the core package, which frequently causes installation failures in slim Docker and Linux environments.
    - Avoid rigid, monolithic PDF styling that professional security teams discard due to custom corporate branding, PlexTrac/Dradis workflows, and bespoke risk rubrics.
  - *Deep Module Design (`cyguide.engine.reporter`)*:
    - **Universal Structured Exports**: Native SARIF v2.1.0 and JSON exports for seamless ingestion into enterprise vulnerability platforms (PlexTrac, Dradis, DefectDojo, GitHub Security).
    - **Zero-Dependency Markdown Deliverables**: Clean, client-ready Markdown reports with CVSS v3.1 scorecards, attack path summaries (from `GraphAnalyticsEngine`), reproduction commands, and spooled log evidence tables.
    - **Decoupled Document Compiler Seam (`typst`)**: For students and lab practitioners requiring polished PDFs or lab completion certificates, provide a clean template hook that optionally delegates to the standalone `typst` CLI (Rust binary), allowing custom corporate templates without polluting core dependencies.
- [ ] **Pure-Python Git Engagement Versioning (`dulwich`)**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: Versioning / Diffing
  - Automatic silent Git versioning of target graphs under `~/.cyguide/workspaces/<ws_id>/.git`, enabling time-travel delta comparisons (`cyg diff`) across sessions.
- [ ] **Analytical Log & Wordlist Search Engine (`duckdb`)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Scale / Analytics
  - In-process analytical database engine enabling sub-millisecond queries across 500k+ wordlists, fuzzing logs, and large-scale subnet sweeps.
- [ ] **Target Delta / Diff View**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Operator Features
  - Visually highlight newly opened ports, services, or endpoints discovered across assessment sessions in diff colors directly in the Entity Tree.
- [ ] **Headless DOM & Screenshot Preview (`playwright`)**:
  - *Priority*: **P3** | *Complexity*: Medium | *Track*: Deep Web Recon
  - Optional deep web reconnaissance worker extracting form fields, auth tokens, client-side frameworks, and page captures rendered in TUI modals.
- [ ] **Headless CLI Scripting Execution (`cyg run`)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Automation
  - Support non-interactive CLI execution delegating commands to Ether and saving findings directly into the SQLite graph without launching the TUI.
- [ ] **GitHub Social Preview Card & Out-of-the-Box Badges**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Branding
  - Deploy 1280x640 Open Graph banner and adapter badges (`Nmap`, `Gobuster`, `Nikto`, `Nuclei`, `FFUF`, `SQLMap`) to `README.md`.
- [ ] **Public Community Launch Sequence**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Community
  - Execute coordinated releases across Hacker News (Show HN), Reddit (`r/commandline`, `r/Python`, `r/cybersecurity`), and PRs to `awesome-python`, `awesome-tui`, and `awesome-pentest`.
- [ ] **Security Distribution Packaging Requests**:
  - *Priority*: **P3** | *Complexity*: Low | *Track*: Distribution
  - Submit Intent-to-Package (ITP) issues to Kali Linux and BlackArch package repositories.
- [ ] **Architectural Boundary Linting & Import Isolation**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: Codebase Integrity
  - Automated CI check enforcing import isolation: UI widgets cannot spawn subprocesses directly or run raw SQL queries.
- [ ] **LLM Anti-Injection & Golden Dataset Evaluation**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: AI Safety & Reliability
  - Automated evaluation harness testing LLM Explainer against golden benchmark scan outputs to ensure prompt boundaries neutralize injection payloads and maintain schema compliance.

---

### Phase 4: Tactical Security Research Cockpit UI & HITL Steering (Post-v2.0.0)

Evolves CyGuide into an **Augmented Security Research Cockpit** engineered for hypothesis-driven investigation, offline intelligence, and tactical offensive workflows.

*Note on Engine Offense:* Packet crafting (`scapy`), Active Directory protocol engines (`impacket`), Metasploit PTY (`msfconsole`), and offline vector storage (`sqlite-vec`) are provided by upstream **Ether**. CyGuide provides the cockpit interface, reasoning streams, and HITL governance.

#### Track 1: Autonomous ReAct Decision Loop & Orchestrator UI
- [ ] **Autonomous ReAct Investigation Loop (`AgentOrchestrator`)**:
  - *Priority*: **P1** | *Complexity*: High
  - Iterative `Observe -> Reason -> Plan -> Execute -> Synthesize` loop that queries Ether's `WorkspaceContext` and dispatches verified actions.
  - Driven by local Ollama or cloud models using structured tool calling schemas.
- [x] **Declarative CIDR Scope Enforcement**:
  - *Priority*: **P1** | *Complexity*: Medium
  - Implemented explicit CIDR whitelist boundary validation in `ActionGateway` ([`cyguide/engine/gateway.py`](https://github.com/h45-labs/cyguide/blob/v1.11.0/cyguide/engine/gateway.py)).
  - Automatically rejects actions targeting IP addresses outside authorized engagement bounds before subprocess execution.

#### Track 2: The Agentic Cockpit UI (Power Mode Evolution)
- [ ] **Dual-Mode Workspace Layout (Operator vs Agentic Cockpit)**:
  - *Priority*: **P1** | *Complexity*: High
  - Toggle between classic **Manual Operator Workbench** (tabbed terminals) and **Agentic Co-Pilot Cockpit** (Live Reasoning Stream + Collapsible Tool Log Drawers).
  - Eliminates tab explosion when autonomous swarms run dozens of background tools simultaneously.
- [ ] **Agent Reasoning & Hypothesis Stream**:
  - *Priority*: **P1** | *Complexity*: Medium
  - Live structured feed exposing agent cognitive states: `Objective`, `Hypothesis`, `Decision Rationale`, and `Next Planned Moves`.
- [ ] **Attack Chain Visualizer & Root Cause Lineage**:
  - *Priority*: **P2** | *Complexity*: High
  - Transform the hierarchical entity tree into an **Attack Chain Visualizer** (`Host -> Port -> Endpoint -> Vulnerability -> Credential -> Pivot Target`).
  - Highlight the full discovery lineage for any compromised entity with a single click.

#### Track 3: Security Governance & Risk-Tiered HITL
- [ ] **Risk-Tiered Action Matrix & Approval Drawer**:
  - *Priority*: **P1** | *Complexity*: Medium
  - Replace binary USER/AGENT checks with a 4-tier risk policy in the TUI:
    - *Tier 1 (Passive Recon)*: Auto-approved (WHOIS, DNS, passive subdomains).
    - *Tier 2 (Active Non-Intrusive)*: Auto-approved with rate limits (SYN port scans, HTTP HEAD/GET).
    - *Tier 3 (Active Intrusive / Fuzzing)*: Requires policy rule or operator approval (directory fuzzing, vulnerability scanners).
    - *Tier 4 (Exploitation / Credential Probing)*: Strictly gated; interactive one-click authorization with payload inspection.
- [ ] **Real-Time Agent Steering & Life-Cycle Controls**:
  - *Priority*: **P1** | *Complexity*: Medium
  - Add Global Agent Pause (`Space` / `F5`) and **Natural Language Steering**: allows the operator to inject directional guidance (`"Avoid internal subnet 192.168.1.0/24, focus on port 8080"`) without terminating the agent session.
- [ ] **Execution Governor & Rate-Limiter UI**:
  - *Priority*: **P2** | *Complexity*: Medium
  - Configurable concurrency quotas per target host, request-per-second throttling, and target backoff on connection resets to prevent WAF bans or accidental denial-of-service.

#### Track 4: Target Intelligence & On-Demand Advisor Architecture
- [x] **Decommission Legacy Heuristic Recommendation Engine**:
  - *Priority*: **P1** | *Complexity*: Low | *Track*: Architecture / Engine
  - Disconnect `store.on_upsert(self.recommendation_engine.handle_upsert)` from `cyguide/app.py` and retire static 4-rule background execution.
  - Eliminates silent SQLite writes of unviewed `proposed` nodes during high-volume tool execution.
- [ ] **On-Demand Neuro-Symbolic Target Advisor (`TargetAdvisor`)**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Architecture / Intelligence
  - Operator-triggered target advice (via Command Palette or shortcut on selected Entity Browser node) rather than noisy background spam.
  - Assembles structured entity briefs (ports, technology banners, OS signatures, existing findings) and feeds them to the Explainer/ReAct agent for contextual next steps.
  - All recommended actions must pass through `ActionGateway` for deterministic CIDR boundary enforcement, SSRF prevention, and parameter validation before execution.
- [ ] **Cross-Session Approval Context Swapping**:
  - *Priority*: **P2** | *Complexity*: Low | *Track*: UI / Workbench
  - Automatically switch active TUI session when approving a suggested action originating from another session to maintain variable resolution integrity.

#### Track 5: Pedagogical Co-Pilot & Lab Evaluation
- [ ] **Pedagogical Socratic Co-Pilot**:
  - *Priority*: **P1** | *Complexity*: Medium | *Track*: Pedagogy / AI Tutor
  - Socratic tutor agent that monitors student terminal command attempts in Learning Mode and offers progressive, non-spoiling hints when students hit execution errors or dead ends.
- [ ] **Automated CTF & Lab Challenge Evaluator**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Pedagogy / Labs
  - In-TUI automated flag submission, challenge verification, and instant feedback for offline practice targets.

---

### Phase 5: Multi-Agent Cockpit UI & Collaborative Intel (Planned)

Focuses on the operator visualization and collaborative team experience across multi-agent workflows:

- [ ] **Subagent Telemetry Visualizer (`SwarmVisualizerPane`)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Multi-Agent UI
  - Real-time visual dashboard tracking specialized subagents (Recon, Web, Critic, Reporter) dispatched by Ether, displaying their active tasks, target scopes, and finding throughput.
- [ ] **Student Team Collaboration Mode (Lab Mesh)**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Pedagogy / Collaboration
  - Allows multiple students in a classroom or university lab (e.g. BITS Pilani) to connect to a shared Ether target graph and collaborate on red-team/blue-team scenarios.
- [ ] **Critic & Safety Audit Alert Drawer**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: HITL UI
  - Real-time visual alert feed when Critic subagents flag proposed action batches as exceeding engagement scope boundaries or rate limits.
- [ ] **Executive Pentest & Student Lab Report Generator**:
  - *Priority*: **P3** | *Complexity*: Low | *Track*: Reporting
  - Automatic synthesis of executive summaries, risk matrices, and student learning scorecards upon engagement or curriculum module completion.
- [ ] **Persistent Agent Cognitive Journal Viewer**:
  - *Priority*: **P2** | *Complexity*: Medium | *Track*: Memory UI
  - TUI timeline viewer displaying agent hypotheses, ruled-out attack vectors, and high-level milestones across session disconnects.
- [ ] **Cross-Session Workspace Graph Rollup Views**:
  - *Priority*: **P3** | *Complexity*: Medium | *Track*: Intelligence UI
  - Correlate discoveries across multiple engagements to detect shared infrastructure, identical SSL certificates, and enterprise-wide vulnerabilities.

---

## Power Mode Functional Progress Checklist

The Power Mode operator workbench is fully implemented as an advanced operator workspace:

- [x] **Investigation-Scoped Sessions**: Persistent session identity and state in SQLite.
- [x] **Typed Action System**: `ActionRequest` models with `triggered_by` field tracking execution origin.
- [x] **Structured Event Log**: Captures action payloads, result summaries, and raw shell commands.
- [x] **Action Gateway Security Policy**:
  - [x] Full validation for registered tools against input schemas.
  - [x] Raw shell command passthrough restricted strictly to `USER` source.
  - [x] Automatic rejection of unregistered tools for automated/agent sources.
  - [x] Blocked cloud metadata destination validation (`169.254.169.254`, `metadata.google.internal`).
- [x] **Universal Variable Substitution**: Contextual resolution of `$TARGET`, `$PORT`, `$SERVICE`, and `$PROTOCOL` in the Facade layer.
- [x] **Entity Browser (Tree)**: Hierarchical physical view of findings (Hosts -> Services -> Endpoints -> Vulnerabilities).
- [x] **Tabbed Job Workbench**: Parallel tool execution with independent log tabs and rolling output buffers.
- [x] **Job Control**: Implementation of `Ctrl+K` (Kill Job) to safely terminate active background processes (`SIGTERM`).
- [x] **Tab Navigation**: `Ctrl+PageUp` / `Ctrl+PageDown` horizontal workbench navigation.
- [x] **Smart Command Palette & Prompt**:
  - [x] Visual mode indicator badge: `[tool]` vs `[shell]`.
  - [x] Live context resolution status bar.
  - [x] Forced shell mode with `!` prefix and `Ctrl+L` prompt lock.
  - [x] Quick mode switching (`> !` and `! !`).
  - [x] CWD filename autocompletion via `Tab` in shell mode.
  - [x] Command execution history via `Up` / `Down` arrows.
- [x] **Workbench Persistence**: Replays tab logs and status from `event_log` upon re-entering a session.
- [x] **Advanced Entity Grouping**: Resolves graph parent-child edges to correctly nest services strictly under their host.
- [x] **Operator Scratchpad**: Docked markdown editor (`Ctrl+N`) auto-saving to `~/.cyguide/scratchpad.md`.
- [x] **Raw Shell Adapter**: Fallback adapter executing arbitrary OS terminal commands.
- [x] **Global Entity Graph (`Ctrl+G`)**: Deduplicates and merges entities across all sessions in a workspace.
- [x] **Global Job Queue**: Multi-session background task monitor grouping jobs by session.
- [x] **Cross-Session Jump**: Clicking a job in the queue seamlessly swaps active session context.
- [x] **Inline Renaming (`F2`)**: Universal inline renaming on Dashboard with case-insensitive collision validation.
- [x] **Safe Session Lifecycle Handling**: Graceful processing of deleted or moved sessions without ghost entities.
- [x] **Tab Lifecycle Management (`Ctrl+W`)**: UI for closing finished workbench tabs.
- [x] **Tab Closure Persistence**: Closed tabs are marked closed in SQLite (`closed_job_ids`) and do not reappear.
- [x] **Active/Closed Job Counters**: Real-time background job counts and persisted closed tab counts on dashboard.
- [x] **Unified Workspace Mutations in Facade**: Validates name uniqueness and kills active background processes on deletion.
- [x] **High-Density Recent Activity Log**: Compact dashboard event feed extracting IPs, ports, and domains while omitting closed tabs.
- [x] **AI Suggestions Pane**: Interactive sidebar displaying proposed findings with Approve (`Enter`) and Dismiss (`d`/`x`).
- [x] **Session Export & Import**: Atomic SQLite `.db` archive portability (`cyg session export`, `cyg session import`, and `Ctrl+E`).
- [x] **Forensic Session Archiving**: Mark sessions closed with immutable audit event logging and read-only protection against unintended mutations.
- [x] **Dynamic Split-Pane Edge Resizing**: Interactive drag handles for resizing Entity Browser and Suggestions sidebars with persistent widths.
- [x] **Unified Persistent Scratchpad**: Note-taking editor bound to `~/.cyguide/scratchpad.md` with mode `0o600`.

---

## Codebase Inline TODOs & Legacy Tech Debt Audit

| File | Line | Code / Comment | Audit Status & Resolution |
| :--- | :---: | :--- | :--- |
| `cyguide/modes/` | N/A | Legacy mode engine stubs (`power.py`, `learning.py`) | **Resolved**: Completely removed redundant `cyguide/modes/` package; execution routes through `ActionGateway` and `PowerWorkspaceFacade`. |

---

## Architectural & Specification References

For detailed architecture specifications, system contracts, and execution pipelines:
* **[System Architecture Blueprint](ARCHITECTURE.md)**
* **[Database Architecture & Relational Contracts](DATABASE.md)**
* **[Standard Schema Registry](SCHEMA_REGISTRY.md)**
* **[Ether Master Architecture & Roadmap](../../../ether/ROADMAP.md)**
