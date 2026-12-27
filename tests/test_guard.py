"""Verifies section 16 of the design: the hard limits kept by a hook."""

import json
import subprocess
import sys
from pathlib import Path

import pytest

GUARD = Path(__file__).parents[1] / "hooks" / "guard.py"


@pytest.fixture
def factory(tmp_path):
    (tmp_path / "factory.toml").touch()
    (tmp_path / ".worktrees" / "t-1").mkdir(parents=True)
    return tmp_path


def decide(folder, tool, given, agent=None):
    """What the hook says: allow, ask or deny."""
    event = {"tool_name": tool, "tool_input": given, "cwd": str(folder)}
    if agent:
        event |= {"agent_id": "a1", "agent_type": f"factory:{agent}"}
    done = subprocess.run(
        [sys.executable, GUARD], input=json.dumps(event), capture_output=True, text=True, check=True
    )
    if not done.stdout:
        return "allow"
    return json.loads(done.stdout)["hookSpecificOutput"]["permissionDecision"]


def bash(folder, command, agent=None):
    return decide(folder, "Bash", {"command": command}, agent)


@pytest.mark.parametrize(
    "command",
    [
        "git push",
        "git -C .. push origin x",
        "cd x && git push",
        "make; (git push)",
        "GIT_TRACE=1 git push",
        "echo ok\ngit push",
    ],
)
def test_a_push_needs_the_user(factory, command):
    assert bash(factory, command) == "ask"
    assert bash(factory, command, "developer") == "deny"


@pytest.mark.parametrize(
    "command",
    [
        "git commit -m 'never git push from here'",
        "git log --grep push",
        "git diff develop...HEAD",
        "git merge group/log",
        "git checkout -- src/log.py",
        "grep -r bd .",
        "it's not closed",
        "python -m task --help",
    ],
)
def test_ordinary_commands_pass(factory, command):
    assert bash(factory, command, "developer") == "allow"


@pytest.mark.parametrize("command", ["bd list", "true && bd update x", "DO_NOT_TRACK=1 bd show"])
def test_nobody_calls_beads_directly(factory, command):
    assert bash(factory, command) == "deny"


@pytest.mark.parametrize(
    "command", ["git checkout develop", "git switch main", "git update-ref x y"]
)
def test_agents_leave_the_shared_branches_alone(factory, command):
    assert bash(factory, command, "developer") == "deny"


def test_an_agent_speaks_only_for_its_own_role(factory):
    assert bash(factory, "task --as reviewer pass t-1", "reviewer") == "allow"
    assert bash(factory, "task --as reviewer pass t-1", "developer") == "deny"
    assert bash(factory, "x; /opt/f/bin/task --as=reviewer pass t-1", "developer") == "deny"
    assert bash(factory, "TASK_ROLE=reviewer task pass t-1", "developer") == "deny"
    assert bash(factory, "task --as main next") == "allow"
    assert bash(factory, "task --as reviewer pass t-1") == "deny"


def test_agents_write_only_in_worktrees(factory):
    inside = {"file_path": str(factory / ".worktrees/t-1/src/log.py")}
    outside = {"file_path": str(factory / "src/log.py")}
    sneaky = {"file_path": str(factory / ".worktrees/../src/log.py")}
    assert decide(factory, "Write", inside, "developer") == "allow"
    assert decide(factory, "Write", outside, "developer") == "deny"
    assert decide(factory, "Edit", sneaky, "developer") == "deny"
    assert decide(factory, "Write", {"file_path": "/elsewhere/notes"}, "developer") == "allow"
    assert decide(factory, "Write", outside) == "allow"


def test_the_guard_is_found_from_a_worktree(factory):
    assert bash(factory / ".worktrees" / "t-1", "git push", "developer") == "deny"


def test_other_projects_are_left_alone(tmp_path):
    assert bash(tmp_path, "git push") == "allow"
