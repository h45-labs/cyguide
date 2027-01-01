# CyGuide roadmap

[Decision map](planning-decisions.md) · [Architecture](ARCHITECTURE.md) · [GitHub issues](https://github.com/h45-labs/cyguide/issues)

## Personal learning

Build a complete standalone application for independent cybersecurity learners. Learners can choose a tool, follow a recipe, practise in a workspace and return to their work without an account or AI. Ether supplies execution. CyGuide owns the learning experience.

## Delivery

[Roadmap #40](https://github.com/h45-labs/cyguide/issues/40) tracks priorities and integrated evidence. The order below guides development. Each stage needs a real learner workflow before it earns space on [Home](../../PRODUCT.md).

### Phase 1 — Personal UI foundation (accepted)

All eight UI screens passed maintainer visual review on `dev` at [089b997](https://github.com/h45-labs/cyguide/commit/089b997fb41692f0f43edc805703f33a6fdb57e7).

| Order | Focus | Status |
| --- | --- | --- |
| 1 | Personal dashboard · [#52](https://github.com/h45-labs/cyguide/issues/52) | Complete. |
| 2 | Navigation and session continuity · [#52](https://github.com/h45-labs/cyguide/issues/52) | Complete. |
| 3 | Learning Mode UI · [#64](https://github.com/h45-labs/cyguide/issues/64) | UI complete; content and course phases continue in Phase 2. |
| 4 | Practice and Power Mode · [#65](https://github.com/h45-labs/cyguide/issues/65) | Complete. |
| 5 | Settings and onboarding · [#63](https://github.com/h45-labs/cyguide/issues/63) | Complete. |

### Phase 1.5 — Repository cleanup and architecture (complete)

Completed the audit, module ownership agreement, subsystem refactoring, performance tuning, and CI architecture guards independently of the upstream release dependency in [#69](https://github.com/h45-labs/cyguide/issues/69).

| Order | Focus | How to verify it | Status |
| --- | --- | --- | --- |
| 1.5.1 | Repository audit · [#77](https://github.com/h45-labs/cyguide/issues/77) | Read-only baseline of lint, tests, tracked artifacts, unused dependencies, duplication, stale docs and import cycles. | Complete (baseline recorded in [`0b4f583`](https://github.com/h45-labs/cyguide/commit/0b4f583)). |
| 1.5.2 | Architecture review · [#78](https://github.com/h45-labs/cyguide/issues/78) | Agreed module ownership, call paths, interfaces and compatibility rules recorded in [ARCHITECTURE.md](ARCHITECTURE.md) and [planning-decisions.md](planning-decisions.md). | Complete ([`0b4f583`](https://github.com/h45-labs/cyguide/commit/0b4f583)). |
| 1.5.3 | Systematic refactoring · [#79](https://github.com/h45-labs/cyguide/issues/79) | Small, behavior-tested changes per subsystem preserving Phase 1 UI, CLI and checkpoint compatibility. | Complete ([`e77ccc3`](https://github.com/h45-labs/cyguide/commit/e77ccc3)–[`46b1696`](https://github.com/h45-labs/cyguide/commit/46b1696)). |
| 1.5.4 | Performance and reliability · [#80](https://github.com/h45-labs/cyguide/issues/80) | Startup, rendering, memory, cancellation and cleanup measurements compared against the audit baseline. | Complete ([`d083f36`](https://github.com/h45-labs/cyguide/commit/d083f36)–[`2eb72d5`](https://github.com/h45-labs/cyguide/commit/2eb72d5)). |
| 1.5.5 | Architecture and CI checks · [#81](https://github.com/h45-labs/cyguide/issues/81) | Targeted regression tests, reconciled verification commands and passing CI checks before content expansion. | Complete ([`d6c9a1a`](https://github.com/h45-labs/cyguide/commit/d6c9a1a)). |

### Phase 2 — Offline content and open course provider contract ([#64](https://github.com/h45-labs/cyguide/issues/64))

Bundled tools, recipes and protocol theory remain usable offline without an account or AI. Courses build on [local course reading](ARCHITECTURE.md#local-courses) from [#42](https://github.com/h45-labs/cyguide/issues/42) and add an optional, open provider contract for external course endpoints.

| Order | Focus | How to verify it |
| --- | --- | --- |
| 2.1 | Offline tool coverage, recipes and theory · [#82](https://github.com/h45-labs/cyguide/issues/82) | Inventory registered tools against recipe cards and theory, fill verified gaps, and verify offline search, reading and wheel contents. |
| 2.2 | Open course provider contract · [#83](https://github.com/h45-labs/cyguide/issues/83) | Versioned specification for catalogue, syllabus, stable IDs, Markdown lessons, assets, caching and untrusted-content boundaries. |
| 2.3 | Lightweight reference course server · [#84](https://github.com/h45-labs/cyguide/issues/84) | Reproducible static HTTP content tree and contract checks covering valid responses, missing resources and version updates. |
| 2.4 | Configurable providers and offline cache · [#85](https://github.com/h45-labs/cyguide/issues/85) | Opt-in provider selection behind `CourseSource`, strict origin and redirect validation, atomic caching and offline recovery. |
| 2.5 | Markdown lessons, diagrams and exercises · [#86](https://github.com/h45-labs/cyguide/issues/86) | One or two complete modules rendered in Courses and Learning Mode without AI or network; revisit [#51](https://github.com/h45-labs/cyguide/issues/51) only when a concrete activity requires it. |

### Subsequent milestones

- **Bookmarks and learning progress.** Define what learners can save and what counts as completion. Verify local persistence and recovery before showing progress on Home.
- **Authenticated remote providers and progress sync (deferred).** Optional authenticated course endpoints and cross-device progress synchronization, deferred until the open provider contract in [#83](https://github.com/h45-labs/cyguide/issues/83)–[#86](https://github.com/h45-labs/cyguide/issues/86) is proven.

**Content foundation.** Use the [bundled offline exercises](../../content/README.md) to check short and long readings. In Phase 2.5, validate lesson layout, diagrams and exercises with one or two modules before expanding coverage.

**UI delivery.** Follow the [UI standards and rollout](ui/README.md#rollout) within each stage. Track existing gaps and completion evidence in the [screen checklist](ui/verification.md#screen-checklist).

**Review in the application.** Agree on the learner’s goal and keyboard path, then review the real screen at narrow and wide sizes. Exercise empty, returning and unavailable states with isolated local data. Keep synthetic scenarios in tests. Preserve CLI compatibility, personal shortcuts, AI-free operation and Blacksmith CI.

## Historical reconciliation

Reviewed against dev at [9bf4879](https://github.com/h45-labs/cyguide/commit/9bf4879) for [#46](https://github.com/h45-labs/cyguide/issues/46). Historical release headings and checkboxes do not schedule work.

| Earlier proposal | Disposition and owner |
| --- | --- |
| Engine split, invocation and installed candidate | Integrated via [#41](https://github.com/h45-labs/cyguide/issues/41), [#48](https://github.com/h45-labs/cyguide/issues/48) and [#47](https://github.com/h45-labs/cyguide/issues/47). Ether owns adapters, execution, graph and process safety. The published dependency gate remains below. |
| Workbench, CLI, diagnostics, layout, preflight and checkpoints | Preserve personal behaviour. CyGuide owns navigation compatibility in [#52](https://github.com/h45-labs/cyguide/issues/52). |
| Course tracks | Reuse ordered lessons and local fixtures in [#42](https://github.com/h45-labs/cyguide/issues/42) and [#51](https://github.com/h45-labs/cyguide/issues/51). |
| PTY, interactive terminals and background performance | Defer PTY pending upstream support. Keep current CI and benchmarks. Revisit profiling and concurrency when a measured learner workflow needs them. |
| Syntax highlighting, certificate views, screenshots, search, diffs, Git history, scripting and report exports | Defer education-specific views. General investigation improvements belong upstream. No implicit shell fallback. |
| Autonomous cockpit, agents, cross-session approvals, advisors, journals, group collaboration and graph rollups | Outside the client roadmap. Preserve isolation. Defer model evaluation datasets. |
| Import isolation and input safety | Retain architecture and Ether import tests. Extend with [#51](https://github.com/h45-labs/cyguide/issues/51). |
| Linux binary, profile bundling, distribution packages, promotion and launch | Revisit distribution when the personal release is ready. Preserve existing channels. |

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

The [wheel check](../../scripts/verify_wheel.py) runs from a temporary directory with isolated data. It verifies installed imports, CLI startup, JSON diagnostics, both modes, discovery and restart recovery. Attach revisions, hashes, dependency versions, full suite and CI results to the issue for the release being verified. Link the [invocation proof](https://github.com/h45-labs/cyguide/issues/41) and [external wheel proof](https://github.com/h45-labs/ether/issues/205#issuecomment-8117572475).

Release Please remains manual. Before dispatch, verify that the published Ether wheel satisfies the same checks without the source override. The release workflow repeats this check before PyPI upload. Keep the migration unreleased until that succeeds. Back up the data directory before upgrading. For rollback, stop CyGuide, preserve the new data separately, reinstall the previous published client in a fresh environment and restore the matching backup. Revert the integration through a reviewed change if needed. Do not assume that the bundled engine can read migrated sessions.

### Invocation tests

For [#41](https://github.com/h45-labs/cyguide/issues/41), run `.venv/bin/python -m pytest -q tests/integration/test_invocation_contract.py` from CyGuide with the candidate Ether wheel installed. The [fixture](../../tests/integration/conftest.py) registers a synthetic formatter and intercepts process creation. It checks repeated flags, quoted whitespace, Unicode and rejection of a manifest without an adapter in Learning and Power modes.

The migration branch passed these tests on Python 3.12.12 with `ether-core` 0.1.5 built from [Ether dev at 2cf3bfe](https://github.com/h45-labs/ether/commit/2cf3bfeb101def1d4a27280608e0710ced79ec2f) (wheel SHA-256 `504bde5fff1cd45cfe8df1ba06b7770eef2c1f92901fd81007c00ebe73365d86`). The earlier 0.1.4 run covered only part of the contract. These checks cover registered tool submissions. See the migration installation records in [#47](https://github.com/h45-labs/cyguide/issues/47).

### Ether wheel handoff

For [#48](https://github.com/h45-labs/cyguide/issues/48), use CyGuide revision `dd986e1e56a46a9bf188ca5cc52855a8f34ac9e9` on `refactor/rebase-on-ether-core` and the Ether revision above. See the [integration boundary](ARCHITECTURE.md#ether-integration-boundary) for import exceptions and the [recovery fixture](../../tests/integration/test_evidence_recovery.py) for session checks. The local CyGuide 1.11.0 candidate wheel had SHA-256 `3dff03500f78b4c6305c66f1eddd4bf8209894ac5be86be22c4ffb9f595b8ac8`. All 55 packaged Python files matched the candidate. Record new digests when rebuilding.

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

The [integrated migration proof](https://github.com/h45-labs/cyguide/issues/47#issuecomment-8118260820) supersedes branch-only results. The local candidate does not establish published package support.
