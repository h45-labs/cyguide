## Summary

<!-- Briefly describe the purpose of this PR and what problem it solves. -->

Fixes # <!-- Issue number if applicable -->

---

## Type of Change

- [ ] Bug fix (non-breaking fix for an existing issue)
- [ ] New feature (non-breaking enhancement)
- [ ] Coordination / Ether integration (`cyguide/coordination/`)
- [ ] Pedagogy / Tutor (`cyguide/pedagogy/`)
- [ ] UI / CLI / CSS improvement (`cyguide/ui/` or `cyguide/cli/`)
- [ ] Documentation update
- [ ] CI / Workflow / Build / Packaging change

<!-- Note: Tool adapters, finding schemas, and core engine changes belong upstream in h45-labs/ether. -->

---

## Architectural Tier Check

- [ ] **CODEOWNERS Protected (`@h45sh`)**: Modifies `cyguide/paths.py`, `cyguide/coordination/`, `cyguide/pedagogy/`, `.github/workflows/`, `.github/SECURITY.md`, `.github/CODEOWNERS`, `Dockerfile`, or `pyproject.toml`.
- [ ] **Presentation / Tooling / Docs**: Modifies `cyguide/ui/`, `cyguide/cli/`, `docs/`, `scripts/`, or `tests/`.

---

## Pre-Merge Verification Checklist

- [ ] Code adheres to project standards (`ruff format --check .` and `ruff check .`).
- [ ] Fast pre-flight invariants pass (`pytest -m tier0`).
- [ ] Automated verification passes (`./scripts/verify.sh`, including full `pytest`, schema registry sync, and `python3 -m cyguide doctor --json`).
- [ ] If `ether-core` or `docs/developer/SCHEMA_REGISTRY.md` was updated, `python3 scripts/generate_schema_registry.py --check` passes.
- [ ] If dependencies or packaging changed, wheel verification passes (`python -I scripts/verify_wheel.py`).
- [ ] No decorative emojis have been added in documentation, code, or commit messages.
