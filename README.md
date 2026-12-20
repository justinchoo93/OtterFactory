# OtterFactory

A workdirectory gives a T3 task its own thread, a Git worktree per repo, and one
place for notes and artifacts. A coordinating thread can start another task while
the first one runs. The agent can later land a set of related pull requests together.

## In T3

Ask the agent to **start a workdirectory for onboarding in Server and Client**.
The [workspace skill](.agents/skills/using-otterfactory/SKILL.md) creates the
checkouts, registers their parent as a T3 project, and opens the task in a new
thread. The original thread stays available. No particular planning process is required.

Ask to **land this workdirectory** to prepare, publish and merge its PRs. The
[landing skill](.agents/skills/land-prs/SKILL.md) checks all repos first and
rechecks the remaining PRs after each merge. The task stays open for follow-up.

Ask to **clean up this workdirectory** to [archive the task and its T3 project,
then settle its thread](.agents/skills/workdirectory-cleanup/SKILL.md).
Ask to **archive** it alone to leave the thread's status unchanged. Deletion
requires a separate request.

For visible UI changes, task instructions point workers to the
[visual evidence skill](.agents/skills/ui-visual-evidence/SKILL.md). It walks through
the real interface on phone and desktop with mock data only. Captures stay in the
task's local `artifacts/ui/` folder.

These skills live in this checkout. To use them from a parent workspace, reference
their paths in that workspace's AGENTS.md. No global skill installation is required.

### Try a skill before it merges

Ask the feature worker to start a separate OtterFactory workdirectory and worker
for the improvement. Then ask it to [try the draft](.agents/skills/using-otterfactory/SKILL.md#try-a-draft-skill-on-a-feature)
on the original feature only. Evidence stays local and shared defaults stay unchanged.
You can request landing for either task by name or name both together.

## Local commands

Put OtterFactory beside the primary checkouts. Use Python 3.9+, Git, tar and
GitHub CLI on macOS or Linux. This personal setup uses the SSH alias
`github-personal` and the GitHub CLI account `justinchoo93`. The agent handles
T3 and remote mutations. The CLI prints JSON and works without a running service.

```sh
./otter create onboarding Server Client
./otter add onboarding Docs
./otter list
./otter status onboarding
./otter preflight onboarding
```

Each new checkout starts at the SHA freshly fetched from its own `origin/main`.
An unavailable main aborts creation. Local main and its uncommitted changes stay put.

```text
.workdirectories/onboarding/
  workdirectory.json
  AGENTS.md
  notes.md
  artifacts/
  Server/
  Client/
  Docs/
```

The whole folder is ignored by Git. Keep workspace files local. Commits in the
linked checkouts belong to their respective repos.

## Landing order

The default head in each repo is `otter/onboarding`. Name extra layers
`otter/onboarding--schema`, for example, and target the preceding branch.
Preflight infers that stack from the PR bases. Express cross-repo dependencies
in the manifest's `dependsOn` field. To wait for Server's schema layer before Client,
use `"dependsOn": {"Client": ["Server:schema"]}`.

Preflight reports blockers, the merge order and the next eligible PR. It exits
nonzero if the set is blocked. It checks local and remote heads, GitHub mergeability,
checks and ancestry against both the PR base and current main. Merges across repos
are sequential. A later failure can leave earlier PRs merged.

For GitHub enforcement, configure a strict required check on main with no bypass.
Use a check that runs on every PR to main, such as this repo's **OtterFactory tests**.
For repos without a suitable check, [current-main.yml](github/current-main.yml) can
be placed under `.github/workflows/` and paired with [this ruleset](github/strict-main.json).
Install the workflow before requiring the check. A local preflight alone cannot
block GitHub's merge button or close the race with a concurrent update to main.

## Archive and restore

Stop writers before running `./otter archive onboarding`. It keeps notes, artifacts,
branches and metadata in place, and removes the checkouts. Dirty checkouts get
a compressed local filesystem snapshot and a binary patch for the staged changes.
This includes untracked and ignored files, which can be sensitive or large.
The snapshots are local and unencrypted. Leave the saved branches at their archived tips.

`./otter restore onboarding` rebuilds the worktrees at the saved commits, preserving
the distinction between staged and unstaged changes. It removes snapshots after success.

`./otter delete onboarding` permanently removes the local task, including dirty
work, archived data and primary task branches. Extra stack branches, remote branches,
PRs and T3 history remain.

## Tests

Run `python3 -m unittest discover -s tests -v`. The tests create temporary Git
origins and checkouts. No GitHub account or network is needed.
