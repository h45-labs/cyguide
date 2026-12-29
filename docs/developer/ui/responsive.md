# Responsive layout

[UI standards](README.md) · [Screen checklist](verification.md#screen-checklist)

**Q13 · Review in terminal columns and rows.** Test entry at each size and resize an already active view. These are acceptance targets for the redesign.

| Size | Required behaviour |
| --- | --- |
| 40 × 16 | Home remains operable. Keep the wordmark and live status readable, stack lists and scroll to the focused choice. If another view cannot fit, state its minimum size and show a working key to return. |
| 80 × 24 | Complete every core workflow on all five screens, in the command palette and in Settings. Keep the task, focused control and recovery path reachable. |
| 132 × 42 | Give extra space to the task. Preserve visible focus and useful detail. Avoid stretching prose or adding decorative panels. |

**Q14 · Collapse optional panes first.** Reserve space for the task before applying saved sidebar widths. In Learn, collapse Tutor first. If space is still tight, tuck configuration behind a keyboard shortcut. Keep the lesson or output visible. Show the key to reopen each collapsed pane.

Keep preferred widths and explicit visibility choices separate from temporary layout changes. Restore the preferred widths when space returns. Leave manually hidden panes hidden. At each transition, verify that the divider, its shortcuts and the pane agree about visibility.

Test just below and at each changed breakpoint. For Home, include 79/80 columns for the lists and 109/110 for navigation. Use long names, multiple-digit counts and an active job to expose competing width demands.
