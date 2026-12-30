# Keyboard and focus

[UI standards](README.md) · [Accessible controls](accessibility.md)

## Movement

**Q10 · Follow the layout.** Up and Down move between rows. Left and Right move between adjacent panes or actions and stop at the outer edges. Stacked panes follow vertical order. The navigation sidebar wraps vertically and skips headings and spacers. Tab and Shift+Tab visit actionable controls in reading order and reverse order. Enter activates the current choice.

On Home, the cyan `▸` stays beside the current screen. The active neutral row follows the keyboard selection and clears when focus leaves the sidebar. Keep navigation labels near-white.

Let text fields, editors and interactive terminals handle their editing keys. Keep a discoverable keyboard route out of the control. Pointer hover never moves keyboard focus. Footer keys use cyan for their shortcut text. Keep the focused control identifiable by its cyan edge even when shortcuts are visible.

## Back and cancel

**Q11 · Escape handles one level.** The topmost context consumes the key. Close a popup or cancel an edit first. Dismiss a dialog to its opener. Once the view owns Escape, follow these paths, one step per press.

| Starting point | First destination | Next destination |
| --- | --- | --- |
| Learning Mode | Learn catalogue | Home |
| Power Mode | Practice dashboard | Home |

Escape on Home does nothing. Leaving a view keeps jobs running. Stopping a job requires an explicit action. Reopening a destination must never replay a command.

## Return and refresh

**Q12 · Restore the learner’s place.** On a fresh launch, focus Resume when valid, otherwise Learn. On return, restore the previous control, each pane’s selection and scroll position. Track stable identities such as session IDs so reordering preserves the intended destination.

If the item disappeared, choose its nearest valid neighbour, then the nearest visible action when the list is empty. Keep focus on screen after resizing. If a focused pane collapses, move to a visible control for the task. Background updates may change status without moving the cursor or stealing typing focus.
