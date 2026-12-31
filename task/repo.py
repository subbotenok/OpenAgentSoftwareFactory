"""Git: branches, worktrees and merges. Implements: design section 11."""

import fcntl
import subprocess
from contextlib import contextmanager
from pathlib import Path

from task.rules import Refused

WORKTREES = ".worktrees"


def run(*args, cwd=None):
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)


def git(*args, cwd=None):
    done = run(*args, cwd=cwd)
    if done.returncode:
        raise Refused(f"git {args[0]} failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout.strip()


def root():
    """The project's main folder, also when called from a worktree."""
    return Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent


def exists(branch):
    return run("rev-parse", "--verify", "--quiet", f"refs/heads/{branch}").returncode == 0


def head(ref="HEAD", cwd=None):
    return git("rev-parse", ref, cwd=cwd)


def contains(newer, older):
    return run("merge-base", "--is-ancestor", older, newer).returncode == 0


def init():
    if not exists("main"):
        raise Refused("the project needs a `main` branch with at least one commit")
    if not exists("develop"):
        git("branch", "develop", "main")
    # `task` and the Architect read the settings and documents of the main folder.
    git("checkout", "--quiet", "develop")
    exclude = root() / ".git" / "info" / "exclude"
    exclude.parent.mkdir(exist_ok=True)
    with exclude.open("a") as file:
        file.write(f"/{WORKTREES}/\n")


def depends_back(items, group, on):
    """Whether a task of one group waits for a task of the other."""
    return any(
        items[other].meta.get("group") == on
        for item in items.values()
        if item.meta.get("group") == group
        for other in item.depends
    )


def folder(name):
    return root() / WORKTREES / name


def group_branch(group):
    branch = f"group/{group}"
    if not exists(branch):
        git("branch", branch, "develop")
    return branch


def worktree(name, branch, base):
    """The lasting worktree for a branch, brought up to date if its work is already in the base."""
    place = folder(name)
    if not exists(branch):
        git("branch", branch, base)
    if not place.exists():
        git("worktree", "add", str(place), branch)
    elif contains(base, branch):
        git("merge", "--ff-only", "--quiet", base, cwd=place)
    return place


def bring_develop(place, target):
    """A group's next task starts with all that is in `develop`. Returns the files in conflict."""
    while not contains(target, "develop"):
        if files := merge(place, "develop"):
            return files
        if fast_forward(target, head(cwd=place)):
            break
        merge(place, target)  # another task has joined the group just now
    return []


def merge(place, other):
    """Bring another branch into a worktree. Returns the files in conflict, if any."""
    done = run("merge", "--quiet", "--no-edit", other, cwd=place)
    if done.returncode == 0:
        return []
    files = git("diff", "--name-only", "--diff-filter=U", cwd=place).splitlines()
    if not files:
        raise Refused(f"git merge failed: {done.stderr.strip() or done.stdout.strip()}")
    git("merge", "--abort", cwd=place)
    return files


def start(folder, base):
    """What a branch's own work is compared with: the base, joined with the `develop` in the branch.

    A developer who merges `develop` to settle a conflict must not answer for what came with it.
    """
    # Several, if the base and the branch have each merged `develop` for themselves.
    points = git("merge-base", "--all", base, "HEAD", cwd=folder).splitlines()
    points += git("merge-base", "--all", "develop", "HEAD", cwd=folder).splitlines()
    return joined(points, folder)


def joined(points, folder):
    """A commit that Git alone makes of several; the files of a conflict keep its marks in it."""
    commit, author = points[0], ("-c", "user.name=task", "-c", "user.email=task@localhost")
    for point in points[1:]:
        # Ends with 1 at a conflict, but still names the tree; the files in conflict then differ.
        tree = run("merge-tree", "--write-tree", commit, point, cwd=folder).stdout.splitlines()[0]
        parents = ("-p", commit, "-p", point)
        commit = git(*author, "commit-tree", tree, *parents, "-m", "joined", cwd=folder)
    return commit


def fast_forward(branch, commit):
    """Move a branch forward to a commit. False if the branch has other work in the meantime."""
    old = head(branch)
    if not contains(commit, old):
        return False
    if place := _checked_out(branch):
        git("merge", "--ff-only", "--quiet", commit, cwd=place)
        return True
    # Git compares with the old value again, in case another agent moved the branch just now.
    return run("update-ref", f"refs/heads/{branch}", commit, old).returncode == 0


def _checked_out(branch):
    place = None
    for line in git("worktree", "list", "--porcelain").splitlines():
        if line.startswith("worktree "):
            place = line.removeprefix("worktree ")
        elif line == f"branch refs/heads/{branch}":
            return place
    return None


def target(item):
    """The branch an item's work joins."""
    return group_branch(item.meta["group"]) if item.meta.get("group") else "develop"


def detached(name, ref):
    """A worktree for looking at a commit, not for changing it."""
    place = folder(name)
    if place.exists():
        git("checkout", "--quiet", "--detach", ref, cwd=place)
    else:
        git("worktree", "add", "--detach", str(place), ref)
    return place


def remove(name):
    """Tidy up after finished work. Git keeps the worktree if anything in it is not committed."""
    if folder(name).exists():
        run("worktree", "remove", str(folder(name)))
    run("branch", "--delete", f"task/{name}")


def same(one, other, besides):
    """Whether two commits differ in nothing but one folder."""
    return run("diff", "--quiet", one, other, "--", ".", f":(exclude){besides}").returncode == 0


@contextmanager
def lock(name):
    """Only one agent at a time gets past this. The system frees it if the program dies."""
    with (root() / ".git" / f"task-{name}.lock").open("w") as file:
        fcntl.flock(file, fcntl.LOCK_EX)
        yield
