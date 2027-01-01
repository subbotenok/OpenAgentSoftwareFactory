"""A real project with real Git and real Beads for every test; nothing is mocked."""

import fcntl
import os
import shutil
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest

from task import store
from task.cli import main

# Many Beads processes run side by side here; more threads each would only get in the way.
os.environ |= {"GOMAXPROCS": "2", "GOGC": "off"}

SETTINGS = """
[commands]
test = "sh tests/run.sh"

[paths]
tests = ["tests"]
requirements = "docs/requirements.md"
scenarios = "qa/scenarios"

[environments]
names = ["qa-1"]
"""
RUN_TESTS = 'for t in tests/test_*.sh; do [ -e "$t" ] || continue; sh "$t" || exit 1; done\n'


def git(cwd, *args):
    done = subprocess.run(["git", *args], cwd=cwd, check=True, capture_output=True, text=True)
    return done.stdout.strip()


def write(folder, files, message="work"):
    for name, text in files.items():
        path = Path(folder, name)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
    git(folder, "add", "-A")
    git(folder, "commit", "-qm", message)


COMMAND = Path(__file__).parents[1] / "bin" / "task"


def command(root, words, *more):
    done = subprocess.run(
        [COMMAND, "--as", *words.split(), *more],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
    )
    assert done.returncode == 0, done.stderr
    return done.stdout.strip()


@pytest.fixture(scope="session")
def templates(tmp_path_factory):
    """Prepared projects, built by the first worker and shared by all of them."""
    shared = tmp_path_factory.getbasetemp().parent
    root = shared / "templates"
    with (shared / "templates.lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not (root / "ready").exists():
            _build(root / "empty")
            with ThreadPoolExecutor() as pool:
                routes = {"dev": "", "tdd": "", "requirement": "--req LOG-1", "reviewed": ""}
                list(pool.map(lambda pair: _route(root, *pair), routes.items()))
            (root / "ready").touch()
    return root


def _build(root):
    root.mkdir(parents=True)
    git(root, "init", "-q", "-b", "main")
    git(root, "config", "user.name", "Test")
    git(root, "config", "user.email", "test@example.invalid")
    files = {
        "factory.toml": SETTINGS,
        "README.md": "Built with OpenAgentSoftwareFactory\n",
        "docs/requirements.md": "LOG-1 append an event\nLOG-2 one writer\n",
        "tests/run.sh": RUN_TESTS,
    }
    write(root, files)
    command(root, "main init")


def _route(templates, name, extra):
    """One epic with one task that is routed and in a sprint."""
    root = templates / name
    shutil.copytree(templates / "empty", root)
    epic = command(root, "main add Epic --epic")
    task = command(root, f"main add Append --parent {epic} --group log --ac works {extra}")
    command(root, f"main approve {epic}")
    command(root, f"developer claim {task}")
    command(root, f"developer edit {task} --scope src --scope tests --example 1->2")
    command(root, f"developer route {task} {'tdd' if name == 'tdd' else 'dev'}")
    command(root, "main sprint plan Log --try append --group log")
    if name == "reviewed":
        command(root, f"developer claim {task}")
        write(root / ".worktrees" / task, {f"src/{task}.sh": "true\n"})
        command(root, f"developer submit {task}")
        command(root, f"reviewer claim {task}")
        command(root, f"reviewer pass {task}")


class Project:
    """Drives the command as the agents do, and keeps its last output."""

    def __init__(self, root, capsys):
        self.root = root
        self.capsys = capsys

    def attempt(self, role, *args):
        self.capsys.readouterr()
        code = main(["--as", role, *args])
        said = self.capsys.readouterr()
        return code, said.out + said.err

    def do(self, role, *args):
        code, said = self.attempt(role, *args)
        assert code == 0, said
        return said.strip()

    def refuse(self, role, *args):
        code, said = self.attempt(role, *args)
        assert code == 1, f"expected a refusal, got: {said}"
        return said

    def status(self, task_id):
        return self.do("main", "show", task_id).splitlines()[1].removeprefix("Status: ")

    def epic(self, title="Tournament log"):
        return self.do("main", "add", title, "--epic")

    def task(self, epic, title="Append", *extra, group="log"):
        """Add a task that is approved and waits for its author."""
        new = self.do(
            "main", "add", title, "--parent", epic, "--group", group,
            "--ac", f"{title} works", *extra,
        )  # fmt: skip
        self.do("main", "approve", new)
        return new

    def routed(self, epic, title="Append", *extra, to="dev", group="log", lead="developer"):
        new = self.task(epic, title, *extra, group=group)
        self.do(lead, "claim", new)
        scope = ("--scope", "src", "--scope", "tests")
        self.do(lead, "edit", new, *scope, "--example", "1 -> 2")
        self.do(lead, "route", new, to)
        if self.status(new) == "In Progress":  # begun at once; the tests want it in the queue
            self.do(lead, "unclaim", new, "--note", "later")
        code, _ = self.attempt("main", "sprint", "extend", "--group", group)
        if code:
            self.do("main", "sprint", "plan", "Log works", "--try", "append", "--group", group)
        return new

    def developed(self, task_id, files=None, role="developer"):
        """Claim, write and submit a task."""
        self.do(role, "claim", task_id)
        write(self.worktree(task_id), files or {f"src/{task_id}.sh": "true\n"})
        self.do(role, "submit", task_id)

    def reviewed(self, task_id, files=None):
        self.developed(task_id, files)
        self.do("reviewer", "claim", task_id)
        self.do("reviewer", "pass", task_id)

    def entry(self, kind):
        """The open QA entry of a kind."""
        entries = [i for i in store.load().values() if i.meta.get("qa") == kind]
        return next(i.id for i in entries if i.status != "Done")

    def scenarios_written(self, *task_ids, criterion="AC-1"):
        """QA covers the first criterion of each task."""
        entry = self.entry("scenarios")
        self.do("qa", "claim", entry)
        text = "".join(f"Covers {task_id} {criterion}\n" for task_id in task_ids)
        write(self.worktree(entry), {f"qa/scenarios/{entry}.md": text})
        self.do("qa", "submit", entry)

    def tested(self, *task_ids):
        """Take the group with these tasks through QA."""
        self.scenarios_written(*task_ids)
        entry = self.entry("test")
        self.do("qa", "claim", entry)
        self.do("qa", "pass", entry)

    def worktree(self, task_id):
        return self.root / ".worktrees" / task_id


@pytest.fixture
def copy(templates, tmp_path, monkeypatch, capsys):
    def make(name):
        root = tmp_path / "project"
        shutil.copytree(templates / name, root)
        monkeypatch.chdir(root)
        git(root, "worktree", "repair", *map(str, root.glob(".worktrees/*")))
        copied = Project(root, capsys)
        ids = {i.kind: i.id for i in store.load().values() if not i.meta.get("qa")}
        copied.the_epic, copied.the_task = ids.get("epic"), ids.get("task")
        return copied

    return make


@pytest.fixture
def project(copy):
    return copy("empty")


@pytest.fixture
def started(copy):
    """One epic and one task that is Ready for Dev, in a sprint."""
    return copy("dev")


@pytest.fixture
def reviewed(copy):
    """The same task after its review: Ready for QA, without scenarios yet."""
    return copy("reviewed")
