---
name: windows-background
description: Use for Windows application tasks while the user keeps working. Confirm the authorized window, interaction scope, takeover conditions, recording and final state. For a browser page use the browser workflow.
---

# Windows desktop

## Target and scope

1. Identify the application, process, window, allowed changes, evidence and checkpoints. Keep inspection requests read-only. Respect the requested method and application permissions.
2. Match the window by content and owner. Stop on ambiguity, a locked desktop, a minimized or hung window, or an unexpected dialog.
3. Operate the window where it is. The user's pointer, keyboard and focus stay theirs. Prefer named controls to points when they are listed.
4. A delegated task sends pictures of the window to the chosen model's service. Confirm that the user accepts this service for this content. For a recording, check the selected region and first frame before acting.

## With or without pictures

Work from named controls and their text when the steps are known. The first time, take a picture only when names cannot settle a question. After a first success, record the steps where the task's own instructions live.

## Execution and Takeover

Give the goal, limits, decision criteria and time limit together, then wait for the single final report. See [the selection example](examples/sandbox.md) for an intermediate check. Stop when the user takes the window, on uncertainty or at a required checkpoint.

Some programs refuse background input for shortcuts, dragging or drawn surfaces. Report what is missing. Never fall back to the user's pointer or keyboard. Inspect after an uncertain action and never repeat an uncertain submission.

## Verification

Check the actual window and saved result independently of the action report. Release the target and confirm that control has ended. Review any requested recording for coverage and report gaps.
