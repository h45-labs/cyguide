# Domain Knowledge: Tool Adapters & Ether Boundary (Tier 2)

## 1. Upstream Tool Ecosystem (`ether-core`)
- **Smart Adapter / Stupid Framework**: CyGuide owns the terminal UI, coordination, and pedagogy. Security tool plugins (`tools/<name>/manifest.toml` and `tools/<name>/adapter.py`) and `BaseFinding` schemas live upstream in `ether-core` (`h45-labs/ether`, pinned at `0.1.5` in `pyproject.toml`).
- **No Local Tool Duplication**: Do not create `tools/`, `cyguide/engine/`, or `cyguide/schemas/` inside `cyguide/`. Extend tool adapters and schemas in `oss/ether`.
- **Adapter Authoring & DevKit**: When scaffolding or validating `ether-core` tool plugins in `oss/ether`, use the `ether-devkit` skill (`skills/ether-devkit`).

## 2. CyGuide Integration & Schema Sync
- **Discovery & Execution Bridges**: CyGuide discovers and invokes registered Ether tools through `cyguide/coordination/ether/discovery.py` and `cyguide/coordination/ether/execution.py` (with evidence recovery in `cyguide/coordination/ether/evidence.py`).
- **Schema Registry Sync**: `docs/developer/SCHEMA_REGISTRY.md` is auto-generated from the installed `ether.schemas` package via `python3 scripts/generate_schema_registry.py` and verified in CI/pre-commit with `--check`.
- **Output Sanitization**: Before feeding tool output into LLM tutor contexts, CyGuide strips noise via `strip_scanner_noise` (`cyguide/common/__init__.py`) and redacts/isolates content in `ExplainerBackend` (`cyguide/pedagogy/explainer.py`).
