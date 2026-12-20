---
name: land-prs
description: Land related GitHub PRs for one OtterFactory workdirectory, including stacked PRs and dependencies across repos, when the user explicitly asks to land or merge the task.
---

# Land a workdirectory

Locate OtterFactory three levels up from this skill's folder. Identify the task from
the current workdirectory or explicit request. Run `./otter status NAME` from the factory.
A request to land includes preparing commits, pushing, opening PRs, fixing conflicts
and CI, and merging. Leave the branches, worktrees, notes and T3 thread in place
for follow-up. Cleanup and archive each require an explicit request.

## Assemble the complete set

- Inspect every managed checkout, its instructions, work in progress and outstanding
  commits. Stage only task changes. Keep notes and artifacts local. Run the repo's checks.
- Verify the Git identity is `justinchoo93` and the fetch and push URLs use
  `git@github-personal:`. Use T3 PR tools only when their repo and personal account
  are confirmed. Otherwise use `GH_TOKEN="$(gh auth token --user justinchoo93)" gh ...`
  per command, checking `gh api user --jq .login` first. Never change the global account.
- The primary branch is `otter/NAME`. Name additional stack heads `otter/NAME--LAYER`.
  Check local and remote branches and all related open PRs. Preflight discovers those
  names for this task. Reconcile any other explicitly related PRs before proceeding.
  Never silently leave out a layer or include another task's PR.
- Commit and push outstanding work. Open missing PRs in dependency order.
  Target main or the preceding layer. Return each checkout to its primary task branch.
  Link every created, pushed or taken-over PR in T3 immediately, including every layer.
- Record cross-repo prerequisites in the existing `dependsOn` object in `workdirectory.json`.
  For example, `{"Client": ["Server:schema"], "Client:ui": ["Server"]}` means the
  Client PR needs Server's schema layer and Client's ui layer needs Server's primary PR.
  The CLI infers same-repo dependencies from PR bases. Identify ambiguous ordering
  before merging. Omit repos with no relevant changes.

## Coordinate merges

1. Bring each head up to date with freshly fetched main and its actual base, working
   from the bottom of each stack. Prefer merging the base into the branch to preserve
   history. Resolve conflicts in context, rerun affected tests, push and relink.
2. Run `./otter preflight NAME`. Every outstanding PR must be ready before the first
   merge. Fix blockers and repeat. A clean PR elsewhere cannot override a blocker.
   When waiting on CI or review, use T3 `watch_pull_request` for affected PRs and
   resume on notification. Do not poll. Stop if a fix requires a user decision.
3. Run preflight again immediately before **each** merge. Only merge the returned
   `next` PR targeting main, using the reported head SHA as the expected head.
   Prefer a merge commit for a stack when supported. With gh use
   `gh pr merge URL --merge --match-head-commit SHA` under the personal account.
   Use the repo's allowed merge method. Never use admin bypass, auto-merge, a bulk
   stack merge or branch deletion. For a repo without strict GitHub checks, compare
   live main to `baseSha` one last time and restart on drift. A local comparison
   cannot prevent a concurrent server-side update.
4. Confirm the merge and its actual SHA on GitHub. Retarget the immediate children
   to main, refresh them against the merged result, rerun validation and return to
   step 2. After squash or rebase, replay only the child's unique changes if needed.
   Keep the landed parent's branch intact. Do not force-push without authorization.
5. Finish when every intended PR is verified merged. Report links, merge order,
   verification and outstanding work. If partially landed, name exactly what landed
   and what remains. Resume from live GitHub state. Never roll back unrelated merges.
