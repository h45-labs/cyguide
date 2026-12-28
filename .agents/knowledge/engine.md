# Domain Knowledge: Engine & Execution Lifecycle (Tier 2)

Tool execution, adapters, finding schemas, and `GraphStore` live upstream in `ether-core` (`h45-labs/ether`, pinned at `0.1.5` in `pyproject.toml`). CyGuide integrates with Ether through `cyguide/coordination/ether/` (`discovery.py`, `execution.py`, `persistence.py`, `evidence.py`), `cyguide/coordination/power_facade.py`, and `cyguide/pedagogy/`. Direct `ether.*` imports are pinned in `tests/unit/test_ether_boundary.py`. Do not recreate legacy `cyguide/engine/` modules.

## 1. Core Architecture & Lifecycles
- **Deep Modules**: Execution and gateway complexity live in `ether-core` (`ether.ExecutionSession`, `ether.ActionGateway`, `ether.Executor`) behind CyGuide's coordination facades: `PowerWorkspaceFacade` (`cyguide/coordination/power_facade.py`), `InvestigationSession` (`cyguide/coordination/session.py`), and `cyguide/coordination/ether/execution.py`.
   - *Failure mode* — Loading optional clients eagerly increases app import latency.
- **Decoupled Startup Network Stacks**: Never import heavy HTTP clients (`httpx`, `openai`, `anthropic`, `dotenv`) at root package level or during app startup. Primitives like `is_placeholder_key` live in `cyguide/common/__init__.py`.
- **On-Demand Screen Loading & Dynamic PEP 562 Symbol Re-Exporting**:
  - Secondary screens are registered via callables in `CyGuideApp.SCREENS` (`cyguide/app.py`).
  - `cyguide/ui/screens/__init__.py` uses PEP 562 `__getattr__` module-level dynamic resolution, cutting cold start latency without breaking imports.

## 2. Centralized Diagnostic Monitoring & Crash Trapping
- **Centralized Diagnostic Logger**: `~/.cyguide/logs/cyguide.log` managed by `cyguide/common/logging.py` with `SecureRotatingFileHandler` (atomic `0o600` mode, 5MB cap, 3 backups) and `SanitizingLogFormatter` scrubbing secrets.
- **Flight Recorder Breadcrumbs**: In-memory ring buffer (`deque(maxlen=200)`) tracking recent screen changes, tool dispatches, and key actions in $<0.01\text{ms}$.
- **Triple Exception Trap**: Hooks `sys.excepthook`, `asyncio.loop.set_exception_handler`, and Textual `App._handle_exception`/`App.panic` to dump the last 35 breadcrumbs into `cyguide.log` before terminal resets.
- **Diagnostic Health Inspection**: `DiagnosticEngine._check_logs` (`cyguide/coordination/diagnostics.py`) automatically audits log directory permissions and recent fatal crashes during `cyg doctor`.
- **CLI Log Surface**: Operators inspect or tail crash traces directly via `cyg logs` (`cyguide/cli/commands/logs.py`).

## 3. Process Execution & Subprocess Invariants
- **Argument Vector Mandate**: `shell=True` and string concatenation are strictly prohibited (`tests/unit/test_architecture.py`). Commands are executed as explicit argument vectors (`List[str]`) via `ether.Executor` / `ether.ExecutionSession` (`ether-core`), with no implicit shell fallback for unknown or disallowed commands.
- **Secret Isolation**: Subprocess spawning must pass through `ether.sanitize_subprocess_env` (invoked in `cyguide/coordination/power_facade.py`) to strip `CYGUIDE_*`, `OPENAI_*`, `ANTHROPIC_*`, `AWS_*`, `GITHUB_*`, and SSH keys.
- **Dual-Tier Token Guardrails**: Bounded generation limits (`max_tokens: 1500`) prevent runaway scanning costs. On HTTP 429 rate limits, parse standard `Retry-After` headers and enforce bounded backoff ($1\text{s} \le \text{cooldown} \le 300\text{s}$) with multi-key profile failover.
- **Category-Aware Prompt Directives**: Dynamically adapt system prompts based on tool domain and model capacity (`is_active_model_local()`). Local 4B/7B models receive rigid schemas; large cloud models receive holistic attack-chain analysis prompts.

## 4. Tool Sanitization & Ingestion Dataflow
- **The Sanitization Invariant**: Treat personal tool output as sensitive. Do not persist protected institutional streams. However, stdout fed into LLM tutor contexts MUST pass through `strip_scanner_noise` (`cyguide/common/__init__.py`) and `ExplainerBackend.redact_sensitive_artifacts()` (`cyguide/pedagogy/explainer.py`).
- **Noise Stripping**: Strips ASCII banners, diagnostic logs, and animated progress bars to prevent small open-weight model hallucination.
- **Untrusted Scanner Sanitization**: Wrap scan outputs in `<untrusted_scan_output tool="...">...</untrusted_scan_output>` and escape closing tag breakouts (`<\\/untrusted_scan_output>`) in `cyguide/pedagogy/explainer.py`.
- **Terminal stream** — Bound retained lines and measure peak allocations separately. See [performance criteria](invariants.md).
