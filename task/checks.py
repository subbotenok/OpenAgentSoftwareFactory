"""Static analysis and checks: a script, no model. Implements: design sections 8 and 9."""

import re
import subprocess
import sys
from fnmatch import fnmatch

from task import repo
from task import settings as project_settings
from task.rules import Refused

STEPS = ("format", "lint", "types", "build", "test")
SHOWN_LINES = 60  # enough of a failing check's output to act on
SECRET = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----"
    r"|\bAKIA[0-9A-Z]{16}\b"
    r"|\bgh[pousr]_[A-Za-z0-9]{36,}"
    r"|\bsk-[A-Za-z0-9_-]{32,}"
    r"|\bxox[abprs]-[A-Za-z0-9-]{10,}"
)


def under(path, places):
    """Whether a path is one of the places, lies inside one, or matches one as a pattern."""
    return any(
        path == place or path.startswith(place.rstrip("/") + "/") or fnmatch(path, place)
        for place in places
    )


def changed(folder, base):
    # Without --no-renames a file moved out of place would only show its new name.
    start = repo.start(folder, base)
    return repo.git("diff", "--name-only", "--no-renames", start, "HEAD", cwd=folder).splitlines()


def committed(folder, base):
    if left := repo.git("status", "--porcelain", cwd=folder):
        raise Refused(f"commit or remove what is left over first:\n{left}")
    if not (files := changed(folder, base)):
        raise Refused("nothing was changed on this branch")
    return files


def run_command(command, folder, seconds):
    """A project's own command: whether it succeeded, and the end of its output."""
    try:
        done = subprocess.run(  # noqa: S602  # the project wrote this command
            command, cwd=folder, timeout=seconds, shell=True,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, check=False,
        )  # fmt: skip
    except subprocess.TimeoutExpired:
        return False, f"no result after {seconds} seconds"
    return done.returncode == 0, "\n".join(done.stdout.splitlines()[-SHOWN_LINES:])


def commands(folder, settings):
    """Run the project's checks in order and stop at the first that fails."""
    results = {}
    for step in STEPS:
        command = settings["commands"].get(step)
        if not command:
            results[step] = "absent"
            continue
        print(f"running {step}: {command}", file=sys.stderr, flush=True)  # it may take minutes
        passed, output = run_command(command, folder, settings["limits"]["check_seconds"])
        if not passed:
            raise Refused(f"{step} failed: {command}\n{output}")
        results[step] = "passed"
    return results


def development(item, folder, base, settings):
    files = committed(folder, base)
    scope = item.meta["scope"]
    if outside := [path for path in files if not under(path, scope)]:
        raise Refused(f"outside the scope ({', '.join(scope)}): {', '.join(outside)}")
    _locked_tests(item, folder)
    _secrets(folder, base, files)
    _requirements(item, folder, settings, files)
    return commands(folder, settings)


def _locked_tests(item, folder):
    if locked := item.meta.get("locked"):
        touched = repo.git(
            "diff", "--name-only", locked["commit"], "HEAD", "--", *locked["files"], cwd=folder
        )
        if touched:
            raise Refused(f"locked tests were changed; return the task to TDD instead: {touched}")


def _secrets(folder, base, files):
    start = repo.start(folder, base)
    for path in files:
        diff = repo.git("diff", "--unified=0", start, "HEAD", "--", path, cwd=folder)
        if any(line.startswith("+") and SECRET.search(line) for line in diff.splitlines()):
            raise Refused(f"this looks like a secret: {path}")


def _requirements(item, folder, settings, files):
    """Code and tests name what they implement, so that `grep` finds them (section 9, rule 5).

    A change to tests alone has no code, and infrastructure is tested by QA's scenarios.
    """
    places = settings["paths"]["tests"]
    has_code = any(not under(path, places) for path in files)
    has_tests = item.meta["lane"] != "Ready for DevOps"
    for name in item.meta.get("requirements", []):
        found = repo.run("grep", "-l", "-w", "-F", name, cwd=folder).stdout.splitlines()
        tests = [path for path in found if under(path, places)]
        code = [path for path in found if path not in tests and under(path, item.meta["scope"])]
        for kind, needed, found_in in (("code", has_code, code), ("tests", has_tests, tests)):
            if needed and not found_in:
                raise Refused(f"{name} is named nowhere in the {kind}")


def tdd(item, folder, base, settings):
    """New tests cover every criterion and fail. Returns what to lock."""
    files = committed(folder, base)
    if outside := [path for path in files if not under(path, item.meta["scope"])]:
        raise Refused(f"outside the scope: {', '.join(outside)}")
    tests = [path for path in files if under(path, settings["paths"]["tests"])]
    present = [folder / path for path in tests if (folder / path).exists()]
    text = "\n".join(path.read_text(errors="replace") for path in present)
    untested = [name for name in item.meta["tdd"] if not names(text, item.id, name)]
    if untested:
        raise Refused(f"no test names {', '.join(f'{item.id} {name}' for name in untested)}")
    # Once code exists, corrected tests may well pass; only the first ones must fail.
    if not item.meta.get("locked"):
        command = settings["commands"].get("test")
        if not command:
            raise Refused("the project names no test command, so nothing can show a failing test")
        passed, _ = run_command(command, folder, settings["limits"]["check_seconds"])
        if passed:
            raise Refused(
                "the new tests pass before anything is implemented, so they prove nothing"
            )
    return {"commit": repo.head(cwd=folder), "files": tests}


def names(text, task_id, criterion):
    return re.search(rf"{re.escape(task_id)} {criterion}\b", text)


def lines(folder, base):
    """Lines added and removed in all rounds together, not only in the final difference."""
    span = (f"{base}..HEAD", "^develop")
    log = repo.git("log", "--no-merges", "--numstat", "--format=", *span, cwd=folder)
    counts = [line.split("\t")[:2] for line in log.splitlines() if line]
    added, removed = (sum(int(c[side]) for c in counts if c[side] != "-") for side in (0, 1))
    return f"+{added} -{removed}"


def bring_in(folder, other):
    """Merge another branch into a worktree and check the result. Returns what went wrong."""
    before = repo.head(cwd=folder)
    if files := repo.merge(folder, other):
        return f"conflict with {other}, merge it into your branch: {', '.join(files)}"
    return together(folder, other) if repo.head(cwd=folder) != before else None


def together(folder, other):
    """Run the checks on work that was joined with another branch. Returns what went wrong."""
    try:
        commands(folder, project_settings.load())
    except Refused as failure:
        return f"together with {other}: {failure}"
    return None


def join(folder, target):
    """Bring the target into the branch, then move the target forward to it."""
    while True:
        if problem := bring_in(folder, target):
            return problem
        if repo.fast_forward(target, repo.head(cwd=folder)):
            return None
