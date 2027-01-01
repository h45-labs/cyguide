---
name: CyGuide
description: A neutral charcoal and cyan terminal workspace for independent cybersecurity learners.
colors:
  bg-base: "#0b0b0e"
  bg-surface: "#131317"
  bg-elevated: "#1a1a20"
  bg-active: "#24242b"
  bg-hover: "#303038"
  bg-inset: "#0f0f13"
  border-subtle: "#222229"
  border-default: "#303038"
  border-focus: "#38bdf8"
  text-primary: "#ececf0"
  text-body: "#c8c9d0"
  text-secondary: "#8e929d"
  accent-primary: "#38bdf8"
  accent-cyan: "#7dd3fc"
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

Use the compact `›_ CyGuide` signature in the wide Home sidebar header, in the main header when the sidebar collapses, and in Settings. The prompt is cyan, the name is bold and the suffix is muted. Keep the name intact when space runs out. Drop the version first. Inside Learn and Practice, give this space to the current tool or session. On wide Home screens (`>= 80` columns), pair the hero copy with a compact two-line cyan ASCII emblem; hide the emblem below 80 columns so launch actions never wrap.

The [implementation standards](docs/developer/ui/README.md) define behaviour and [verification](docs/developer/ui/verification.md) for new and changed controls. The rules below describe the target design.

## Colors

The [Textual stylesheets](cyguide/ui/styles/) implement the roles above: [base.tcss](cyguide/ui/styles/base.tcss) holds the palette tokens and shared primitives, while per-screen `.tcss` files hold layout and screen rules. Use a dollar prefix in TCSS. For example, `border: round $border-focus;` gives the keyboard destination a cyan edge. [Rich text helpers](cyguide/ui/presentation.py) handle styled content such as the signature.

| Role | Use |
| --- | --- |
| `bg-base`, `bg-surface`, `bg-inset`, `bg-elevated` | Canvas, working pane, field and raised control |
| `bg-active`, `bg-hover` | Current list row and compact control hover |
| `border-subtle`, `border-default`, `border-focus` | Divider, pane boundary and focused pane |
| `text-primary`, `text-body`, `text-secondary` | Current destination, reading text and metadata |
| `accent-primary` | Keyboard focus edges and active controls |
| `accent-cyan` | Signature prompt, footer keys, primary action labels, Home pointer and section counts |
| `semantic-green`, `semantic-amber`, `semantic-red` | Running or successful, attention needed, failure or destructive action |
| `semantic-gold` | Supporting technical annotations in learning content |

On Home, use bold neutral muted zinc for Navigation, Application, Explore Tools and Recent Sessions without decorative diamond glyphs. Use cyan for numeric section counts (including zero) and active indicators, and keep row metadata muted. The cyan `▸` marks Home while the neutral active row follows keyboard selection. Preserve the colour of mode labels and status messages, including unavailable counts.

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

For new screens and panels, reuse the shared left-rail primitives in [cyguide/ui/styles/base.tcss](cyguide/ui/styles/base.tcss) (`.surface-pane`, `.surface-pane-accent`, `.screen-header`, `.sidebar-pane`, `.search-well`) and their widget wrappers in [cyguide/ui/widgets/panes.py](cyguide/ui/widgets/panes.py) (`ScreenHeader`, `SidebarBrand`, `SearchWell`, `PaneHeader`, `DashboardRow`, `PaneStatusItem`, `PaneEmptyState`) instead of per-screen border overrides.

## Shapes

A rounded terminal border occupies rectangular cells. Keep outlined button backgrounds and focus tints transparent so the fill cannot protrude beyond the glyphs. One-row actions (`action-compact`) use solid surfaces without outer borders: fill the single primary action in cyan with dark text, and keep secondary actions on `$bg-elevated`. Keep the same dimensions on hover, focus and press.

## Components

- **Home** gives the next action priority. Offer Learn on first launch and Resume when a real destination exists. Keep counts secondary in one unboxed line.
- **Learn and Courses** share [CatalogueScreen](cyguide/ui/screens/catalogue.py) and the [CataloguePreview](cyguide/ui/widgets/panes.py) height budget. Keep search and grouped choices in the sidebar, with the selected row highlighted while searching. Show a brief summary, numbered recipes or a syllabus and one primary action in the preview. Show a green ✓ beside a tool or course only when it has at least one recipe or lesson and all are complete. Keep partial counts in the preview. Reserve full articles for the lesson.
- **Learning Mode** puts the selected tool and lesson content first. Keep the selected reading in view when the panes resize. When no recipe exists, show the shortcut to Theory. Keep the Tutor model label separate from the AI preference.
- **Tutor** keeps the conversation above a multiline prompt. Distinguish learner messages from replies with a label and a change in surface tone. Keep model details below the draft and preserve the lesson and draft while expanding or restoring the pane.
- **Practice and Power** keep the session, command input and live output visible. Place diagnostics near the affected tool. In Practice, group active jobs and closed tabs together. Show the entity total once beside Discovered Entities and align category counts along the right edge. Keep pane focus visible without changing the layout.
- **Lists** retain each pane’s cursor. Highlight only the focused selection in graphite. Use arrow keys for spatial movement and Tab as an alternative.
- **Actions** use a quiet outline at rest, a brighter outline on hover and an underline on keyboard focus. Give at most one action primary emphasis. Separate destructive actions and keep their warning colour.
- **Settings and the command palette** name the current context and show the exit key. Distinguish a configured preference from a service that is actually available.

## Do's and Don'ts

Check the real application with empty and populated local data. Follow a keyboard path through a resize and back. Verify that focus remains visible, hover leaves the layout still and long names preserve the adjacent status. Avoid fictional progress, unavailable actions and decorative telemetry.

Run `.venv/bin/pytest tests/unit/ui/test_design.py tests/integration/test_startup.py` when changing the palette or signature. The checks cover the declared palette, the Rich wordmark and real Home interactions. Inspect screen-specific styles separately.
