"""Verifies section 12 of the design: sprints limit development, not analysis."""

import pytest


@pytest.fixture
def ready(project):
    new = project.task(project.epic())
    project.do("architect", "claim", new)
    project.do("architect", "edit", new, "--scope", "src")
    project.do("architect", "route", new, "dev")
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


def test_unfinished_tasks_are_never_carried_over_silently(project, ready):
    plan(project, "log")
    assert ready in project.refuse("main", "sprint", "close")
    project.do("main", "sprint", "close", "--unfinished", "moves to the next sprint")
    plan(project, "log")
