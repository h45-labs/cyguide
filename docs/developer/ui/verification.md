# UI verification

[UI standards](README.md) · [Responsive targets](responsive.md) · [Contributor checks](../../user/CONTRIBUTING.md#5-running-verification--continuous-integration)

## Checks for every change

**Q17 · Combine automated tests with rendered review.** Start from the repository root with the development environment installed.

```sh
.venv/bin/pytest -q tests/unit/ui/test_design.py tests/integration/test_startup.py
.venv/bin/pytest -q tests/integration/test_tui_workflow_proof.py
```

The first command checks palette consistency, contrast, the signature and Home interactions. The second exercises the catalogue, Learn and Power workflows. These are starting points. Screen-wide clipping checks and stable visual baselines remain incremental work.

- [ ] Add or update Textual pilot tests for the affected keyboard journey, including the return path. Check focus, selected identity and scroll visibility through refresh and resize.
- [ ] Check actual rendered labels and available space. A mounted button can still be clipped. Verify that hover, focus and press preserve bounds, and check the contrast of new colour pairs.
- [ ] Use isolated local data, fake execution and offline tutoring. Exercise empty, populated, unavailable and error states where applicable. Wait for a visible condition or completed worker.
- [ ] Keep snapshots of stable views with deterministic fixtures. Fix the clock or mask volatile timestamps, IDs and local paths. Preserve the width of substituted text. Review visual diffs before accepting new baselines. Keep secrets and real learner data out of captures.
- [ ] Inspect the rendered app at the [review sizes](responsive.md). Check keyboard-only operation, pointer feedback, long labels and [accessible cues](accessibility.md). Test with animations disabled.
- [ ] Record the screen, state, dimensions, keys, expected result, observed result and test or capture reference in the change description. Record outstanding gaps below.

## Screen checklist

**Q18 · Apply immediately to new and changed controls.** Exercise every consuming screen when changing a shared control. Keep existing gaps open until verified. To finish a redesigned screen, pass the common checks above and every applicable item in its row. Replace the open marker with a link to the evidence and date. A passing subset of tests alone cannot close a row.

| Open scope | Required journey and outstanding checks |
| --- | --- |
| [ ] [Home · #52](https://github.com/h45-labs/cyguide/issues/52) | Launch empty and returning. Verify a single primary action, one unboxed counts line and usable lists at 40 × 16. Resume, return and confirm no replay. |
| [ ] [Learn catalogue · #64](https://github.com/h45-labs/cyguide/issues/64) | Search, filter, open and return to the same tool. Keep metadata readable at 80 × 24. Avoid repetitive zero-recipe labels and explain available alternatives. |
| [ ] [Learning Mode · #64](https://github.com/h45-labs/cyguide/issues/64) | Read the lesson at 80 × 24 with Tutor initially open. Verify collapse order, access to configuration, recovery of pane widths and a usable path without AI or recipes. |
| [ ] [Practice · #65](https://github.com/h45-labs/cyguide/issues/65) | Select a workspace and session, enter Power and return. Keep long session names identifiable and the launch action readable. Keep unrelated tool alerts secondary. |
| [ ] [Power Mode · #65](https://github.com/h45-labs/cyguide/issues/65) | Focus command input, inspect output and return while a test job runs. Verify local editing keys, readable shortcut hints and access to the queue. |
| [ ] [Command palette · #63](https://github.com/h45-labs/cyguide/issues/63) | Open with Ctrl+P, search, handle no matches, invoke Settings and dismiss back to the opener. Keep command names and explanations readable. |
| [ ] [Settings · #63](https://github.com/h45-labs/cyguide/issues/63) | Visit Local Ollama, Cloud AI, Database and Tools. Distinguish enabled, configured and reachable states. Check the key editor, validation, long paths and every footer action at 80 × 24. Save a preference and verify it after restart. |
| [ ] [Help and Tool Health · #63](https://github.com/h45-labs/cyguide/issues/63) | Open, scroll and dismiss each view. Check current shortcuts, missing-tool explanations, readable recovery steps and focus restoration. |
