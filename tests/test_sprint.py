"""Verifies section 12 of the design: sprints limit development, not analysis."""

from datetime import UTC, datetime, timedelta

import pytest

from task import sprint, store


@pytest.fixture
def ready(project):
    new = project.task(project.epic())
    project.do("developer", "claim", new)
    project.do("developer", "edit", new, "--scope", "src", "--example", "1 -> 2")
    project.do("developer", "route", new, "dev")
    return new


def plan(project, *groups):
    chosen = [word for group in groups for word in ("--group", group)]
    return project.do("main", "sprint", "plan", "Log works", "--try", "append one", *chosen)


def test_development_waits_for_a_sprint(project, ready):
    assert "sprint" in project.refuse("developer", "claim", ready)
    plan(project, "log")
    project.do("developer", "claim", ready)


def test_only_one_sprint_is_open(project, ready):  # noqa: ARG001
    plan(project, "log")
    project.refuse("main", "sprint", "plan", "More", "--try", "x", "--group", "log")


def test_a_sprint_needs_known_groups(project):
    assert "typo" in project.refuse(
        "main", "sprint", "plan", "More", "--try", "x", "--group", "typo"
    )


def later(project, minutes):  # noqa: ARG001 - it needs the project's folder
    """As if the sprint had begun that long ago."""
    began = datetime.now(UTC) - timedelta(minutes=minutes)
    store.change(sprint.current(store.load()), began=began.isoformat())


def worked(project, task_id):
    project.do("developer", "claim", task_id)
    began = datetime.now(UTC) - timedelta(minutes=30)
    store.change(store.load()[task_id], since=began.isoformat())


def test_a_task_not_begun_moves_to_the_next_sprint(project, ready):
    plan(project, "log")
    assert ready in project.do("main", "sprint", "close")
    other = project.task(project.epic(), group="other")
    project.do("main", "sprint", "plan", "More", "--try", "x", "--group", "other")
    project.do("developer", "claim", ready)
    assert other


def test_a_begun_task_is_partially_complete_and_goes_to_analysis(project, ready):
    plan(project, "log")
    worked(project, ready)
    assert "still at work" in project.refuse("main", "sprint", "close")
    project.do("developer", "unclaim", ready, "--note", "half of it")
    assert "say why" in project.refuse("main", "sprint", "close")
    project.do("main", "sprint", "close", "--partly", ready, "two screens in one task")
    assert project.status(ready) == "TODO"
    assert "two screens in one task" in project.do("main", "show", ready)


def test_a_sprint_ends_after_its_time(project, ready):
    plan(project, "log")
    assert "minutes left" in project.do("main", "board")
    later(project, 121)
    assert "time is over" in project.do("main", "next")
    assert "time is over" in project.refuse("developer", "claim", ready)
    assert "time is over" in project.do("main", "wait")


def test_work_in_hand_can_be_handed_in_after_the_time(project, ready):
    plan(project, "log")
    project.do("developer", "claim", ready)
    later(project, 121)
    project.do("developer", "unclaim", ready, "--note", "x")


def test_every_agent_reads_the_goal_of_the_sprint(project, ready):
    plan(project, "log")
    assert "Goal of the sprint: Log works" in project.do("developer", "show", ready)
