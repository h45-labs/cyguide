---
name: CyGuide
description: A graphite workspace with cyan and orchid accents for independent cybersecurity learners.
colors:
  bg-base: "#0c0d10"
  bg-surface: "#16161a"
  bg-elevated: "#1d1d22"
  bg-active: "#292a30"
  bg-hover: "#34353b"
  bg-inset: "#101014"
  border-subtle: "#2b2c32"
  border-default: "#34353b"
  border-focus: "#38bdf8"
  text-primary: "#e2e8f0"
  text-body: "#cbd5e1"
  text-secondary: "#94a3b8"
  accent-primary: "#38bdf8"
  accent-cyan: "#7dd3fc"
  accent-orchid: "#f472b6"
  semantic-green: "#34d399"
  semantic-red: "#f87171"
  semantic-amber: "#f59e0b"
  semantic-gold: "#c5a059"
components:
  selected-row:
    backgroundColor: "{colors.bg-active}"
    textColor: "{colors.text-primary}"
  pane:
    backgroundColor: "{colors.bg-surface}"
    textColor: "{colors.text-body}"
---

## Overview

A learner should be able to glance away from a lesson, return to the terminal and immediately see where the next keystroke will go. Give the current task the most space. Give keyboard focus the clearest edge. Keep supporting information close to what it describes.

Use the compact `›_ CyGuide` signature at the entrance to the application and in Settings. The prompt is orchid, the name is bold and the suffix is muted. Keep the name intact when space runs out. Drop the version first. Inside Learn and Practice, give this space to the current tool or session.

The [implementation standards](docs/developer/ui/README.md) define behaviour and [verification](docs/developer/ui/verification.md) for new and changed controls. The rules below describe the target design.

## Colors

The [Textual stylesheet](cyguide/ui/style.css) implements the roles above. Use a dollar prefix in TCSS. For example, `border: round $border-focus;` gives the keyboard destination a cyan edge. [Rich text helpers](cyguide/ui/presentation.py) handle styled content such as the signature.

| Role | Use |
| --- | --- |
| `bg-base`, `bg-surface`, `bg-inset`, `bg-elevated` | Canvas, working pane, field and raised control |
| `bg-active`, `bg-hover` | Current list row and compact control hover |
| `border-subtle`, `border-default`, `border-focus` | Divider, pane boundary and focused pane |
| `text-primary`, `text-body`, `text-secondary` | Current destination, reading text and metadata |
| `accent-primary`, `accent-cyan` | Keyboard focus and primary actions |
| `accent-orchid` | Signature prompt, footer keys, Home section diamonds, section titles and current-screen pointer |
| `semantic-green`, `semantic-amber`, `semantic-red` | Running or successful, attention needed, failure or destructive action |
| `semantic-gold` | Supporting technical annotations in learning content |

On Home, use bold orchid for Navigation, Application, Explore Tools and Recent Sessions. Keep the existing diamonds in the same colour. Use muted slate (`text-secondary`) for numeric section counts, including zero. Keep the overview counts and row metadata unchanged. The orchid `▸` marks Home while the graphite highlight follows keyboard selection. Preserve the colour of mode labels and status messages, including unavailable counts. Keep orchid off backgrounds, borders and tool output.

Pair status symbols and colours with readable text. Keep text contrast at least 4.5 to 1 and focus edges at least 3 to 1 against their surfaces. Preserve the meaning of tool output, ANSI streams and syntax highlighting.

## Typography

Use the terminal’s own monospace font. A title earns weight through its position and bold text. Keep names in their original case and short section labels in capitals. Show shortcuts as the actual keys. Render bracketed hints literally. Right-align counts and relative times so they stay easy to compare.

## Layout

Measure in terminal cells. Use one column between an edge and its contents, one row per list entry and one blank row between groups of controls. Keep a control beside the data it changes. Put secondary actions in the footer or command palette when space is tight.

| Review size | Acceptance target |
| --- | --- |
| 40 × 16 | Home keeps the signature, launch actions and running indicator available. Stack the lists and scroll to focus. |
| 80 × 24 | Complete all core workflows on the five screens, in Settings and in the command palette. Collapse Tutor before configuration in Learn. |
| 132 × 42 | Use the extra width for useful detail. Preserve one clear keyboard destination across panes. |

Home shows its sidebar from 110 columns and keeps 80 columns for content. Respect the saved width when the terminal grows again. Follow the [collapse and restoration rules](docs/developer/ui/responsive.md) when a pane competes with the main task.

## Elevation & Depth

Use a change in surface tone or a single quiet divider to group related information. Outline the focused pane and dialogs. Keep inactive sections quiet. Avoid drawing a separate box around each label or read-only value.

## Shapes

A rounded terminal border occupies rectangular cells. Keep outlined button backgrounds and focus tints transparent so the fill cannot protrude beyond the glyphs. A one-row action can use a solid background. Keep the same dimensions on hover, focus and press.

## Components

- **Home** gives the next action priority. Offer Learn on first launch and Resume when a real destination exists. Keep counts secondary in one unboxed line.
- **Catalogue and Learn** put the selected tool and actual lesson content first. When no recipe exists, describe what the learner can still do.
- **Practice and Power** keep the session, command input and live output visible. Place diagnostics near the affected tool.
- **Lists** retain each pane’s cursor. Highlight only the focused selection in graphite. Use arrow keys for spatial movement and Tab as an alternative.
- **Actions** use a quiet outline at rest, a brighter outline on hover and an underline on keyboard focus. Give at most one action primary emphasis. Separate destructive actions and keep their warning colour.
- **Settings and the command palette** name the current context and show the exit key. Distinguish a configured preference from a service that is actually available.

## Do's and Don'ts

Check the real application with empty and populated local data. Follow a keyboard path through a resize and back. Verify that focus remains visible, hover leaves the layout still and long names preserve the adjacent status. Avoid fictional progress, unavailable actions and decorative telemetry.

Run `.venv/bin/pytest tests/unit/ui/test_design.py tests/integration/test_startup.py` when changing the palette or signature. The checks cover the declared palette, the Rich wordmark and real Home interactions. Inspect screen-specific styles separately.
