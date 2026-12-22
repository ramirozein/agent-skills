---
name: minimal-ui
description: Design, implement, or review minimalist interfaces for desktop, mobile, tablet, web, and smartwatch. Use when simplifying a screen, adapting a flow to another device, or aligning visual hierarchy, components, and interaction states across platforms.
license: MIT
metadata:
  version: "1.0.0"
---

# Minimal UI

Make the current task, its status, and the next action recognizable wherever the product appears. Preserve those cues as available space, input methods, and viewing time change.

## Start with the product

- Identify the user's goal, the information needed to decide, and the result that confirms success. Design only for the requested surfaces. For a review, explain problems and recommend changes without editing the product.
- Inspect existing screens, components, tokens, terminology, and platform conventions. Pick the closest successful screen as a reference. If starting from scratch, establish the most common task in its most constrained relevant layout first.
- Carry the same example data through each variant. Decide what must remain visible, what can move into details, and what can be omitted. Keep costs, consequences, and recovery options visible at the point of decision.

## Establish a shared visual language

Use the product's design system first. For a new design, use these defaults as a starting point. Define roles once and map them to each platform's theme and native units.

| Role | Shared decision | Adaptation |
| --- | --- | --- |
| Hierarchy | Lead with the current object or result. Give one action visual priority when a decision is needed. | Adjust placement and density. Keep the action's verb, meaning, and prominence. |
| Type | Use a readable family with distinct title, body, and supporting styles. Use tabular figures for changing counters. | Map to scalable text styles. Allow wrapping and reflow before reducing type size. |
| Spacing | Use a small scale such as 4, 8, 12, 16, 24, 32 logical units. Keep related elements closer than separate groups. | Vary gutters and columns with space. Preserve grouping and alignment. |
| Color | Use neutral surfaces, high-contrast text, and a restrained accent for actions and selection. Give warnings and errors distinct roles. | Resolve roles per theme. Pair status colors with labels or recognizable symbols. |
| Controls | Reuse button priorities, field labels, icon meanings, and feedback patterns. | Prefer familiar native controls, focus behavior, and hit areas for each input method. |

For an unbranded light theme, start with white canvas, `#F5F6F7` surfaces, `#171A20` text, `#535B66` secondary text, and `#315981` accent with white text. Use the system sans serif, regular body text, medium labels, and a single corner style for related controls. Keep these choices in shared tokens or the design specification so later screens can reuse them.

Group content with alignment and space first. Use a divider for ambiguous boundaries and a card for an independently actionable object. Remove redundant headings, decorative containers, and competing accents. Keep useful density in tools where people compare many items.

## Adapt the composition

Choose the layout from the actual window or container and supported inputs. Combine the relevant guidance for overlapping contexts, such as a browser on a tablet.

| Context | Composition and interaction |
| --- | --- |
| Desktop | Bound reading and form widths. Use extra space for comparison or a list beside its detail. Support resizing, keyboard traversal, visible focus, and pointer actions. |
| Mobile | Put the current task and its frequent action within easy reach. Stack details, respect safe areas, and keep the active field and submit action reachable with the keyboard open. |
| Tablet | Switch between a single view and coordinated panes when both have room. Preserve selection and drafts through rotation and split-screen resizing. Support touch alongside available pointer, stylus, or keyboard input. |
| Web | Reflow at content-driven breakpoints. Preserve deep links, history, focus, and zoom. Use semantic controls and make hover actions available by keyboard and touch. |
| Smartwatch | Lead with a glanceable value or short status and one quick action. Keep critical content inside the usable shape, including round screens. Use native scrolling or crown input where available. Move lengthy setup to a companion only when one exists. |

When space runs out, remove decoration, move secondary information into details, then change the layout. Preserve legibility, target size, and the user's place. A resize should never reset the task.

## Keep behavior consistent

- Use the same names, units, state transitions, and outcomes for equivalent actions. Share the underlying state and validation where possible. Let each layout present that state with appropriate controls.
- Show relevant empty, loading, active, disabled, success, and error states. Explain blocked actions, preserve input on failure, and make retry safe. Distinguish pending changes from confirmed results.
- Provide accessible names, logical reading order, visible focus, and alternatives to precise gestures. Check contrast in each theme, support larger text, and respect reduced motion. Keep essential feedback available without animation, sound, or vibration.

### Example — a running timer

Keep the timer name, remaining time, and **Pause** action recognizable everywhere. After pausing, freeze the value, show **Paused**, and offer **Resume** in the same place.

On desktop or a wide tablet, put the selected timer beside the timer list. On a phone or narrow tablet, show its detail with a clear path back. On the web, keep the selected timer addressable as the window changes. On a watch, center the time and action inside the visible shape and leave history out of the glance view.

## Check the result

1. Compare the same task and state across the requested layouts. Can the user identify the same object, status, and next action without relearning labels or icons?
2. Try the smallest supported space, long localized labels, larger text, and the available input methods. Check for clipping, hidden actions, lost focus, and accidental activation.
3. Follow the primary flow through completion and a recoverable failure where applicable. Verify that changing layout preserves progress and avoids duplicate actions.
4. For implementations, run the project's relevant checks and inspect the rendered result when possible. Report what was verified, which adaptations were intentional, and any untested contexts. Distinguish design review, simulation, and physical-device testing.
