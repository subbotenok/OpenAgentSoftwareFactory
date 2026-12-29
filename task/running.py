"""Scenarios that run by themselves, so that QA reads only what failed or needs eyes.

A scenario is runnable if a block ```sh is followed by a block ```expect with its output.
Implements: design section 10.
"""

import difflib
import os
import re
import signal
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import NamedTuple

from task import checks, qa, repo, settings, store
from task.planning import find
from task.rules import Refused

SHOWN = 25  # lines of a difference
BLOCK = re.compile(
    r"^(?P<pad>[ \t]*)```(?P<kind>sh|expect)[ \t]*\n(?P<text>.*?)^[ \t]*```[ \t]*$",
    re.MULTILINE | re.DOTALL,
)
SETUP = re.compile(r"^Setup: (\S+)$", re.MULTILINE)


class Step(NamedTuple):
    commands: str
    expected: str | None


class Place(NamedTuple):
    """Where the scenarios of one call run: the repository, the copies of it and the output."""

    folder: str
    work: Path
    proof: Path
    seconds: int


def run(_items, args):
    folder = repo.git("rev-parse", "--show-toplevel", cwd=args.folder)
    paths = _chosen(args, Path(folder, settings.load()["paths"]["scenarios"]))
    if not paths:
        raise Refused("no scenario to run: name files, or the entry with --for")
    plans = {path: steps(path.read_text()) for path in paths}
    runnable = [path for path in paths if plans[path]]
    with tempfile.TemporaryDirectory(prefix="scenarios-") as work:
        proof = repo.root() / ".worktrees" / "proof" / args.entry if args.entry else Path(work)
        place = Place(folder, Path(work), proof, args.seconds)
        with ThreadPoolExecutor(args.jobs) as pool:
            faults = list(pool.map(lambda path: _run(path, plans[path], place), runnable))
    failed = [fault for fault in faults if fault]
    lines = [f"{len(runnable) - len(failed)} of {len(runnable)} runnable scenarios passed"]
    if changed := repo.git("status", "--porcelain", cwd=folder).splitlines():
        names = ", ".join(line.split(maxsplit=1)[1] for line in changed)
        lines += [f"they ran on the last commit; not in it: {names}"]
    lines += [f"their output: {proof}"] if args.entry else []
    lines += ["", *failed] if failed else []
    if by_hand := [path.name for path in paths if not plans[path]]:
        lines += ["", f"not runnable, so yours to carry out ({len(by_hand)}):"]
        lines += [f"  {name}" for name in by_hand]
    return "\n".join(lines)


def _chosen(args, place):
    if args.paths:
        paths = [Path(args.folder, path) for path in args.paths]
        if absent := [str(path) for path in paths if not path.is_file()]:
            raise Refused(f"no such file: {', '.join(absent)}")
        return paths
    if not args.entry:
        return []
    items = store.load()  # files alone can be run in a copy without the tracker
    entry = find(items, args.entry)
    files = {path: path.read_text() for path in sorted(place.glob("**/*.md"))}
    texts = {path: text for path, text in files.items() if "\nCovers: " in text}
    if qa.kind(entry) == "regression":
        return list(texts)
    group = entry.meta.get("group")
    ids = [item.id for item in qa.group_members(items, group)] if group else [entry.id]
    return [p for p, text in texts.items() if any(checks.names(text, i, r"AC-\d+") for i in ids)]


def steps(text):
    """The commands of a scenario with what they must print; none if it isn't runnable."""
    found = []
    for block in BLOCK.finditer(text):
        lines = block["text"].splitlines()
        body = "\n".join(line.removeprefix(block["pad"]) for line in lines)
        if block["kind"] == "sh":
            found.append(Step(body, None))
        elif found and found[-1].expected is None:
            found[-1] = Step(found[-1].commands, body)
        else:
            raise Refused("a block ```expect must follow the block ```sh it belongs to")
    if not any(step.expected is not None for step in found):
        return []
    setup = SETUP.search(text)
    return [Step(f". {setup[1]}", None), *found] if setup else found


def _run(path, plan, place):
    """What went wrong in one scenario, in a copy of the repository of its own."""
    name = path.stem
    copy, out = place.work / "copies" / name, place.proof / name
    out.mkdir(parents=True, exist_ok=True)
    subprocess.run(["git", "clone", "-q", "--shared", place.folder, copy], check=True)
    head = repo.head(cwd=place.folder)
    subprocess.run(["git", "checkout", "-q", "--detach", head], cwd=copy, check=True)
    script = out / "script.sh"
    script.write_text(
        "\n".join(
            f"{{\n{step.commands}\n}} >'{out}/{n}.txt' 2>&1\necho $? >'{out}/{n}.status'"
            for n, step in enumerate(plan, 1)
        )
        + "\n"
    )
    for old in (*out.glob("*.txt"), *out.glob("*.status")):
        old.unlink()
    with subprocess.Popen(
        ["sh", script], cwd=copy, start_new_session=True, stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        env=os.environ | {"PYTHONDONTWRITEBYTECODE": "1"},
    ) as process:  # fmt: skip
        try:
            process.wait(place.seconds)
        except subprocess.TimeoutExpired:
            os.killpg(process.pid, signal.SIGTERM)
    for number, step in enumerate(plan, 1):
        if fault := _compare(step, out, number, place.seconds):
            command = step.commands.strip().splitlines()[0]
            return f"FAILED {path.name}, block {number} ({command[:80]}):\n{fault}"
    return None


def _compare(step, out, number, seconds):
    status, output = out / f"{number}.status", out / f"{number}.txt"
    printed = output.read_text(errors="replace").splitlines() if output.exists() else []
    if not status.exists():
        return _short(printed, f"  it did not end; the limit is {seconds} s, or `exit` was called")
    if status.read_text().strip() != "0":
        return _short(printed, f"  it ended with {status.read_text().strip()} and printed:")
    if step.expected is None or matches(step.expected, printed):
        return None
    difference = difflib.unified_diff(
        step.expected.splitlines(), printed, "expected", "printed", lineterm="", n=1
    )
    return _short(list(difference), "  other output:")


def _short(lines, title):
    more = [f"  ... {len(lines) - SHOWN} more lines"] if len(lines) > SHOWN else []
    return "\n".join([title, *(f"  {line}" for line in lines[:SHOWN]), *more])


def matches(expected, printed):
    """Whether the output is as expected; `...` is any text, and alone on a line any lines."""
    parts = []
    for line in expected.splitlines():
        if line.strip() == "...":
            parts.append(r"(?:.*\n)*")
        else:
            known = [re.escape(part) for part in line.rstrip().split("...")]
            parts.append(".*".join(known) + r"[ \t]*\n")
    return re.fullmatch("".join(parts), "".join(f"{line}\n" for line in printed)) is not None
