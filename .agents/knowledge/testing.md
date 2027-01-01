# Domain Knowledge: Testing Architecture & Quality Assurance (Tier 2)

## 1. Multi-Tier Testing Pyramid
- **Tier 0 Pre-Flight Invariants (`pytest -m tier0 -q`)**: Runs 28 AST checks, import constraints, and core unit invariants across `tests/unit/test_architecture.py` and `tests/unit/test_ether_boundary.py`.
- **Tier 1 Domain & Coordination Contracts**: Pure domain state controllers (`KeyProfileManager` in `tests/unit/coordination/test_config_service.py` and `tests/unit/cli/test_config_state.py`), coordination unit suites (`tests/unit/coordination/`), and pedagogy unit suites (`tests/unit/pedagogy/`). Full consolidated suite comprises 549 tests.
- **Tier 2 Upstream Engine & Adapter Fuzzing**: Tool adapter fuzzing, `GraphStore` property tests, and schema contract tests live upstream in `oss/ether` (`ether-core`).
- **Tier 3 Integration & Headless Operator Proofs**: Complete headless Textual operator journeys (`tests/integration/test_tui_workflow_proof.py`), CLI flows (`tests/integration/test_cli_flow.py`), invocation contracts (`tests/integration/test_invocation_contract.py`), and evidence recovery (`tests/integration/test_evidence_recovery.py`) without requiring display servers.

## 2. AST Mechanical Architectural Gates (`tests/unit/test_architecture.py` & `tests/unit/test_ether_boundary.py`)
- **Prohibited AST Nodes**: Mechanical enforcement prevents developer drift by failing CI if:
  - `shell=True` or `os.system` is introduced anywhere in the repository.
  - Direct `subprocess` calls are imported or executed inside `cyguide/ui/`.
  - Raw SQL drivers (`sqlite3`, `aiosqlite`) are imported in `cyguide/ui/` or `cyguide/cli/`.
  - `cyguide/pedagogy/` or `cyguide/coordination/` imports `cyguide/ui/`.
  - Unparameterized SQL format strings (`execute(f"...")` or `execute("..." % ...)`) are introduced.
  - Application or `ExecutionSession` private state is penetrated across module seams.
- **Ether Import Boundary**: `tests/unit/test_ether_boundary.py` pins every allowed `ether.*` import by file and symbol outside `cyguide/coordination/ether/`.

## 3. Hermetic Isolation & Wheel Verification
- **Hermetic Test Fixtures**: Use `isolate_cyguide_data_dir`, `ether.GraphStore(":memory:")` (closed in teardown), `FakeCommandRunner`, and `FastMockExplainer` (`tests/conftest.py`, `tests/integration/conftest.py`). Keep tests free of `~/.cyguide` writes, live network calls, or real scanner binaries.
- **Installed Wheel Verification**: CI verifies the built `.whl` outside the checkout using `python -I scripts/verify_wheel.py`, asserting `ether-core==0.1.5`, absence of legacy `cyguide.engine` / `cyguide.schemas`, 9 `.tcss` files in `cyguide/ui/styles/`, absence of `cyguide/ui/style.css`, `cyguide/ui/screens/learner_home.py`, and `pyperclip`, plus `cyg doctor --json` and synthetic integration tests.

## 4. Anti-Flakiness Rules & DOM Decoupling
- **Decoupled Domain Controllers**: Never mount an entire Textual application and burn seconds in `pilot.pause()` sleeps just to verify domain logic (such as API key uniqueness or deletion fallback). Extract domain logic into pure controllers (`KeyProfileManager`) and test with sub-second unit tests.
- **Textual Yield Discipline**: When testing UI widgets, use `await pilot.pause()` exclusively to yield to Textual's event loop for layout calculation and event dispatching.
