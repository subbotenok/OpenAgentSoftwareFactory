"""Static analysis and checks: a script, no model. Implements: design sections 8 and 9."""

import re
import shlex
import subprocess
import sys
from fnmatch import fnmatch

from task import documents, repo, turns
from task import settings as project_settings
from task.rules import Refused

STEPS = ("format", "lint", "types", "build", "test")
WITHOUT_BUILDING = STEPS[:3]  # hold for tests alone too; the developer can't correct locked ones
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


def moved_since_return(item, folder, note):
    """Refuse the commit that was just returned: the reviewer would only find the same again."""
    results = [record["result"] for record in item.meta.get("records", [])]
    last = next((result for result in reversed(results) if result in ("submitted", "returned")), "")
    if last == "returned" and not note and repo.head(cwd=folder) == item.meta.get("submitted"):
        raise Refused(
            "this commit was returned and nothing was committed since; commit the corrections, "
            "or say why it is right as it is: --note"
        )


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


def _in_turn(command, folder, settings, *, waits=True):
    """Whole test runs take turns; the time spent waiting doesn't count against the limit."""
    if not waits:
        return run_command(command, folder, settings["limits"]["check_seconds"])
    with turns.place(lambda: project_settings.load()["limits"]["test_places"], folder):
        return run_command(command, folder, settings["limits"]["check_seconds"])


def commands(folder, settings, test_runs=1, steps=STEPS, base=None):
    """Run the project's checks in order and stop at the first that fails.

    With a base, `test` may be a short selection for one task (`{base}` in the command). Without one
    everything is tested: `full_test`, if the project has both.
    """
    results = {}
    for step in steps:
        command = settings["commands"].get(step)
        if step == "test" and not base:
            command = settings["commands"].get("full_test") or command
        if command and base:
            command = command.replace("{base}", repo.start(folder, base))
        if not command:
            results[step] = "absent"
            continue
        runs = test_runs if step == "test" else 1
        for run in range(1, runs + 1):
            print(f"running {step}: {command}", file=sys.stderr, flush=True)  # it may take minutes
            passed, output = _in_turn(command, folder, settings, waits=step == "test")
            if not passed:
                chance = f" in run {run} after it had passed, so by chance" if run > 1 else ""
                raise Refused(f"{step} failed{chance}: {command}\n{output}")
        results[step] = "passed" if runs == 1 else f"passed {runs} times"
    return results


def development(item, folder, base, settings):
    files = committed(folder, base)
    scope = item.meta["scope"]
    if outside := [path for path in files if not under(path, scope)]:
        raise Refused(f"outside the scope ({', '.join(scope)}): {', '.join(outside)}")
    _locked_tests(item, folder, base)
    _secrets(folder, base, files)
    _requirements(item, folder, settings, files)
    if faults := documents.faults(folder, files):
        raise Refused("documents: " + "\n".join(faults))
    return commands(folder, settings, settings["limits"]["test_runs"], base=base)


def passing(folder, base):
    """The results of all checks and no failure, or None and what failed."""
    try:
        return commands(folder, project_settings.load(), base=base), ""
    except Refused as failure:
        return None, str(failure)


def passed_steps(results, settings):
    return [
        f"{step} {result}: {settings['proves'].get(step, 'no fault found')}"
        for step, result in results.items()
        if result != "absent"
    ]


def facts(item, folder, base, results):
    """What the Reviewer needn't check again, and what the project's own report found."""
    settings = project_settings.load()
    proved = passed_steps(results, settings)
    proved += [
        "every changed file is in the scope, nothing looks like a secret",
        "links and requirement numbers in the changed documents exist",
    ]
    if item.meta.get("locked"):
        proved.append("the locked tests are as their author wrote them")
    elif old := _tests_changed(folder, base, settings):
        proved.append(f"the author of the code changed tests that existed before: {', '.join(old)}")
    named = _tests_by_criterion(item, folder, settings)
    command = settings["commands"].get("report")
    report = ""
    if command:
        print(f"running report: {command}", file=sys.stderr, flush=True)
        command = command.replace("{base}", repo.start(folder, base))
        # Only a few tests at a time, so it takes no place from a whole test run.
        _, report = run_command(command, folder, settings["limits"]["check_seconds"])
    return {"proved": proved, "tests": named, "report": report}


def _tests_changed(folder, base, settings):
    span = (repo.start(folder, base), "HEAD", "--", *settings["paths"]["tests"])
    return repo.git("diff", "--name-only", "--diff-filter=MD", *span, cwd=folder).splitlines()


def _tests_by_criterion(item, folder, settings):
    texts = {
        path: (folder / path).read_text(errors="replace")
        for path in repo.git("ls-files", "--", *settings["paths"]["tests"], cwd=folder).splitlines()
        if (folder / path).is_file()
    }
    rows = []
    counts = (("AC", item.meta["criteria"]), ("EX", item.meta.get("examples", [])))
    for name in (f"{kind}-{n}" for kind, given in counts for n in range(1, len(given) + 1)):
        places = [path for path, text in texts.items() if names(text, item.id, name)]
        rows.append(f"{name}: {', '.join(places) or 'named by no test'}")
    return rows


def _locked_tests(item, folder, base):
    """Nobody but their author changes locked tests; a merge of the branch may bring its changes."""
    if locked := item.meta.get("locked"):
        touched = _changed(locked["commit"], "HEAD", locked["files"], folder)
        if touched:
            merged = _merged(locked["commit"], base, folder)
            touched = _changed(merged, "HEAD", locked["files"], folder)
        if touched:
            raise Refused(f"locked tests were changed; return the task to TDD instead: {touched}")


def _changed(old, new, files, folder):
    return repo.git("diff", "--name-only", old, new, "--", *files, cwd=folder)


def _merged(commit, base, folder):
    """What Git alone makes of the locked commit and what the task has merged since."""
    points = [
        point
        for branch in (base, "develop")
        for point in repo.git("merge-base", "--all", "HEAD", branch, cwd=folder).splitlines()
    ]
    return repo.joined([commit, *points], folder)


def _secrets(folder, base, files):
    start = repo.start(folder, base)
    for path in files:
        diff = repo.git("diff", "--unified=0", start, "HEAD", "--", path, cwd=folder)
        if any(line.startswith("+") and SECRET.search(line) for line in diff.splitlines()):
            raise Refused(f"this looks like a secret: {path}")


def _requirements(item, folder, settings, files):
    """Code and tests name what they implement, so that `grep` finds them (section 9, rule 5).

    Documents and tests alone have no code, documents alone no tests either, and
    infrastructure is tested by QA's scenarios.
    """
    places = settings["paths"]["tests"]
    has_code = any(not under(path, places) and not path.endswith(".md") for path in files)
    only_documents = all(path.endswith(".md") for path in files)
    has_tests = item.meta["lane"] != "Ready for DevOps" and not only_documents
    missing = []
    for name in item.meta.get("requirements", []):
        found = repo.run("grep", "-l", "-w", "-F", name, cwd=folder).stdout.splitlines()
        tests = [path for path in found if under(path, places)]
        code = [path for path in found if path not in tests and under(path, item.meta["scope"])]
        for kind, needed, found_in in (("code", has_code, code), ("tests", has_tests, tests)):
            if needed and not found_in:
                missing.append(f"{name} is named nowhere in the {kind}")
    if missing:
        raise Refused("; ".join(missing))


def tdd(item, folder, base, settings):
    """New tests cover every criterion and fail. Returns what to lock."""
    files = committed(folder, base)
    if outside := [path for path in files if not under(path, item.meta["scope"])]:
        raise Refused(f"outside the scope: {', '.join(outside)}")
    # A task that comes back from the test of its group has its first tests in the base already.
    before = (item.meta.get("locked") or {}).get("files", [])
    tests = sorted({path for path in files if under(path, settings["paths"]["tests"])} | {*before})
    present = [folder / path for path in tests if (folder / path).exists()]
    text = "\n".join(path.read_text(errors="replace") for path in present)
    untested = [name for name in item.meta["tdd"] if not names(text, item.id, name)]
    if untested:
        missing = ", ".join(f"{item.id} {name}" for name in untested)
        raise Refused(f"no test names {missing}; write {item.id} AC-1, AC-2")
    commands(folder, settings, steps=WITHOUT_BUILDING)
    # Once code exists, corrected tests may well pass; only the first ones must fail.
    if not item.meta.get("locked") and _new_tests_pass(present, folder, settings, base):
        raise Refused("the new tests pass before anything is implemented, so they prove nothing")
    return {"commit": repo.head(cwd=folder), "files": tests}


def _new_tests_pass(present, folder, settings, base):
    """Run the new test files alone if the project says how, or else all its tests."""
    results = []
    for pattern, command in settings["new_tests"].items():
        if chosen := [str(p.relative_to(folder)) for p in present if fnmatch(p.name, pattern)]:
            words = command.replace("{tests}", shlex.join(chosen))
            print(f"running new tests: {words}", file=sys.stderr, flush=True)
            results.append(run_command(words, folder, settings["limits"]["check_seconds"])[0])
    if results:
        return all(results)
    command = settings["commands"].get("test")
    if not command:
        raise Refused("the project names no test command, so nothing can show a failing test")
    command = command.replace("{base}", repo.start(folder, base))
    return _in_turn(command, folder, settings)[0]


def names(text, task_id, criterion):
    """`log-a3f8.2 AC-1, EX-3 and AC-4` names all three."""
    earlier = r"(?:(?:AC|EX)-\d+(?:,| and|, and)\s+(?:#\s*)?)*"
    return re.search(rf"{re.escape(task_id)} {earlier}{criterion}\b", text)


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
    return together(folder, other, other) if repo.head(cwd=folder) != before else None


def together(folder, other, base=None):
    """Run the checks on work that was joined with another branch. Returns what went wrong.

    `base` is for a single task; without it the whole suite runs.
    """
    try:
        commands(folder, project_settings.load(), base=base)
    except Refused as failure:
        return f"together with {other}: {failure}"
    return None


def join(folder, target):
    """Bring the target into the branch, then move the target forward to it."""
    # One at a time, or whoever comes second would have to test everything again.
    with repo.lock(f"join-{target.replace('/', '-')}"):
        while True:
            if problem := bring_in(folder, target):
                return problem
            if repo.fast_forward(target, repo.head(cwd=folder)):
                return None
