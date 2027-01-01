"""Agents that keep what they know, and the figures of what they used."""

import json

import pytest

from task import waiting


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(waiting, "ONE_WAIT", 0)
    monkeypatch.setattr(waiting, "PAUSE", 0)
    monkeypatch.setattr(waiting, "STARTING", 0)


def test_the_developer_takes_a_returned_task_again(started):
    task = started.the_task
    started.developed(task)
    assert "still waiting" in started.do("developer", "wait", task)
    started.do("reviewer", "claim", task)
    started.do("reviewer", "return", task, "--to", "dev", "--blocking", "AC-1 fails for 0")
    assert task not in started.do("main", "next")  # its developer waits for it
    said = started.do("developer", "wait", task)
    assert "is yours" in said
    assert "AC-1 fails for 0" in said
    assert started.status(task) == "In Progress"


def test_the_reviewer_sees_only_what_is_new(started):
    task = started.the_task
    started.developed(task)
    started.do("reviewer", "claim", task)
    started.do("reviewer", "return", task, "--to", "dev", "--blocking", "AC-1 fails for 0")
    started.do("reviewer", "wait", task)
    started.developed(task, {"src/fix.sh": "true\n"})
    said = started.do("reviewer", "wait", task)
    assert "What changed since your review: git diff" in said
    assert "AC-1 fails for 0" not in said


def test_waiting_ends_when_the_task_has_passed(started):
    task = started.the_task
    started.developed(task)
    started.do("reviewer", "claim", task)
    started.do("reviewer", "pass", task)
    assert "released" in started.do("developer", "wait", task)


def test_waiting_ends_after_the_limit(started):
    with (started.root / "factory.toml").open("a") as settings:
        settings.write("\n[limits]\nwait_minutes = 0\n")
    started.developed(started.the_task)
    assert "released" in started.do("developer", "wait", started.the_task)
    assert started.the_task in started.do("main", "next")


def test_the_main_agent_hears_of_each_start_once(started):
    task = started.the_task
    assert f"{task}  developer" in started.do("main", "wait")
    started.developed(task)
    said = started.do("main", "wait")
    assert f"{task}  reviewer" in said
    said = started.do("main", "wait")
    assert "no agent works" in said
    assert task in said.split("claimed by nobody:")[1]


def test_the_main_agent_waits_for_an_agent_that_is_just_starting(started, monkeypatch):
    monkeypatch.setattr(waiting, "STARTING", 300)
    monkeypatch.setattr(waiting, "MAIN_WAITS", 0.5)
    started.do("main", "wait")
    assert "for two hours" in started.do("main", "wait")


def test_wrong_tests_go_back_before_anyone_implements(started):
    task = started.the_task
    said = started.refuse("main", "correct", task, "--note", "new value", "--back-to", "tdd")
    assert "only a task with tests" in said


def test_the_figures_come_from_the_transcripts(started, tmp_path, monkeypatch):
    task = started.the_task
    name = "".join(c if c.isalnum() else "-" for c in str(started.root))
    folder = tmp_path / "claude" / "projects" / name / "session" / "subagents"
    folder.mkdir(parents=True)
    monkeypatch.setenv("CLAUDE_CONFIG_DIR", str(tmp_path / "claude"))

    def step(number, command, **used):
        tool = {"type": "tool_use", "name": "Bash", "input": {"command": command}}
        message = {"id": f"m{number}", "usage": {"output_tokens": 100} | used, "content": [tool]}
        return json.dumps({"type": "assistant", "message": message})

    lines = [
        step(1, f"task --as developer claim {task}", cache_creation_input_tokens=10_000),
        step(2, "ls", cache_read_input_tokens=10_000),
        step(3, "ls", cache_creation_input_tokens=10_000),
        "{half a line",
    ]
    (folder / "agent-1.jsonl").write_text("\n".join(lines))
    said = started.do("main", "stats")
    # 2 x 12,500 written, 1,000 read, 3 x 500 output
    assert "developer: 28 in 1 runs, 3 steps, starts with 10,000 tokens, cache lost 1 times" in said
    assert f"{task} | 1 | - | 0 | 0 | 28 | 28" in said
    assert "small (up to 4 criteria): 1 tasks, 28 units per criterion" in said
