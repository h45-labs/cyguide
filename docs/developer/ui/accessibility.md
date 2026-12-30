# Accessibility

[UI standards](README.md) · [Keyboard paths](interactions.md)

**Q15 · Make every essential action and status usable with a keyboard, ordinary terminal fonts and colour-independent cues.**

- Complete the task without a pointer. Provide keyboard equivalents for drag controls. Keep essential hints visible or reachable through Help. A tooltip alone cannot explain a blocked action.
- Pair status symbols with words such as Running, Missing or Failed. Offer readable text or ASCII alternatives when a glyph needs a special font. Preserve meaning when colours disappear.
- Read the footer and section titles without colour. Key labels and heading words must still identify each action and group. Keep status words and symbols distinct from decorative diamonds.
- Check the actual foreground and background pairs against the [contrast thresholds](../../../DESIGN.md#colors), including selection, focus, errors and recovery text.
- Keep focus visible while scrolling, resizing and returning from dialogs. A hidden control must leave the focus order. Preserve typed text on validation errors.
- Respect the animation preference. With animation disabled, completion, progress and errors still need visible feedback. Avoid flashing and motion that delays input.

For review, repeat the affected journey with animations disabled and inspect a plain-text rendering. Check that the learner can identify the mode, current choice, status and next key. Inspect the styled rendering separately for focus and contrast.
