"""Read-only, all-repository preflight for the land-prs skill."""

import json
import os
import subprocess
from graphlib import CycleError, TopologicalSorter

from factory import ACCOUNT, fetch, git, source


def personal_env():
    token = subprocess.check_output(["gh", "auth", "token", "--user", ACCOUNT], text=True).strip()
    if not token:
        raise RuntimeError("Personal GitHub login unavailable")
    env = dict(os.environ, GH_TOKEN=token, GH_HOST="github.com")
    login = subprocess.check_output(["gh", "api", "user", "--jq", ".login"], env=env, text=True)
    if login.strip() != ACCOUNT:
        raise RuntimeError("Unexpected GitHub account")
    return env


def ancestor(repo, older, newer):
    result = subprocess.run(
        ["git", "-C", repo, "merge-base", "--is-ancestor", older, newer], check=False
    )
    if result.returncode > 1:
        raise RuntimeError(f"Could not compare {older} and {newer}")
    return result.returncode == 0


def branches(repo, primary):
    """Include locally unpushed and remote-only layers of this task."""
    local, remote = {}, {}
    refs = git(repo, "for-each-ref", "--format=%(objectname) %(refname)", "refs/heads")
    for line in refs.splitlines():
        sha, ref = line.split()
        local[ref.removeprefix("refs/heads/")] = sha
    refs = git(repo, "ls-remote", "--heads", "origin", f"refs/heads/{primary}*")
    for line in refs.splitlines():
        sha, ref = line.split()
        remote[ref.removeprefix("refs/heads/")] = sha
    for branch in sorted(local.keys() | remote.keys()):
        if branch == primary or branch.startswith(primary + "--"):
            yield branch, local.get(branch), remote.get(branch)


def pull_requests(env, origin, branch):
    fields = (
        "number,url,state,headRefOid,headRefName,baseRefOid,baseRefName,"
        "mergeable,mergeStateStatus,isDraft,isCrossRepository,statusCheckRollup,"
        "reviewDecision,autoMergeRequest"
    )
    data = subprocess.check_output(
        [
            "gh",
            "pr",
            "list",
            "--repo",
            origin,
            "--head",
            branch,
            "--state",
            "all",
            "--json",
            fields,
        ],
        env=env,
        text=True,
    )
    return [
        pr for pr in json.loads(data) if not pr["isCrossRepository"] and pr["headRefName"] == branch
    ]


def issues(pr):
    if pr["isDraft"]:
        yield "draft"
    if pr["autoMergeRequest"]:
        yield "auto-merge enabled outside the coordinated sequence"
    if pr["mergeable"] != "MERGEABLE" or pr["mergeStateStatus"] != "CLEAN":
        yield f"{pr['mergeable']}/{pr['mergeStateStatus']}"
    if pr["reviewDecision"] in ("CHANGES_REQUESTED", "REVIEW_REQUIRED"):
        yield pr["reviewDecision"]
    for check in pr["statusCheckRollup"] or []:
        state = check.get("state") or check.get("conclusion") or check.get("status")
        if state not in ("SUCCESS", "NEUTRAL", "SKIPPED"):
            yield f"{check.get('name') or check.get('context')}: {state}"


def preflight(task):
    task.require("active")
    task.validate()
    env = personal_env()
    blocked, opened, done, dependencies = [], {}, set(), {}
    for name, entry in task.repos.items():
        repo, tree, origin = source(name), task.path / name, entry["origin"]
        if origin.startswith("/"):
            raise ValueError(f"{name}: preflight needs a GitHub origin")
        if git(tree, "status", "--porcelain", binary=True):
            blocked.append(f"{name}: uncommitted changes")
        main = fetch(repo, "main")
        for branch, local, remote in branches(repo, task.branch):
            key = name + branch[len(task.branch) :].replace("--", ":", 1)
            prs = pull_requests(env, origin, branch)
            candidates = [pr for pr in prs if pr["state"] == "OPEN"]
            if len(candidates) > 1:
                blocked.append(f"{key}: multiple open PRs, resolve ambiguity")
                continue
            if not candidates:
                merged = any(
                    pr["state"] == "MERGED"
                    and pr["baseRefName"] == "main"
                    and pr["headRefOid"] == (local or remote)
                    for pr in prs
                )
                if (
                    merged
                    and (not local or not remote or local == remote)
                    or (not local or ancestor(repo, local, main))
                    and (not remote or ancestor(repo, fetch(repo, branch), main))
                ):
                    done.add(key)
                else:
                    blocked.append(f"{key}: no open PR for outstanding work")
                continue

            pr = candidates[0]
            head, base = pr["headRefOid"], pr["baseRefName"]
            opened[key] = {
                "url": pr["url"],
                "head": head,
                "base": base,
                "baseSha": pr["baseRefOid"],
                "branch": branch,
            }
            dependencies[key] = set()
            if remote != head or (local and local != head) or fetch(repo, branch) != head:
                blocked.append(f"{key}: local, remote or PR head changed")
                continue
            if base == "main":
                base_sha = main
            elif base == task.branch or base.startswith(task.branch + "--"):
                parent = name + base[len(task.branch) :].replace("--", ":", 1)
                dependencies[key].add(parent)
                base_sha = fetch(repo, base)
            else:
                blocked.append(f"{key}: unexpected base {base}")
                continue
            if pr["baseRefOid"] != base_sha or not ancestor(repo, base_sha, head):
                blocked.append(f"{key}: behind {base} or base changed")
            if not ancestor(repo, main, head):
                blocked.append(f"{key}: missing latest origin/main")
            blocked.extend(f"{key}: {reason}" for reason in issues(pr))

    for key, parents in dependencies.items():
        for parent in parents - opened.keys():
            blocked.append(f"{key}: retarget from {parent} to main and refresh")
    for child, parents in task.depends_on.items():
        if child in done:
            continue
        if child not in opened or not isinstance(parents, list):
            blocked.append(f"{child}: invalid dependency entry")
            continue
        for parent in parents:
            if parent not in opened and parent not in done:
                blocked.append(f"{child}: missing dependency {parent}")
            elif parent in opened:
                dependencies[child].add(parent)
    try:
        order = [key for key in TopologicalSorter(dependencies).static_order() if key in opened]
    except CycleError:
        blocked.append("Circular PR dependencies")
        order = []
    return {
        "ready": not blocked,
        "blockers": blocked,
        "prs": opened,
        "mergedOrUnchanged": sorted(done),
        "order": order,
        "next": order[0] if order and not blocked else None,
    }
