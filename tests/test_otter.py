"""Exercise real local Git repositories without touching the user's account."""

import json
import os
import re
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import factory
import landing
from factory import git


class Workspace(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name).resolve()
        self.factory = root / "Factory"
        self.factory.mkdir()
        for file in ["otter", "factory.py", "landing.py", ".gitignore"]:
            shutil.copy(factory.ROOT / file, self.factory)
        self.store = self.factory / ".workdirectories"
        self.task = self.store / "demo"
        self.client, self.server = root / "Client", root / "Server"
        self.tree = self.task / "Client"
        self.branch = "otter/demo"
        env = patch.dict(
            os.environ,
            {
                "GIT_CONFIG_NOSYSTEM": "1",
                "GIT_CONFIG_GLOBAL": os.devnull,
                "GIT_AUTHOR_NAME": "Tester",
                "GIT_COMMITTER_NAME": "Tester",
                "GIT_AUTHOR_EMAIL": "tester@example.org",
                "GIT_COMMITTER_EMAIL": "tester@example.org",
            },
        )
        env.start()
        self.addCleanup(env.stop)
        git(self.factory, "init", "-b", "main")
        for path in [self.client, self.server]:
            path.mkdir()
            remote = root / f"{path.name}.git"
            git(path, "init", "--bare", "-b", "main", remote)
            git(path, "init", "-b", "main")
            git(path, "remote", "add", "origin", remote)
            (path / ".gitignore").write_text("ignored/\n")
            (path / "code").write_text("original\n")
            (path / "deleted").write_text("old\n")
            git(path, "add", ".")
            git(path, "commit", "-m", "initial")
            git(path, "push", "origin", "main")

    def run_cli(self, *args, fail=False):
        p = subprocess.run(
            [self.factory / "otter", *args],
            cwd=self.factory,
            capture_output=True,
            text=True,
            check=False,
        )
        if fail:
            self.assertNotEqual(p.returncode, 0)
            self.assertNotIn("Traceback", p.stderr)
            return p.stderr
        self.assertEqual(p.returncode, 0, p.stderr)
        return json.loads(p.stdout)

    def advance_main(self, repo):
        git(repo, "commit", "--allow-empty", "-m", "new upstream")
        git(repo, "push", "origin", "main")
        sha = git(repo, "rev-parse", "HEAD")
        # Deliberately stale tracking ref and local main in the primary checkout.
        git(repo, "update-ref", "refs/remotes/origin/main", "HEAD~1")
        git(repo, "reset", "--hard", "HEAD~1")
        return sha


class Lifecycle(Workspace):
    def test_ui_skill_reachable_from_factory_and_new_task(self):
        skill = Path(".agents/skills/ui-visual-evidence/SKILL.md")
        target = self.factory / skill
        target.parent.mkdir(parents=True)
        shutil.copy(factory.ROOT / skill, target)
        shutil.copy(factory.ROOT / "AGENTS.md", self.factory)
        self.run_cli("create", "demo", "Client")
        for folder in (self.factory, self.task):
            with self.subTest(folder=folder):
                instructions = (folder / "AGENTS.md").read_text()
                links = re.findall(r"\]\(([^)]+/SKILL\.md)\)", instructions)
                self.assertIn(target, [(folder / link).resolve() for link in links])

    def test_latest_on_create_and_add(self):
        sha = self.advance_main(self.client)
        (self.client / "code").write_text("personal edit")
        self.run_cli("create", "demo", "Client")
        self.assertEqual(git(self.tree, "rev-parse", "HEAD"), sha)
        self.assertEqual((self.client / "code").read_text(), "personal edit")
        self.assertEqual((self.tree / "code").read_text(), "original\n")
        sha = self.advance_main(self.server)
        result = self.run_cli("add", "demo", "Server")
        self.assertEqual(git(self.task / "Server", "rev-parse", "HEAD"), sha)
        self.assertEqual(len(result["project"]["trackedFolders"]), 2)
        self.assertEqual(result["project"]["workspaceRoot"], str(self.task))
        self.assertEqual(self.run_cli("list")["workdirectories"][0]["name"], "demo")
        git(self.factory, "check-ignore", self.task / "workdirectory.json")

    def test_no_fallback_when_fetch_fails(self):
        git(self.server, "remote", "set-url", "origin", self.server / "missing")
        self.run_cli("create", "demo", "Client", "Server", fail=True)
        self.assertFalse(self.task.exists())
        self.assertEqual(git(self.client, "branch", "--list", self.branch), "")

    def test_branch_collision_rolls_back_only_new_worktrees(self):
        git(self.server, "branch", self.branch)
        self.run_cli("create", "demo", "Client", "Server", fail=True)
        self.assertFalse(self.task.exists())
        self.assertEqual(git(self.client, "branch", "--list", self.branch), "")
        self.assertEqual(git(self.server, "branch", "--list", self.branch), self.branch)

    def test_archives_and_restores_every_kind_of_change(self):
        self.run_cli("create", "demo", "Client", "Server")
        (self.task / "notes.md").write_text("thread notes")
        (self.task / "artifacts" / "file").write_bytes(b"shared")
        git(self.tree, "commit", "--allow-empty", "-m", "task work")
        tip = git(self.tree, "rev-parse", "HEAD")
        (self.tree / "code").write_text("staged")
        (self.tree / "binary").write_bytes(b"abc\0def")
        git(self.tree, "add", "code", "binary")
        (self.tree / "code").write_text("worktree")
        (self.tree / "deleted").unlink()
        (self.tree / "new file").write_text("untracked")
        (self.tree / "ignored").mkdir()
        (self.tree / "ignored" / ".local").write_bytes(b"ignored")
        (self.tree / "link").symlink_to("code")
        before = git(self.tree, "status", "--porcelain", "--ignored")
        result = self.run_cli("archive", "demo")
        self.assertFalse(self.tree.exists())
        self.assertFalse((self.task / "Server").exists())
        self.assertEqual(result["state"], "archived")
        self.assertEqual(git(self.client, "rev-parse", self.branch), tip)
        self.assertNotIn(str(self.task), git(self.client, "worktree", "list"))
        self.assertEqual((self.task / "notes.md").read_text(), "thread notes")
        self.assertEqual((self.task / "artifacts" / "file").read_bytes(), b"shared")
        self.advance_main(self.server)
        self.run_cli("restore", "demo")
        self.assertEqual(git(self.tree, "rev-parse", "HEAD"), tip)
        self.assertEqual(git(self.tree, "status", "--porcelain", "--ignored"), before)
        self.assertEqual(git(self.tree, "show", ":code"), "staged")
        self.assertEqual(git(self.tree, "show", ":binary", binary=True), b"abc\0def")
        self.assertEqual((self.tree / "code").read_text(), "worktree")
        self.assertEqual((self.tree / "new file").read_text(), "untracked")
        self.assertEqual((self.tree / "ignored" / ".local").read_bytes(), b"ignored")
        self.assertTrue((self.tree / "link").is_symlink())
        self.assertFalse((self.tree / "deleted").exists())
        self.assertFalse((self.task / ".archive").exists())
        self.run_cli("delete", "demo")
        self.assertFalse(self.task.exists())
        self.assertEqual(git(self.client, "branch", "--list", self.branch), "")
        self.assertEqual(git(self.client, "branch", "--show-current"), "main")

    def test_ignored_only_files_survive(self):
        self.run_cli("create", "demo", "Client")
        (self.tree / "ignored").mkdir()
        (self.tree / "ignored" / "file").write_bytes(b"data")
        self.run_cli("archive", "demo")
        self.run_cli("restore", "demo")
        self.assertEqual((self.tree / "ignored" / "file").read_bytes(), b"data")

    def test_foreign_checkout_and_symlink_are_never_removed(self):
        self.run_cli("create", "../other", "Client", fail=True)
        self.run_cli("create", "demo", "Client", "Server")
        git(self.task / "Server", "switch", "-c", "different")
        self.run_cli("delete", "demo", fail=True)
        self.assertTrue(self.tree.exists())
        (self.store / "alias").symlink_to(self.task)
        self.run_cli("delete", "alias", fail=True)
        self.assertTrue(self.tree.exists())

    def test_failed_restore_keeps_snapshot(self):
        self.run_cli("create", "demo", "Client", "Server")
        (self.task / "Server" / "code").write_text("valuable")
        self.run_cli("archive", "demo")
        git(self.server, "branch", "-f", self.branch, self.advance_main(self.server))
        self.run_cli("restore", "demo", fail=True)
        self.assertEqual(self.run_cli("status", "demo")["state"], "archived")
        self.assertFalse(self.tree.exists())
        self.assertTrue((self.task / ".archive" / "Server.tar.gz").exists())


class Landing(Workspace):
    def setUp(self):
        super().setUp()
        for mock in (
            patch.object(factory, "ROOT", self.factory),
            patch.object(factory, "STORE", self.store),
            patch.object(factory, "origin", lambda path: f"example/{path.name}"),
            patch.object(landing, "personal_env", return_value={}),
            patch.object(
                landing,
                "pull_requests",
                lambda env, origin, branch: self.prs.get((origin, branch), []),
            ),
        ):
            mock.start()
            self.addCleanup(mock.stop)
        self.prs = {}
        factory.ensure_store()
        self.work = factory.Task("demo", create=True)
        self.work.add(["Client", "Server"])
        self.work.depends_on = {"Client": ["Server"]}
        self.first = self.publish("Client")
        self.second = self.publish("Server")

    def publish(self, name, layer=""):
        tree = self.task / name
        base = "main" if not layer else self.branch
        branch = self.branch + layer
        if layer:
            git(tree, "switch", "-c", branch)
        git(tree, "commit", "--allow-empty", "-m", "task")
        git(tree, "push", "origin", branch)
        pr = {
            "headRefOid": git(tree, "rev-parse", "HEAD"),
            "headRefName": branch,
            "baseRefName": base,
            "baseRefOid": git(tree, "rev-parse", base),
            "url": f"example/{name}/pull/{len(self.prs) + 1}",
            "state": "OPEN",
            "mergeable": "MERGEABLE",
            "mergeStateStatus": "CLEAN",
            "isDraft": False,
            "reviewDecision": "",
            "autoMergeRequest": None,
            "statusCheckRollup": [],
        }
        self.prs[(f"example/{name}", branch)] = [pr]
        if layer:
            git(tree, "switch", self.branch)
        return pr

    def test_dependency_order_stacks_and_retarget(self):
        self.publish("Server", "--api")
        self.work.depends_on["Client"] = ["Server:api"]
        result = landing.preflight(self.work)
        self.assertTrue(result["ready"], result)
        self.assertEqual(result["order"], ["Server", "Server:api", "Client"])
        self.second["state"] = "MERGED"
        self.assertFalse(landing.preflight(self.work)["ready"])

    def test_stale_main_blocks_the_whole_set(self):
        self.advance_main(self.client)
        result = landing.preflight(self.work)
        self.assertIsNone(result["next"])
        self.assertIn("Client: missing latest origin/main", result["blockers"])

    def test_conflict_checks_and_unpublished_changes_block_all(self):
        self.first["mergeable"] = "CONFLICTING"
        self.second["statusCheckRollup"] = [{"name": "test", "conclusion": "FAILURE"}]
        result = landing.preflight(self.work)
        self.assertIsNone(result["next"])
        self.assertEqual(len(result["blockers"]), 2)
        self.first["mergeable"] = "MERGEABLE"
        self.second["statusCheckRollup"] = []
        git(self.tree, "commit", "--allow-empty", "-m", "unpublished")
        self.assertFalse(landing.preflight(self.work)["ready"])

    def test_cycle_and_missing_pr(self):
        self.work.depends_on["Server"] = ["Client"]
        self.assertIn("Circular PR dependencies", landing.preflight(self.work)["blockers"])
        del self.prs[("example/Server", self.branch)]
        self.assertFalse(landing.preflight(self.work)["ready"])

    def test_follow_up_after_partial_landing(self):
        self.second["state"] = "MERGED"
        self.assertEqual(landing.preflight(self.work)["next"], "Client")
        self.first["state"] = "MERGED"
        result = landing.preflight(self.work)
        self.assertTrue(result["ready"], result)
        self.assertIsNone(result["next"])
        self.assertTrue(self.tree.exists())
        self.assertTrue((self.task / "Server").exists())

    def test_unknown_mergeability_and_pending_checks(self):
        self.first["mergeable"] = "UNKNOWN"
        self.second["statusCheckRollup"] = [{"name": "test", "status": "IN_PROGRESS"}]
        result = landing.preflight(self.work)
        self.assertFalse(result["ready"])
        self.assertIsNone(result["next"])
        self.assertEqual(len(result["blockers"]), 2)
