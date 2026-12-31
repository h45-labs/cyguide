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

- With courses available, open Courses from Home with C, the Courses button and the sidebar. Press Esc after each visit to return to Home. At 40 and 56 columns, check that Resume, Learn, Courses and Practice all fit on one line.
- At 40 × 16, press Down from the launch actions. Traverse the stacked lists and open Help, then press Esc. Check that the same selected row is visible.
- At 80 × 24, use six sessions and long names. Check that Browse all fits, all six sessions scroll inside Recent Sessions, and relative times remain visible. Resize through 79 and 80 columns with Recent Sessions focused.
- At 132 × 42, use Left to reach navigation and Up to wrap to Help. Resize through 109 and 110 columns and check that the saved width returns. With a running job, check the gap between the signature and counts at 72 columns.

Local headless review on 2026-12-30 covered first launch and returning learners with animations off. Learn had initial focus on an empty Home, and Resume reopened the available Practice session without replaying its command. The selected row remained visible after stacking. The Browse all action fits at 80 × 24, and the 72-column header dropped the version when the running indicator needed room. Maintainer review is still required before merging #52.

## Learn catalogue review

Run the [catalogue journeys](../../../tests/integration/test_learn_catalogue.py), [search and return tests](../../../tests/unit/ui/test_tool_browser.py) and [inspector tests](../../../tests/unit/ui/test_tool_inspector.py) with the [provider checks](../../../tests/integration/test_provider_lessons.py).

- At 80 × 24, open Learn, type `e`, press Down and use Ctrl+Down to move between matching categories. Press Enter and Esc. Check that the same tool and filter return. Try a query with no matches, press Enter and then Ctrl+U. The previous tool must stay closed.
- Mark the last unfinished recipe or lesson with M, then press Esc. Check that the sidebar shows a green ✓ beside only the completed item. Restart, resume the course and undo a mark. Verify that the checkmark disappears and the preview count drops. Tools with no recipes stay unmarked.
- Tab to a long preview, scroll, open Help and return with Esc. Check the reading position. Repeat with a missing binary and a tool without recipes. Verify that the preview explains what is available offline.
- Shrink to 79 × 24, 80 × 23 and 40 × 16. Check the size message and Esc. Widen to 80 columns to restore the selection. Check the list at 110 and 132 columns.

Headless review on 2026-12-30 covered the shared Learn and Courses layout. At 80 × 24 and 187 × 44, the sidebar extends from header to footer and its search field aligns with the preview title. Type directly from either list to filter it. At 80 × 24 the default tool showed all seven recipes. A 30-lesson syllabus scrolled with its action visible at 80 × 24 and 132 × 42. Selection and focus returned after shrinking to 40 × 16. Maintainer visual review remains open.

### Read-only recipes

From the normal launch, check the recipe count above a selected tool’s numbered list. Search for Domain Registrar, open whois and select the third recipe using the keyboard. The corresponding text should scroll into view without changing the command preview. Press M in the list and check the sidebar and card title for a checkmark. Press Esc to recover the search and confirm the completed count. Restart with the same data directory, check the mark, then undo it with M. Verify a tool without cards still has its empty state. The [catalogue test](../../../tests/integration/test_learn_catalogue.py) also runs against the installed wheel.

### Offline readings

Launch `cyg`, open Courses at 80 × 24 with **C** from Home and press Enter to open the first exercise without selecting a tool. Press M, Down, Enter and Tab twice + End. Return with Esc and check that one lesson is complete and Enter resumes the second exercise. Press Esc to return to Home. Repeat at 132 × 42. The [reader tests](../../../tests/integration/test_provider_lessons.py) cover the normal launch, custom providers and an embedded app without a source.

## Learning Mode review

Local Textual review · 2026-12-30 (remains valid as of 2026-12-31; maintainer visual sign-off pending). From Home, press L and Enter at 132 × 42. The recipe list, reading and Tutor share the available width. Choose the seventh reading with Down and Enter. At 80 × 24, Tutor collapses first and the sidebar cursor and selected reading stay in view. At 40 × 16 the reading occupies the available width. Check that Esc returns to the catalogue.

With no model configured, check the **No model** label and open Notes with Ctrl+N. For a tool without recipes, open **rustscan** and press Ctrl+Left to reach Theory. The [reading tests](../../../tests/integration/test_lesson_reading.py) and [layout tests](../../../tests/integration/test_learning_layout.py) cover selection, offline reading and pane recovery.

## Practice and Power Mode review

Local rendered review · 2026-12-31 (ordinary `cyg` app with isolated data at `40 × 16`, `80 × 24` and `132 × 42`, empty and populated states, animations off; maintainer visual sign-off pending). Practice and Power Mode defects found during review were fixed in [PR #67](https://github.com/h45-labs/cyguide/pull/67). Rendered re-check against the PR #67 worktree on 2026-12-31 confirmed that at `40 × 16` Practice displays `"Practice needs 80 × 24."` and `Esc` returns Home, at `80 × 24` the empty overview/placeholder wraps without clipping, and at `132 × 42` the Practice layout is readable. PR #67 also adds rendered/regression coverage for Power Mode title truncation preserving the full status badge.

Open Practice at 80 × 24 and select a session. Drag the workspace divider, use Ctrl+[ and Ctrl+] and toggle the sidebar twice with Ctrl+B. Verify that the header and activity rules meet both vertical dividers and the previous width returns after widening the terminal. Check that the two job metrics fit and **Discovered Entities** shows a single total. Switch between empty and populated sessions, then widen to 132 × 42. Verify that category counts align on the right, the focus indicator moves without shifting the panes, and **C Archive** and **Enter Power** are visible. The [Practice tests](../../../tests/unit/ui/test_panes.py) cover resizing and count updates. The [session overview test](../../../tests/unit/ui/test_app.py) checks stored findings and the launch action.

Enter Power Mode, verify session header truncation with the status badge, check local editing keys (`Home`, `Ctrl+A`, `Backspace`, `Ctrl+U`) protect the `> ` prefix, check that `F3` reveals the wordlist without IP, interface or directory badges at 80 × 24 and 132 × 42, dismiss with `Esc` or `F3` and verify the draft and focus survive, access the job queue with `Tab`, interrupt a running job with `Ctrl+K`, toggle shell lock with `Ctrl+L`, reopen a saved session after restart without command replay and return via Practice to Home. Covered by [panes tests](../../../tests/unit/ui/test_panes.py), [Power screen tests](../../../tests/unit/ui/test_power_screen.py) and [workflow proof](../../../tests/integration/test_tui_workflow_proof.py).

## Supporting interfaces review

Local rendered and headless review · 2026-12-31 (ordinary `cyg` app with isolated data at `40 × 16`, `80 × 24` and `132 × 42`, empty and populated states, animations off; maintainer visual sign-off pending). Settings, Help and Command Palette defects found during review were fixed in [PR #68](https://github.com/h45-labs/cyguide/pull/68). Rendered re-check against the PR #68 worktree on 2026-12-31 confirmed that at `40 × 16` Settings, Help and Command Palette each show their `80 × 24` recovery message with `Esc` dismissal, and PR #68 pilot tests cover Settings, Help and Command Palette recovery, focus and `Esc` handling.

- **Command Palette (`Ctrl+P`):** Displays the `›_ CyGuide  /  Command Palette` header and exit/navigation hints, handles search and empty no-matches feedback cleanly, opens Settings and Tool Health, and restores focus back to the opener across Home, Practice, Learn, Learning Mode and Power Mode.
- **Settings (`ConfigModal`):** Fits all four tabs (`Local LLM (Ollama)`, `Cloud AI`, `Database`, `Tools`), the key editor and the four footer actions at 80 × 24 using compact one-row left-bordered inset controls without nested rounded boxes. Distinguishes enabled, configured and reachable AI states, separates loaded tool manifests from available `PATH` binaries, and persists saved preferences across restart.
- **Help (`ShortcutsDialog`) & Tool Health (`ToolHealthModal`):** Help uses the shared `›_ CyGuide  /  Help` header, compact `Close` action and updated shortcuts (with `Ctrl+Shift+C` removed). Tool Health removes decorative diamond glyphs, explains missing tools alongside `INSTALLATION_HINTS` and `Settings → Tools` recovery guidance as rows are highlighted, keeps a fixed `22`-row card height across rapid scrolling, and restores focus on dismiss.
- **Notifications, First Launch & Secondary Modals:** Uniform `42×3` (`35×3` at `40×16`) bottom-right boxless left-accent toasts (`max 3`, `2` below 20 rows) with zero orphaned `ToastHolder` spacers; fresh `--data-dir` first launch renders AI-free `LEARN` + `PRACTICE` discovery cleanly at `40×16`, `80×24` and `132×42`; and `ConfirmationDialog`, `RenameDialog`, `SaveCheckpointModal`, `LoadCheckpointModal` and `PreflightModal` align with compact `action-compact` buttons and flat left-bordered insets.

Covered by [form control tests](../../../tests/unit/ui/test_form_controls.py), [config tests](../../../tests/unit/cli/test_config.py), [supporting UI tests](../../../tests/unit/ui/test_supporting_ui.py), [Home modal stability tests](../../../tests/unit/ui/test_home_modal_stability.py), [compat tests](../../../tests/unit/ui/test_textual_compat.py) and [diagnostics tests](../../../tests/unit/coordination/test_diagnostics.py).

## Screen checklist

**Q18 · Apply immediately to new and changed controls.** Exercise every consuming screen when changing a shared control. Keep existing gaps open until verified. To finish a redesigned screen, pass the common checks above and every applicable item in its row. Replace the open marker with a link to the evidence and date. A passing subset of tests alone cannot close a row.

Phase 1 local acceptance evidence (audit tracking [#69](https://github.com/h45-labs/cyguide/issues/69), roadmap [#40](https://github.com/h45-labs/cyguide/issues/40)) records local rendered reviews and PR re-checks below, while every checklist row remains open (`[ ]`) until maintainer visual sign-off is completed.

| Open scope | Required journey and outstanding checks |
| --- | --- |
| [ ] [Home · #52](https://github.com/h45-labs/cyguide/issues/52) | [Local review · 2026-12-30](#personal-home-review) · Maintainer review pending. |
| [ ] [Learn catalogue · #64](https://github.com/h45-labs/cyguide/issues/64) | [Local review · 2026-12-30](#learn-catalogue-review) · Confirm the search, lesson return and offline paths with the maintainer. |
| [ ] [Learning Mode · #64](https://github.com/h45-labs/cyguide/issues/64) | [Local review · 2026-12-30](#learning-mode-review) (valid as of 2026-12-31) · Maintainer visual sign-off pending. |
| [ ] [Practice · #65](https://github.com/h45-labs/cyguide/issues/65) | [Local review · 2026-12-31](#practice-and-power-mode-review) ([PR #67](https://github.com/h45-labs/cyguide/pull/67)) · `40 × 16` size message + `Esc` to Home, `80 × 24` overview wrapping and `132 × 42` layout verified locally; maintainer visual sign-off pending. |
| [ ] [Power Mode · #65](https://github.com/h45-labs/cyguide/issues/65) | [Local review · 2026-12-31](#practice-and-power-mode-review) ([PR #67](https://github.com/h45-labs/cyguide/pull/67)) · Title truncation preserving full status badge covered in PR #67; maintainer visual sign-off pending. |
| [ ] [Command palette · #63](https://github.com/h45-labs/cyguide/issues/63) | [Local review · 2026-12-31](#supporting-interfaces-review) ([PR #68](https://github.com/h45-labs/cyguide/pull/68)) · `40 × 16` `80 × 24` recovery message, `Esc` dismissal, recovery and focus verified locally; maintainer visual sign-off pending. |
| [ ] [Settings · #63](https://github.com/h45-labs/cyguide/issues/63) | [Local review · 2026-12-31](#supporting-interfaces-review) ([PR #68](https://github.com/h45-labs/cyguide/pull/68)) · `40 × 16` `80 × 24` recovery message, `Esc` dismissal, recovery and focus verified locally; maintainer visual sign-off pending. |
| [ ] [Help and Tool Health · #63](https://github.com/h45-labs/cyguide/issues/63) | [Local review · 2026-12-31](#supporting-interfaces-review) ([PR #68](https://github.com/h45-labs/cyguide/pull/68)) · `40 × 16` `80 × 24` recovery message, `Esc` dismissal, recovery and focus verified locally; maintainer visual sign-off pending. |
