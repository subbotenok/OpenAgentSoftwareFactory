"""Verifies section 6 of the design: what comes back or takes too long goes to the Architect."""

from datetime import UTC, datetime, timedelta

import pytest
from conftest import write

from task import store


@pytest.fixture
def in_progress(started):
    started.do("developer", "claim", started.the_task)
    return started.the_task


def worked(task_id, minutes):
    """As if the one who has the task had taken it that long ago."""
    began = datetime.now(UTC) - timedelta(minutes=minutes)
    store.change(store.load()[task_id], since=began.isoformat())


def test_long_work_is_named(started, in_progress):
    assert "too long" not in started.do("main", "board")
    worked(in_progress, 200)
    for command in ("board", "next"):
        said = started.do("main", command)
        assert "took 200 minutes of work" in said
        assert "--to architect" in said


def test_main_waits_no_longer_than_until_a_task_takes_too_long(started, in_progress):
    worked(in_progress, 200)
    said = started.do("main", "wait")
    assert said.startswith("too long:")
    assert in_progress in said


def test_main_can_give_a_task_in_work_to_the_architect(started, in_progress):
    started.do("main", "return", in_progress, "--to", "architect", "--blocking", "too large")
    assert started.status(in_progress) == "TODO"
    write(started.worktree(in_progress), {"src/late.sh": "true\n"})
    started.refuse("developer", "submit", in_progress)


def test_main_can_give_a_waiting_task_to_the_architect(started):
    started.do("main", "return", started.the_task, "--to", "architect", "--blocking", "too large")
    assert started.status(started.the_task) == "TODO"


def test_after_long_work_the_first_return_goes_to_the_architect(started, in_progress):
    worked(in_progress, 200)
    write(started.worktree(in_progress), {"src/one.sh": "true\n"})
    started.do("developer", "submit", in_progress)
    started.do("reviewer", "claim", in_progress)
    started.do("reviewer", "return", in_progress, "--to", "dev", "--blocking", "AC-1 fails")
    assert started.status(in_progress) == "TODO"
    started.do("architect", "claim", in_progress)
    started.do("architect", "route", in_progress, "dev")
    assert "took" not in started.do("main", "next")


def test_time_in_a_queue_is_not_work(started, in_progress):
    worked(in_progress, 30)
    started.do("developer", "unclaim", in_progress, "--note", "x")
    worked(in_progress, 1000)
    assert "30 minutes of work" in started.do("main", "show", in_progress)


def test_the_limits_can_be_switched_off(started, in_progress):
    write(
        started.root,
        {"factory.toml": (started.root / "factory.toml").read_text()
         + "[limits]\nreturns = 0\nwork_minutes = 0\n"},
    )  # fmt: skip
    worked(in_progress, 1000)
    assert "took" not in started.do("main", "board")


def test_main_looks_at_a_task_when_half_its_time_is_gone(started, in_progress):
    assert "worth doing" not in started.do("main", "board")
    worked(in_progress, 35)
    assert "worth doing" in started.do("main", "board")
    said = started.do("main", "wait")
    assert said.startswith("review:")
    assert in_progress in said
    worked(in_progress, 65)  # looked at once, and named again at the limit
    assert started.do("main", "wait").startswith("too long:")


def test_main_looks_at_a_task_that_came_back(started, in_progress):
    write(started.worktree(in_progress), {"src/one.sh": "true\n"})
    started.do("developer", "submit", in_progress)
    started.do("reviewer", "claim", in_progress)
    started.do("reviewer", "return", in_progress, "--to", "dev", "--blocking", "AC-1 fails")
    started.do("developer", "claim", in_progress)
    assert started.do("main", "wait").startswith("review:")
