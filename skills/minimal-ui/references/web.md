# Frontend patterns and checks

Inspect what the existing components render in the browser. Reuse accessible components that already support the task. When browser support is uncertain, keep a usable base layout and add enhancements with CSS or feature detection. Test the base path by disabling the enhancement.

## Fit the content

- Start with normal document flow. Use wrapping flex layouts for a row of actions and grid for alignment across rows. Keep reading and keyboard order meaningful as columns collapse. Avoid duplicating interactive markup for different widths.
- Use media queries for page layout and user preferences. Use a container query when a component can appear in spaces of different widths on the same page. Choose the threshold where the actual content can share a row comfortably.
- Use logical properties for spacing and sizing, relative units for type, and unitless line heights. Let labels wrap. For long identifiers, allow breaks with `overflow-wrap: anywhere`. Preserve access to the full value.
- Map theme tokens to CSS custom properties. Match `color-scheme` to the active theme so native fields and scrollbars fit. Honor an explicit theme choice before using `prefers-color-scheme`.

For example, a timer can stack its name, time, and action in a sidebar and align them in a wide pane. Give the surrounding pane the available width and query it from the timer. The same controls stay mounted when the pane resizes.

```css
.timer-pane {
  container-type: inline-size;
}

.timer {
  display: grid;
  gap: var(--space, 0.75rem);
  align-items: center;
  overflow-wrap: anywhere;
}

.timer-time {
  font-variant-numeric: tabular-nums;
}

@container (min-width: 26rem) {
  .timer {
    grid-template-columns: minmax(0, 1fr) auto fit-content(40%);
  }
}
```

## Choose the interaction

| User intent | Starting point | Behavior to preserve |
| --- | --- | --- |
| Visit a destination | An anchor with an `href` | Open in a new tab, copy the URL, and return with Back. |
| Change the current state | A button with an explicit `type` | Support keyboard activation and give icon buttons an accessible name. |
| Inspect optional information inline | `<details>` with a descriptive `<summary>` | Keep the primary decision and its consequences visible when collapsed. |
| Open a temporary panel while using the page | A button with `popovertarget` and a matching `popover="auto"` panel | Allow Escape and outside dismissal. Keep the rest of the page operable. |
| Resolve a decision before continuing | A labeled `<dialog>` opened with `showModal()` | Place focus inside, offer a visible cancel action, and restore focus to the trigger or a logical successor. |
| Compare records | A table with associated headers and a descriptive caption | Preserve row and column relationships. Where necessary, keep horizontal scrolling local to a keyboard-accessible table region. |

For custom interactions, check the accessible name, role, state, and keyboard behavior. A popover controls visibility and dismissal. Adding a menu role also requires menu keyboard navigation. Keep ordinary site navigation as links.

## Help users complete forms

- Use a real form with a submit button. Handle submission at the form so pressing Enter and using the button follow the same path. Give other buttons `type="button"`.
- Pair fields with visible labels. Group related choices with `fieldset` and `legend`. Choose the appropriate input type, `autocomplete` token, and `inputmode` where useful. Keep identifiers with leading zeros as text.
- Express constraints in HTML. Show corrective messages after interaction or attempted submission. Use `:user-invalid` for visual feedback where supported. For custom errors, set `aria-invalid="true"` and associate the message using `aria-describedby`. Clear the error state and its reference on correction, preserving any hints.
- On failed submission, guide focus to the first invalid field or a linked error summary. Keep server errors actionable and retain valid edits. Verify that a retry submits once.

## Keep updates stable and responsive

- Reserve media space with intrinsic dimensions. Give informative images useful alternative text and decorative images `alt=""`. Use `srcset` and `sizes` for width-based image variants. Load the main visible image promptly and defer offscreen images with `loading="lazy"`.
- Show feedback as soon as an action starts. Defer expensive secondary work and ignore stale responses when filters change quickly. Keep controls in place while results load.
- Announce meaningful asynchronous changes through an existing `role="status"` region without moving focus. For the timer, announce completion once. Keep the ticking value outside the live region.

## Verify the changed flow

Use these focused WCAG 2.2 AA checks alongside the project's requirements. A passing sample cannot establish conformance for the whole product.

- **Reflow and resize.** Check a vertically scrolling page at 320 CSS pixels wide and separately with text enlarged to 200%. Keep content and actions available. Limit two-dimensional scrolling to content that needs it, such as a map.
- **Contrast.** Check normal text at 4.5:1 and large text at 3:1. Check visual cues needed to identify active controls and their states at 3:1 against adjacent colors. Inspect focus and selection in forced colors, where shadows may disappear.
- **Input.** Aim for pointer targets of at least 24 × 24 CSS pixels and larger touch areas where practical. Check applicable spacing or other exceptions for smaller targets. Offer a single-pointer alternative to dragging.
- **Focus.** Traverse forward and backward by keyboard. Check visible `:focus-visible` styles, sticky bars, modal focus containment, Escape, and focus after dismissal. Verify that important actions work without hover.
- **Preferences and delays.** With `prefers-reduced-motion: reduce`, remove nonessential motion and keep state changes clear. Simulate a slow load and a failed request locally. Check for layout shifts, missed input, and lost work. Use local inspection tools without adding tracking or sending measurements.
