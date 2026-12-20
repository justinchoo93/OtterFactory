# OtterFactory

OtterFactory is opt-in. Use the local skills for explicit workdirectory and landing requests.
Ordinary work has no prescribed process. Follow the personal workspace instructions in
`../AGENTS.md` when present and the instructions inside each checkout.

- [using-otterfactory](.agents/skills/using-otterfactory/SKILL.md) manages tasks and T3 threads.
- [land-prs](.agents/skills/land-prs/SKILL.md) coordinates GitHub PRs for one task.

Run `./otter` from this checkout. Keep everything under `.workdirectories/` local, including
archives, notes and artifacts. Never stage those files in this repository. Only commit a
task's code from its corresponding Git worktree.

For changes to OtterFactory run `python3 -m unittest discover -s tests -v` here.
The suite uses temporary local repositories and simulated GitHub results.
