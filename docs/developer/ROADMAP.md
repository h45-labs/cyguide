# CyGuide roadmap

[Decision map](planning-decisions.md) · [Architecture](ARCHITECTURE.md#adr-20-examination-evidence-and-institutional-authority) · [GitHub issues](https://github.com/h45-labs/cyguide/issues)

## Strategic outcomes

These are delivery goals. The current client supports personal Learning Mode and Power Mode.

- **Provider-led learning.** Let external systems deliver courses through one client. Lessons can stand alone or use approved Ether integrations.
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

Reviewed against dev at [0607539](https://github.com/h45-labs/cyguide/commit/0607539) for [#46](https://github.com/h45-labs/cyguide/issues/46). Keep the [original plan](#historical-planning-snapshot) for provenance. Its release headings and checkboxes do not schedule work.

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

The [wheel check](../../scripts/verify_wheel.py) runs from a temporary directory with isolated data. It verifies installed imports, CLI startup, JSON diagnostics, both modes, discovery and restart recovery. Attach revisions, hashes, dependency versions, full suite and CI results to the issue for the release being verified. Link the [invocation proof](https://github.com/h45-labs/cyguide/issues/41) and [external wheel proof](https://github.com/h45-labs/ether/issues/205#issuecomment-8117572475).

Release Please remains manual. Before dispatch, verify that the published Ether wheel satisfies the same checks without the source override. The release workflow repeats this check before PyPI upload. Keep the migration unreleased until that succeeds. Back up the data directory before upgrading. For rollback, stop CyGuide, preserve the new data separately, reinstall the previous published client in a fresh environment and restore the matching backup. Revert the integration through a reviewed change if needed. Do not assume that the bundled engine can read migrated sessions.

### Invocation tests

For [#41](https://github.com/h45-labs/cyguide/issues/41), run `.venv/bin/python -m pytest -q tests/integration/test_invocation_contract.py` from CyGuide with the candidate Ether wheel installed. The [fixture](../../tests/integration/conftest.py) registers a synthetic formatter and intercepts process creation. It checks repeated flags, quoted whitespace, Unicode and rejection of a manifest without an adapter in Learning and Power modes.

The migration branch passed these tests on Python 3.12.12 with `ether-core` 0.1.5 built from [Ether dev at 2cf3bfe](https://github.com/h45-labs/ether/commit/2cf3bfeb101def1d4a27280608e0710ced79ec2f) (wheel SHA-256 `504bde5fff1cd45cfe8df1ba06b7770eef2c1f92901fd81007c00ebe73365d86`). The earlier 0.1.4 run covered only part of the contract. These checks cover registered tool submissions. See the separate examination policy and migration installation records in [#43](https://github.com/h45-labs/cyguide/issues/43) and [#47](https://github.com/h45-labs/cyguide/issues/47).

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

The [integrated migration proof](https://github.com/h45-labs/cyguide/issues/47#issuecomment-8118260820) supersedes branch-only results. The local candidate does not establish published package support or examination policy.

## Historical planning snapshot

The [pre-alignment plan at 0607539](https://github.com/h45-labs/cyguide/blob/060753926c4e8b213710d75d4e0c2872fe15d767/docs/developer/ROADMAP.md#historical-planning-snapshot) preserves the original checklists, diagrams and proposed releases. Use [historical reconciliation](#historical-reconciliation) to check their disposition before proposing work.
