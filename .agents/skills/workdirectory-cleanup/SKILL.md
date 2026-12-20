---
name: workdirectory-cleanup
description: Use when asked to clean up an OtterFactory workdirectory. Archive the task and its T3 project, then settle its task thread. Skip for landing or archive alone.
---

# Workdirectory cleanup

An explicit cleanup request authorizes both steps. Before changing anything,
run `./otter status NAME` from the main factory checkout. Match its
`project.workspaceRoot` exactly in `t3_project_list`. List that project's
threads with `t3_thread_list` using `projectId`. Page both lists as needed.
Use `t3_thread_read` to verify the task thread's project and original assignment
(`afterPosition: -1`). Save its `threadId` and link. If the task, project or
thread is unclear, ask before archiving. Never assume the current or newest
thread is the task thread.

1. **Archive.** Follow [the existing archive workflow](../using-otterfactory/SKILL.md#existing-tasks).
   Stop writers, run `./otter archive NAME`, then use `t3_project_update` with
   the matched `projectId` and `archived: true`. Preserve branches and history.
   If either archive fails, report what succeeded and stop before settling.
2. **Settle.** Call `t3_thread_organize` with the saved `threadId` and
   `action: "settle"` unless already settled. Leave the coordinator and all
   other threads alone. Report the archive result and settlement status using
   the exact thread link. Settlement of the current thread takes effect at turn end.
