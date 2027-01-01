"""Verifies section 8 of the design: one author from the analysis to the finished work."""

import pytest
from conftest import write

from task import store, waiting


@pytest.fixture(autouse=True)
def quick(monkeypatch):
    monkeypatch.setattr(waiting, "ONE_WAIT", 0)
    monkeypatch.setattr(waiting, "PAUSE", 0)


@pytest.fixture
def sprinting(started):
    """The group is in a sprint, so a task routed now can begin."""
    return started


def analysed(project, *extra, lead="developer", scope="src"):
    new = project.task(project.the_epic, "Count", *extra)
    project.do(lead, "claim", new)
    project.do(lead, "edit", new, "--scope", scope, "--example", "two marks -> 2")
    return new


def guard(project, *places):
    text = (project.root / "factory.toml").read_text()
    listed = ", ".join(f'"{place}"' for place in places)
    settings = text.replace("[paths]", f"[paths]\nguarded = [{listed}]")
    write(project.root, {"factory.toml": settings})


def test_whoever_analyses_goes_on_with_the_code(sprinting):
    new = analysed(sprinting)
    said = sprinting.do("developer", "route", new, "dev")
    assert "work in" in said
    assert sprinting.status(new) == "In Progress"
    assert new not in sprinting.do("main", "next")


def test_what_cannot_begin_yet_waits_for_anyone(project):
    project.the_epic = project.epic()
    new = analysed(project)
    assert "not in the current sprint" in project.do("developer", "route", new, "dev")
    assert project.status(new) == "Ready for Dev"


def test_no_analysis_is_offered_that_would_have_to_stop(sprinting):
    first = sprinting.the_task
    later = sprinting.task(sprinting.the_epic, "Later", "--depends", first)
    other = sprinting.task(sprinting.the_epic, "Other", group="next")
    offered = sprinting.do("main", "next")
    assert later not in offered
    assert other not in offered
    board = sprinting.do("main", "board")
    assert f"waits for {first}" in board
    assert "group next is not in the current sprint" in board
    sprinting.reviewed(first)
    assert later in sprinting.do("main", "next")
    sprinting.do("developer", "claim", other)  # on purpose it is still possible


def test_the_author_gets_the_task_back_from_the_tests(sprinting):
    new = analysed(sprinting, scope="tests")
    assert "wait" in sprinting.do("developer", "route", new, "tdd")
    assert "still waiting" in sprinting.do("developer", "wait", new)
    sprinting.do("tdd", "claim", new)
    write(sprinting.worktree(new), {"tests/test_new.sh": f"# {new} AC-1, EX-1\nexit 1\n"})
    sprinting.do("tdd", "submit", new, "--note", "nothing counts yet")
    assert new not in sprinting.do("main", "next")
    assert "is yours" in sprinting.do("developer", "wait", new)
    assert sprinting.status(new) == "In Progress"


def test_the_roles_lead_side_by_side(sprinting):
    design = sprinting.task(sprinting.the_epic, "Format", "--author", "architect")
    machine = sprinting.task(sprinting.the_epic, "Image", "--author", "devops")
    offered = sprinting.do("main", "next")
    assert f"{design}  architect" in offered
    assert f"{machine}  devops" in offered
    assert "architect" in sprinting.refuse("developer", "claim", design)
    sprinting.do("architect", "claim", design)
    assert "architect" in sprinting.refuse("developer", "route", design, "dev")
    assert "architect" in sprinting.refuse("developer", "edit", design, "--scope", "x")


def test_a_task_for_another_role_is_passed_on_during_analysis(sprinting):
    new = analysed(sprinting)
    assert "end" in sprinting.do("developer", "edit", new, "--author", "devops")
    assert sprinting.status(new) == "TODO"
    sprinting.do("devops", "claim", new)


def test_guarded_places_need_tests_by_somebody_else(sprinting):
    guard(sprinting, "src/log")
    for scope in ("src/log/store.py", "src"):
        new = analysed(sprinting, scope=scope)
        assert "guarded" in sprinting.refuse("developer", "route", new, "dev")
    sprinting.do("developer", "route", new, "tdd")


def test_a_guarded_place_is_not_added_later(sprinting):
    guard(sprinting, "src/log")
    new = analysed(sprinting, scope="src/page")
    sprinting.do("developer", "route", new, "dev")
    more = ("correct", new, "--note", "needed", "--scope")
    assert "guarded" in sprinting.refuse("developer", *more, "src/log/store.py")
    sprinting.do("developer", *more, "src/text")


def test_everyone_reads_the_words_of_the_user(sprinting):
    epic = sprinting.the_epic
    sprinting.do("main", "edit", epic, "--words", "as in the prototype")
    new = sprinting.task(epic, "Page", "--words", "no colours")
    for role in ("developer", "reviewer", "qa"):
        said = sprinting.do(role, "show", new)
        assert said.index("as in the prototype") < said.index("no colours")
    sprinting.do("developer", "claim", new)
    assert "Main Agent" in sprinting.refuse("developer", "edit", new, "--words", "I think so")


def test_the_first_review_does_not_see_the_reasons_of_the_author(sprinting):
    task = sprinting.the_task
    sprinting.do("developer", "claim", task)
    write(sprinting.worktree(task), {"src/a.sh": "true\n"})
    note = "I read it as a sum\nDoesn't fit: the colour"
    sprinting.do("developer", "submit", task, "--note", note)
    sprinting.do("reviewer", "claim", task)
    said = sprinting.do("reviewer", "show", task)
    assert "as a sum" not in said
    assert "Doesn't fit: the colour" in said
    assert "as a sum" in sprinting.do("main", "show", task)
    sprinting.do("reviewer", "return", task, "--to", "dev", "--blocking", "AC-1 fails")
    assert "as a sum" in sprinting.do("reviewer", "show", task)


def test_the_reviewer_hears_which_old_tests_the_author_changed(sprinting):
    first, second = sprinting.the_task, analysed(sprinting, scope="tests")
    sprinting.reviewed(first, {"tests/test_old.sh": "true\n"})
    sprinting.do("developer", "route", second, "dev")
    files = {"tests/test_old.sh": "true # weaker\n", "tests/test_x.sh": f"# {second} EX-1\ntrue\n"}
    write(sprinting.worktree(second), files)
    sprinting.do("developer", "submit", second)
    said = sprinting.do("reviewer", "show", second)
    assert "changed tests that existed before: tests/test_old.sh" in said
    assert "EX-1: tests/test_x.sh" in said


def test_a_new_decision_takes_the_tests_back_with_it(copy):
    project = copy("tdd")
    task = project.the_task
    project.do("tdd", "claim", task)
    write(project.worktree(task), {"tests/test_new.sh": f"# {task} AC-1\nexit 1\n"})
    project.do("tdd", "submit", task, "--note", "missing")
    project.do("developer", "claim", task)
    decided = ("correct", task, "--note", "decided", "--ex", "EX-1", "1 -> 3")
    assert "--back-to tdd" in project.refuse("main", *decided)
    project.do("main", *decided, "--back-to", "tdd")
    assert project.status(task) == "Ready for TDD"
    assert "EX-1: 1 -> 3" in project.do("tdd", "show", task)
    assert "EX-1 was: 1->2" in project.do("tdd", "show", task)


def test_a_new_decision_takes_the_code_back_with_it(sprinting):
    task = sprinting.the_task
    sprinting.developed(task)
    sprinting.do("main", "correct", task, "--note", "decided", "--ac", "AC-1", "adds them")
    assert sprinting.status(task) == "Ready for Dev"


def test_a_mere_note_is_questioned(sprinting):
    said = sprinting.do("main", "correct", sprinting.the_task, "--note", "it is a sum")
    assert "--ac" in said


def test_the_others_wait_for_their_pattern(sprinting):
    pattern = sprinting.the_task
    others = [sprinting.task(sprinting.the_epic, t, "--like", pattern) for t in ("Two", "Three")]
    assert pattern in sprinting.refuse("developer", "claim", others[0])
    assert "pattern itself" in sprinting.refuse("main", "edit", others[1], "--like", others[0])
    sprinting.reviewed(pattern)
    said = sprinting.do("developer", "wait", pattern)
    assert f"claim {others[0]}" in said
    assert others[0] not in sprinting.do("main", "next")  # who made the pattern goes on
    sprinting.do("developer", "claim", others[0])
    assert others[1] in sprinting.do("main", "next")
    assert f"Build it like: {pattern}" in sprinting.do("developer", "show", others[1])


def test_doubts_about_the_way_bring_another_author(sprinting):
    task = sprinting.the_task
    sprinting.developed(task)
    sprinting.do("reviewer", "claim", task)
    sprinting.do("reviewer", "return", task, "--to", "analysis", "--blocking", "the wrong thing")
    assert "fresh eyes" in sprinting.do("developer", "wait", task)
    assert task in sprinting.do("main", "next")


def test_an_author_answers_questions_about_the_task(sprinting):
    new = analysed(sprinting, scope="tests")
    sprinting.do("developer", "route", new, "tdd")
    sprinting.do("tdd", "claim", new)
    sprinting.do("tdd", "return", new, "--to", "analysis", "--blocking", "AC-1 or EX-1?")
    assert "AC-1 or EX-1?" in sprinting.do("developer", "wait", new)
    assert store.load()[new].status == "In Analysis"


def test_the_figures_show_whether_it_was_understood(sprinting):
    sprinting.do("main", "correct", sprinting.the_task, "--note", "x")
    assert "For each of 1 tasks: 0.0 returns, 1.0 corrections" in sprinting.do("main", "stats")
