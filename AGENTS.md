# OtterFactory

OtterFactory is opt-in. Use the local skills for explicit workdirectory and landing requests.
Ordinary work has no prescribed process. Follow the personal workspace instructions in
`../AGENTS.md` when present and the instructions inside each checkout.

- [using-otterfactory](.agents/skills/using-otterfactory/SKILL.md) manages tasks and T3 threads.
- [workdirectory-cleanup](.agents/skills/workdirectory-cleanup/SKILL.md) archives a task and settles its T3 thread on explicit cleanup requests.
- For visible UI changes in a factory task, use
  [ui-visual-evidence](.agents/skills/ui-visual-evidence/SKILL.md) to show phone and
  desktop results locally with mock data only.
- [land-prs](.agents/skills/land-prs/SKILL.md) coordinates GitHub PRs for one task.

Run `./otter` from this checkout. Keep everything under `.workdirectories/` local, including
archives, notes and artifacts. Never stage those files in this repository. Only commit a
task's code from its corresponding Git worktree.

For changes to OtterFactory run `python3 -m unittest discover -s tests -v` here.
The suite uses temporary local repositories and simulated GitHub results.
