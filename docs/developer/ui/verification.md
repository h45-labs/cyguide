# UI verification

[UI standards](README.md) · [Responsive targets](responsive.md) · [Contributor checks](../../user/CONTRIBUTING.md#5-running-verification--continuous-integration)

## Checks for every change

**Q17 · Combine automated tests with rendered review.** Start from the repository root with the development environment installed.

```sh
.venv/bin/pytest -q tests/unit/ui/test_design.py tests/integration/test_startup.py tests/integration/test_home_focus.py
.venv/bin/pytest -q tests/unit/ui/test_panes.py tests/unit/ui/test_pane_layout.py tests/unit/ui/test_form_controls.py
.venv/bin/pytest -q tests/integration/test_tui_workflow_proof.py tests/integration/test_provider_lessons.py
```

The [action snapshots](../../../tests/integration/snapshots/actions.txt) record rendered button cells on first launch at 40 × 16, 80 × 24 and 132 × 42 and the Database footer at 80 × 24. Run `.venv/bin/pytest -vv tests/integration/test_startup.py -k action_row_snapshots` to see the full diff. Inspect the changed cells and update only intentional lines. These snapshots cover label spacing and borders. Use the separate interaction and palette checks for focus, hover and colour.

- [ ] Add or update Textual pilot tests for the affected keyboard journey, including the return path. Check focus, selected identity and scroll visibility through refresh and resize.
- [ ] Check actual rendered labels and available space. A mounted button can still be clipped. Verify that hover, focus and press preserve bounds, and check the contrast of new colour pairs.
- [ ] Use isolated local data, fake execution and offline tutoring. Exercise empty, populated, unavailable and error states where applicable. Wait for a visible condition or completed worker.
- [ ] Keep snapshots of stable views with deterministic fixtures. Fix the clock or mask volatile timestamps, IDs and local paths. Preserve the width of substituted text. Review visual diffs before accepting new baselines. Keep secrets and real learner data out of captures.
- [ ] Inspect the rendered app at the [review sizes](responsive.md). Check keyboard-only operation, pointer feedback, long labels and [accessible cues](accessibility.md). Test with animations disabled.
- [ ] Record the screen, state, dimensions, keys, expected result, observed result and test or capture reference in the change description. Record outstanding gaps below.

## Phase 3.5 colour review

Run the [palette checks](../../../tests/unit/ui/test_design.py) and the [rendered Home test](../../../tests/integration/test_startup.py) with colour enabled. At 80 × 24, hover over the Learn shortcut. The description should brighten while the key stays cyan and the Learn button keeps its cyan focus edge. Press S to check the Settings prompt, then Esc to return.

At 132 × 42, press Left and Down from the first action. Check that Navigation and Application are neutral muted text, the cyan pointer stays beside Home, the active selection moves to Learn and the sidebar carries the `›_ CYGUIDE` header while the main header shows Home / Overview.

Local headless review on 2026-12-30 covered Home at 40 × 16, 80 × 24 and 188 × 46. Explore Tools and Recent Sessions used muted slate headings with cyan counts. On the wide screen, Practice was highlighted while the cyan pointer stayed beside Home. See the catalogue review below for the updated inspector. Practice alert clipping remains open.

## Personal Home review

Run the [startup journeys](../../../tests/integration/test_startup.py) and [focus journeys](../../../tests/integration/test_home_focus.py) together. The restart test runs a local formatter through a process double, removes it from the next launch’s catalogue and resumes the previous Practice session. The launch count must stay at one.

- At 40 × 16, press Down from the launch actions. Traverse the stacked lists and open Help, then press Esc. Check that the same selected row is visible.
- At 80 × 24, use six sessions and long names. Check that Browse all fits, all six sessions scroll inside Recent Sessions, and relative times remain visible. Resize through 79 and 80 columns with Recent Sessions focused.
- At 132 × 42, use Left to reach navigation and Up to wrap to Help. Resize through 109 and 110 columns and check that the saved width returns. With a running job, check the gap between the signature and counts at 72 columns.

Local headless review on 2026-12-30 covered first launch and returning learners with animations off. Learn had initial focus on an empty Home, and Resume reopened the available Practice session without replaying its command. The selected row remained visible after stacking. The Browse all action fits at 80 × 24, and the 72-column header dropped the version when the running indicator needed room. Maintainer review is still required before merging #52.

## Learn catalogue review

Run the [catalogue journeys](../../../tests/integration/test_learn_catalogue.py), [search and return tests](../../../tests/unit/ui/test_tool_browser.py) and [inspector tests](../../../tests/unit/ui/test_tool_inspector.py) with the [provider checks](../../../tests/integration/test_provider_lessons.py).

- At 80 × 24, open Learn, type `e`, press Down and use Ctrl+Down to move between matching categories. Press Enter and Esc. Check that the same tool and filter return. Try a query with no matches, press Enter and then Ctrl+U. The previous tool must stay closed.
- Tab to the overview, scroll, open Help and return with Esc. Check the reading position. Repeat with a missing binary and a tool without recipes. Verify that the overview explains what is available offline.
- Shrink to 79 × 24, 80 × 23 and 40 × 16. Check the size message and Esc. Widen to 80 columns to restore the selection. Check both sides of the 110-column list expansion.

Local headless review on 2026-12-30 covered the default catalogue and a local fixture with five output types, a missing binary and three recipes. At 80 × 24 the output wrapped in the scrollable overview and the launch button remained visible. At 132 × 42 the overview and recipes shared the available width. The course shortcut appeared only with a configured source. Maintainer review remains open.

## Screen checklist

**Q18 · Apply immediately to new and changed controls.** Exercise every consuming screen when changing a shared control. Keep existing gaps open until verified. To finish a redesigned screen, pass the common checks above and every applicable item in its row. Replace the open marker with a link to the evidence and date. A passing subset of tests alone cannot close a row.

| Open scope | Required journey and outstanding checks |
| --- | --- |
| [Home · #52](https://github.com/h45-labs/cyguide/issues/52) | [Local review · 2026-12-30](#personal-home-review) · Maintainer review pending. |
| [ ] [Learn catalogue · #64](https://github.com/h45-labs/cyguide/issues/64) | [Local review · 2026-12-30](#learn-catalogue-review) · Confirm the search, lesson return and offline paths with the maintainer. |
| [ ] [Learning Mode · #64](https://github.com/h45-labs/cyguide/issues/64) | Resize a wide lesson with Tutor open to 80 × 24. Verify collapse order, access to configuration, recovery of pane widths and a usable path without AI or recipes. |
| [ ] [Practice · #65](https://github.com/h45-labs/cyguide/issues/65) | Select a workspace and session, enter Power and return. Keep long session names identifiable and the launch action readable. Check compact workspace totals and long tool alerts at 80 × 24. |
| [ ] [Power Mode · #65](https://github.com/h45-labs/cyguide/issues/65) | Focus command input, inspect output and return while a test job runs. Verify local editing keys, long context values, shortcut hints and access to the queue. |
| [ ] [Command palette · #63](https://github.com/h45-labs/cyguide/issues/63) | Open with Ctrl+P, search, handle no matches, invoke Settings and dismiss back to the opener. Keep command names and explanations readable. |
| [ ] [Settings · #63](https://github.com/h45-labs/cyguide/issues/63) | Visit Local Ollama, Cloud AI, Database and Tools. Distinguish enabled, configured and reachable states. Check the key editor, validation, long paths and every footer action at 80 × 24. Save a preference and verify it after restart. |
| [ ] [Help and Tool Health · #63](https://github.com/h45-labs/cyguide/issues/63) | Open, scroll and dismiss each view. Check current shortcuts, missing-tool explanations, readable recovery steps and focus restoration. |
