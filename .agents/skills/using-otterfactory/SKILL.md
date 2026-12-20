---
name: using-otterfactory
description: Manage OtterFactory workdirectories and their T3 threads on explicit request. Use for starting, adding repos, inspecting, archiving, restoring or deleting a named task in this factory.
---

# Using OtterFactory

Run `./otter` in the main factory checkout. From its copy of this skill, go up
three directories. Inside a task, find the task root containing `workdirectory.json`.
The main factory is `../..` from that root or `../../..` from a repo root inside it.
Use only when the user requests this workflow. Leave ordinary coding tasks alone.

## Start a task

1. Choose a short kebab-case name from the request and identify the sibling repos needed.
   Run `./otter create NAME REPO [REPO ...]`. Each checkout starts at a newly fetched
   `origin/main`. A failed fetch needs a fix before proceeding. Never fall back to local main.
2. Read the JSON result. Its `project` object is the input to `t3_project_create`.
   Look up the exact `workspaceRoot` in `t3_project_list` first, paging as needed.
   Reuse a match and update its `trackedFolders` if necessary. Keep unrelated folders.
   The workdirectory itself is the T3 project root. Each tracked folder is already
   a linked worktree. Keep auto-pull off for these task checkouts.
3. The user's request to start an OtterFactory workdirectory includes a new T3 thread.
   Leave the coordinator where it is. Use `t3_thread_launch` for that project with
   `workspaceStrategy: { "type": "root" }`, a descriptive title, and a first message
   carrying the original task, relevant decisions, absolute workspace path and repo names.
   Tell the thread to read its AGENTS.md and work in those checkouts. Do not create
   another worktree or delegate the task. Follow with `t3_thread_read` and return the
   exact thread link. Reuse the same clientRequestId when retrying a lost launch response.
   If T3 is unavailable, report the saved path and unfinished thread setup.
4. Use shared `notes.md` and `artifacts/` as useful. No required planning or review phases.

## Try a draft skill on a feature

1. When asked to start a factory improvement from a feature thread, run
   `./otter list` in the main factory. Choose an unused kebab-case task name
   for `IMPROVEMENT` and run `./otter create IMPROVEMENT OtterFactory`.
   Follow the T3 steps above to launch a separate worker. Ask it to return
   the draft's skill folder name (`SKILL_NAME`), which may differ from `IMPROVEMENT`.
2. In the original thread, start at the feature task root (`.workdirectories/FEATURE/`).
   Explicitly read `../IMPROVEMENT/OtterFactory/.agents/skills/SKILL_NAME/SKILL.md`
   using the improvement task name and skill folder. Apply the unmerged draft
   only to `FEATURE` without installing it or changing shared defaults.
   Keep trial evidence local in the feature task's `artifacts/` folder.
3. Land only the named tasks the user requests. They can ask for `FEATURE`,
   `IMPROVEMENT`, or both in one request.

## Existing tasks

- `./otter list` and `./otter status NAME` locate the active or archived folder.
- `./otter add NAME REPO [REPO ...]` fetches latest main for each addition.
  Update the matching T3 project's tracked folders with the new checkouts.
- For landing, use [land-prs](../land-prs/SKILL.md). Landing leaves the task open.
- For explicit cleanup, follow [workdirectory-cleanup](../workdirectory-cleanup/SKILL.md)
  to identify the task thread before archiving and settle it afterward.
- On explicit archive or as part of cleanup, stop writers, including active builds.
  Run `./otter archive NAME`.
  It removes clean and dirty worktrees, preserving the branches, staged and working files,
  ignored files, notes and artifacts locally. Archive the matching T3 project with
  `t3_project_update` after success. Retain the thread history.
- `./otter restore NAME` recovers the saved state. Unarchive the same project and refresh
  tracked folders. Resume the existing thread unless the user asks for a new one.
- Only on explicit deletion, run `./otter delete NAME` from outside the task.
  This permanently removes the local workspace, snapshots and primary local task branches.
  Archive its T3 project. Leave T3 history, extra stack branches and remote resources
  alone unless their removal was separately requested.
