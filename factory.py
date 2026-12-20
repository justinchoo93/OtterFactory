"""Managed Git worktrees under the OtterFactory checkout, one folder per task."""

import json
import os
import re
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
STORE = ROOT / ".workdirectories"
MANIFEST = "workdirectory.json"
ACCOUNT = "justinchoo93"


def ensure_store():
    if STORE.is_symlink():
        raise ValueError(f"Refusing a redirected storage folder: {STORE}")
    STORE.mkdir(mode=0o700, exist_ok=True)


def git(path, *args, binary=False, data=None):
    result = subprocess.run(
        ["git", "-C", path, *args],
        input=data,
        capture_output=True,
        check=False,
    )
    if result.returncode:
        raise RuntimeError(
            result.stderr.decode(errors="replace").strip() or f"{path.name}: git {args[0]} failed"
        )
    return result.stdout if binary else result.stdout.decode().strip()


def source(repo):
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", repo):
        raise ValueError(f"Expected a sibling repository name, got {repo!r}")
    path = ROOT.parent / repo
    if path.is_symlink() or not (path / ".git").is_dir():
        raise ValueError(f"{path} is not a primary Git checkout")
    if Path(git(path, "rev-parse", "--show-toplevel")).resolve() != path:
        raise ValueError(f"Unexpected checkout root for {repo}")
    return path


def origin(path):
    url = git(path, "remote", "get-url", "origin")
    match = re.fullmatch(r"git@github-personal:([\w.-]+/[\w.-]+?)\.git", url)
    if match:
        return match.group(1)
    if Path(url).is_absolute():  # Local bare origins for offline development.
        return url
    raise ValueError(f"{path.name}: expected a github-personal SSH origin")


def fetch(path, branch):
    git(path, "check-ref-format", f"refs/heads/{branch}")
    ref = f"refs/remotes/origin/{branch}"
    git(path, "fetch", "--no-tags", "origin", f"+refs/heads/{branch}:{ref}")
    return git(path, "rev-parse", "--verify", f"{ref}^{{commit}}")


def list_tasks():
    tasks = []
    for manifest in sorted(STORE.glob(f"*/{MANIFEST}")):
        task = Task(manifest.parent.name)
        tasks.append({"name": task.name, "state": task.state, "repos": list(task.repos)})
    return {"workdirectories": tasks}


def dirty(tree):
    return bool(
        git(tree, "status", "--porcelain", "--ignored", "--untracked-files=normal", binary=True)
    )


class Task:
    def __init__(self, name, create=False):
        if not re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", name):
            raise ValueError("Use a lowercase task slug, e.g. household-planning")
        self.name = name
        self.branch = f"otter/{name}"
        self.path = STORE / name
        self.file = self.path / MANIFEST
        self.snapshot = self.path / ".archive"
        if any(p.is_symlink() for p in (self.path, self.file, self.snapshot)):
            raise ValueError("Unexpected symlink in workdirectory metadata")
        if create:
            if self.path.exists():
                raise ValueError(f"{name} already exists")
            self.state, self.repos = "active", {}
            self.depends_on = {}
        else:
            manifest = json.loads(self.file.read_text())
            self.state, self.repos = manifest["state"], manifest["repos"]
            self.depends_on = manifest.get("dependsOn", {})
            if not isinstance(self.depends_on, dict):
                raise ValueError("dependsOn must map PR names to prerequisite lists")
            if manifest["name"] != name or manifest["branch"] != self.branch:
                raise ValueError(f"Inconsistent {MANIFEST} for {name}")
            if self.state not in ("active", "archived"):
                raise ValueError(f"Unknown state: {self.state}")
            for repo in self.repos:
                if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]*", repo):
                    raise ValueError(f"Invalid repository entry {repo!r}")

    def save(self):
        data = {
            "name": self.name,
            "state": self.state,
            "branch": self.branch,
            "repos": self.repos,
            "dependsOn": self.depends_on,
        }
        temp = self.file.with_suffix(".tmp")
        with temp.open("x") as out:
            json.dump(data, out, indent=2)
            out.write("\n")
        temp.replace(self.file)

    def require(self, state):
        if self.state != state:
            raise ValueError(f"{self.name} is {self.state}, expected {state}")

    def status(self):
        tracked = []
        details = {}
        for repo, entry in self.repos.items():
            tree = self.path / repo
            details[repo] = entry.copy()
            if self.state == "active" and (tree / ".git").is_file():
                tracked.append({"name": repo, "path": str(tree)})
                details[repo].update(
                    head=git(tree, "rev-parse", "HEAD"),
                    checkout=git(tree, "branch", "--show-current"),
                    dirty=bool(git(tree, "status", "--porcelain", binary=True)),
                )
        return {
            "name": self.name,
            "state": self.state,
            "branch": self.branch,
            "repos": details,
            "dependsOn": self.depends_on,
            "project": {
                "title": f"Otter · {self.name}",
                "workspaceRoot": str(self.path),
                "trackedFolders": tracked,
            },
        }

    def add(self, names):
        self.require("active")
        new = not self.path.exists()
        existing = {r.lower() for r in self.repos}
        existing.update(["artifacts", "notes.md", "agents.md", MANIFEST])
        pending = {}
        for name in names:
            if name.lower() in existing or os.path.lexists(self.path / name):
                raise ValueError(f"{name} already exists or is reserved")
            existing.add(name.lower())
            repo = source(name)
            remote = origin(repo)
            if remote in [v["origin"] for v in [*self.repos.values(), *pending.values()]]:
                raise ValueError(f"{name} duplicates an existing origin")
            pending[name] = {"origin": remote, "start": fetch(repo, "main")}

        created = []
        try:
            if new:
                self.path.mkdir()
                (self.path / "artifacts").mkdir()
                (self.path / "notes.md").write_text(f"# {self.name}\n")
                (self.path / "AGENTS.md").write_text(
                    f"# {self.name}\n\nWork inside the checkouts in this folder. "
                    "Read ../../AGENTS.md, ../../../AGENTS.md and each relevant repo's "
                    "AGENTS.md. Shared notes and artifacts are optional.\n"
                    "Check and use each repo's declared runtime version when running its tools.\n"
                    "For visible UI changes, use "
                    "[ui-visual-evidence](../../.agents/skills/ui-visual-evidence/SKILL.md) "
                    "to show phone and desktop results locally with mock data only.\n"
                    "For workdirectory operations or landing, use the corresponding "
                    "skill under ../../.agents/skills/ and run ../../otter from here.\n"
                )
            for name, entry in pending.items():
                repo = source(name)
                git(repo, "worktree", "add", "-b", self.branch, self.path / name, entry["start"])
                created.append(name)
            self.repos.update(pending)
            self.save()
        except BaseException:
            for name in reversed(created):
                repo = source(name)
                git(repo, "worktree", "remove", self.path / name)
                git(repo, "update-ref", "-d", f"refs/heads/{self.branch}", pending[name]["start"])
            if new and self.path.is_dir():
                shutil.rmtree(self.path)
            raise

    def validate(self):
        """Check every target before removing any worktree or local branch."""
        for name, entry in self.repos.items():
            repo, tree = source(name), self.path / name
            if origin(repo) != entry["origin"] or tree.is_symlink():
                raise ValueError(f"{name}: checkout or remote changed")
            if self.state == "active":
                if not (tree / ".git").is_file() or (tree / ".git").is_symlink():
                    raise ValueError(f"{name}: expected a linked worktree")
                metadata = Path(git(tree, "rev-parse", "--absolute-git-dir"))
                if (
                    metadata.parent != repo / ".git" / "worktrees"
                    or Path((metadata / "gitdir").read_text().strip()) != tree / ".git"
                    or git(tree, "branch", "--show-current") != self.branch
                ):
                    raise ValueError(f"{name}: expected the managed {self.branch} checkout")
                for marker in (
                    "locked",
                    "index.lock",
                    "MERGE_HEAD",
                    "CHERRY_PICK_HEAD",
                    "rebase-merge",
                    "rebase-apply",
                    "REVERT_HEAD",
                    "sequencer",
                ):
                    if (metadata / marker).exists():
                        raise ValueError(f"{name}: resolve {marker} first")
            else:
                tip = git(repo, "rev-parse", "--verify", f"refs/heads/{self.branch}")
                if tree.exists() or tip != entry["savedHead"]:
                    raise ValueError(f"{name}: archived path or branch changed")
                checkouts = git(repo, "worktree", "list", "--porcelain").splitlines()
                if f"branch refs/heads/{self.branch}" in checkouts:
                    raise ValueError(f"{name}: branch checked out elsewhere")

    def archive(self):
        self.require("active")
        self.validate()
        self.snapshot.mkdir()
        removed = []
        try:
            # Save all dirty trees before touching any checkout. Keep ignored files local.
            for name, entry in self.repos.items():
                tree = self.path / name
                entry["savedHead"] = git(tree, "rev-parse", "HEAD")
                entry["dirtySnapshot"] = dirty(tree)
                if entry["dirtySnapshot"]:
                    patch = git(
                        tree,
                        "diff",
                        "--cached",
                        "--binary",
                        "--no-ext-diff",
                        "--no-textconv",
                        "--no-renames",
                        "HEAD",
                        binary=True,
                    )
                    (self.snapshot / f"{name}.patch").write_bytes(patch)
                    subprocess.run(
                        [
                            "tar",
                            "-czf",
                            self.snapshot / f"{name}.tar.gz",
                            "--exclude=./.git",
                            "-C",
                            tree,
                            ".",
                        ],
                        check=True,
                    )
            for name, entry in self.repos.items():
                tree = self.path / name
                if git(tree, "rev-parse", "HEAD") != entry["savedHead"]:
                    raise ValueError(f"{name}: HEAD changed during archive")
                flags = ["--force"] if entry["dirtySnapshot"] else []
                git(source(name), "worktree", "remove", *flags, tree)
                removed.append(name)
            self.state = "archived"
            self.save()
        except BaseException:
            for name in removed:
                self._restore_tree(name)
            shutil.rmtree(self.snapshot)
            raise

    def _restore_tree(self, name):
        tree = self.path / name
        if not self.repos[name]["dirtySnapshot"]:
            git(source(name), "worktree", "add", tree, self.branch)
            return
        git(source(name), "worktree", "add", "--no-checkout", tree, self.branch)
        try:
            git(tree, "read-tree", "HEAD")
            patch = (self.snapshot / f"{name}.patch").read_bytes()
            if patch:
                git(tree, "apply", "--cached", "--whitespace=nowarn", "-", data=patch)
            subprocess.run(
                ["tar", "-xzf", self.snapshot / f"{name}.tar.gz", "-C", tree], check=True
            )
        except BaseException:
            git(source(name), "worktree", "remove", "--force", tree)
            raise

    def restore(self):
        self.require("archived")
        self.validate()
        restored = []
        try:
            for name in self.repos:
                self._restore_tree(name)
                restored.append(name)
            self.state = "active"
            for entry in self.repos.values():
                del entry["savedHead"], entry["dirtySnapshot"]
            self.save()
        except BaseException:
            for name in restored:
                git(source(name), "worktree", "remove", "--force", self.path / name)
            raise
        shutil.rmtree(self.snapshot)

    def delete(self):
        self.validate()
        if self.state == "active":
            self.archive()
        self.validate()
        for name, entry in self.repos.items():
            git(source(name), "update-ref", "-d", f"refs/heads/{self.branch}", entry["savedHead"])
        shutil.rmtree(self.path)
