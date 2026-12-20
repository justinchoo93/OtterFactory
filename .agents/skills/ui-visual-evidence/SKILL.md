---
name: ui-visual-evidence
description: Use for visible UI changes or visual verification in an OtterFactory task. Exercise the real local interface with mock data and show phone and desktop evidence for review.
---

# UI visual evidence

Choose the shortest user journey that demonstrates the change. Identify the
starting state, the action, the expected change and what should stay unchanged
(for example, the selected account and time period).
Follow the task's scope and each checkout's run and test instructions.

## Isolate the data before opening the UI

- Run the changed checkout locally. Prefer its existing fixture mode, test
  harness or mock server. Otherwise stub the data boundary before startup or
  navigation. Keep the actual components, styles, routing and event handlers.
  A recreated page or design mock cannot verify the implementation.
- Use deterministic synthetic records, including mock identity and writes.
  Use fresh isolated storage. Disable live integrations and block unexpected
  service requests with no fallback to real accounts, databases or APIs.
  Check the configuration before loading and verify requests during the run.
  If isolation fails, stop capture and report the gap. Never use real data
  even if it could be redacted later.

## Exercise both layouts

Use the browser or simulator allowed by the session and project. For requested
browser work in T3, start with preview_status and follow the preview instructions.
Use the requested sizes or, for responsive web, try 390 × 844 and 1440 × 900
CSS pixels. Verify the actual viewport after resizing. Label emulation accurately.

Use viewport screenshots with enough context to locate the change. For a static
edit, capture the changed view at each size. For an interaction, run this sequence
once per size in an uninterrupted session. Reset the fixture only between runs.

1. Before the action, choose distinctive non-default selections where possible
   so a reset would be visible. Read and record each value from the actual UI.
   Capture the starting view and each selection, including its label and selected
   indicator. Scroll to offscreen controls or open a selector without changing it.
2. Return to the action, perform it once and capture the settled result. Then
   revisit each control the same way and capture its current selection. Keep
   the same page and viewport throughout. Never reload, reseed or reselect to
   reconstruct a missing shot. If interrupted, repeat the complete run.
3. Compare each observed value before and after. Flag any mismatch as a defect.
   If a selection cannot be seen, mark it unverified. Captions, fixture defaults
   and unchanged totals alone cannot prove a selection persisted.

Inspect each capture for clipping, overlap, unexpected horizontal scrolling
and unreachable controls. Check that the result is legible and the interaction
works with the relevant input method. After fixes repeat affected checks.
If a platform is unsupported or blocked, report exactly what remains unverified.

## Show the evidence locally

Save captures under the active task's `artifacts/ui/` outside all repo checkouts.
Use distinct names such as `phone-390x844-open.png` and `desktop-1440x900-open.png`.
Keep fixtures created just for the run and evidence local. Never stage or upload
captures. Stop temporary services you started and restore any temporary overrides.

For each platform and size, pair the action's before and after shots. Beside
or below them, pair the matching before and after views of each offscreen
control from that run. Label each pair with the control and both observed
values so reviewers can check them against the screenshots at readable scale. In T3
when visuals are requested, use html_preview then html_render with a local
comparison page embedding the captures. Link the original files by absolute path.
Include the fixture, steps to reproduce, observed result, and any defects or
limitations. Distinguish mock behavior from live integration coverage.
