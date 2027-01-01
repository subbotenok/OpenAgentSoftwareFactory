"""Verifies section 3 of the design, "Stages": layout, MVP, full, polish."""

import pytest


def test_every_role_sees_the_stage_of_the_epic(project):
    epic = project.epic()
    new = project.task(epic)
    project.do("main", "edit", epic, "--stage", "mvp")
    said = project.do("developer", "show", new)
    assert "Stage: mvp" in said
    assert "normal way" in said


def test_a_stage_of_its_own_goes_before_that_of_the_epic(project):
    epic = project.epic()
    project.do("main", "edit", epic, "--stage", "mvp")
    new = project.task(epic, "Append", "--stage", "polish")
    said = project.do("main", "show", new)
    assert "Stage: polish" in said
    assert "mvp" not in said


def test_without_a_stage_nothing_is_said(project):
    assert "Stage" not in project.do("main", "show", project.task(project.epic()))


def test_nothing_is_built_before_the_user_has_seen_the_layout(project):
    epic = project.epic()
    project.do("main", "edit", epic, "--stage", "layout")
    new = project.task(epic)
    project.do("developer", "claim", new)
    project.do("developer", "edit", new, "--scope", "src", "--example", "1 -> 2")
    assert "layout" in project.refuse("developer", "route", new, "dev")
    project.do("main", "edit", epic, "--stage", "mvp")
    project.do("developer", "route", new, "dev")
    assert project.status(new) == "Ready for Dev"


def test_an_unknown_stage_is_refused(project):
    epic = project.epic()
    with pytest.raises(SystemExit):
        project.do("main", "edit", epic, "--stage", "gold")
