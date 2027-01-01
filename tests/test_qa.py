"""Verifies section 10 of the design: one QA queue, and nothing falls through the cracks."""

import subprocess
from pathlib import Path

import pytest
from conftest import COMMAND, git, write

from task import store

SCRIPT = "#!/bin/sh\n# Covers {} AC-1\ntrue\n"


def in_develop(project):
    return git(project.root, "ls-tree", "-r", "--name-only", "develop").splitlines()


@pytest.fixture
def in_qa(reviewed):
    """The group test, claimed."""
    reviewed.scenarios_written(reviewed.the_task)
    entry = reviewed.entry("test")
    reviewed.do("qa", "claim", entry)
    return entry


def second_group(project):
    """Another finished group, up to the point where QA may take it."""
    other = project.routed(project.the_epic, "Other", group="two")
    project.reviewed(other)
    project.scenarios_written(other)
    return other


def test_routing_puts_scenarios_in_the_queue(started):
    assert started.entry("scenarios") in started.do("qa", "next")


def test_scenarios_wait_until_the_whole_group_is_analysed(started):
    late = started.task(started.the_epic, "Late")
    assert late in started.refuse("qa", "claim", started.entry("scenarios"))


def test_scenarios_must_cover_every_criterion(started):
    entry = started.entry("scenarios")
    started.do("qa", "claim", entry)
    write(started.worktree(entry), {"qa/scenarios/log.md": "Append something\n"})
    assert f"{started.the_task} AC-1" in started.refuse("qa", "submit", entry)


def test_qa_may_change_only_scenarios(started):
    entry = started.entry("scenarios")
    started.do("qa", "claim", entry)
    write(started.worktree(entry), {"src/log.sh": "true\n"})
    assert "src/log.sh" in started.refuse("qa", "submit", entry)


def test_written_scenarios_join_the_group(started):
    entry = started.entry("scenarios")
    started.scenarios_written(started.the_task)
    assert started.status(entry) == "Done"
    assert f"qa/scenarios/{entry}.md" in git(
        started.root, "ls-tree", "-r", "--name-only", "group/log"
    )


def test_scenario_scripts_are_linted_before_review(started):
    entry = started.entry("scenarios")
    started.do("qa", "claim", entry)
    folder = started.worktree(entry)
    settings = Path(started.root, "factory.toml")
    text = settings.read_text()
    settings.write_text(text.replace("[commands]", '[commands]\nlint = "echo unused; false"'))
    write(folder, {"qa/scenarios/log.sh": SCRIPT.format(started.the_task)})
    assert "unused" in started.refuse("qa", "submit", entry)
    settings.write_text(text.replace("[commands]", '[commands]\nlint = "true"'))
    started.do("qa", "submit", entry)
    assert "lint passed" in started.do("reviewer", "show", entry)


def test_scenario_scripts_are_reviewed_like_other_code(started):
    entry = started.entry("scenarios")
    for step in ("return", "pass"):
        started.do("qa", "claim", entry)
        text = SCRIPT.format(started.the_task) + f"# {step}\n"
        write(started.worktree(entry), {"qa/scenarios/log.sh": text})
        started.do("qa", "submit", entry)
        assert started.status(entry) == "Ready for Review"
        started.do("reviewer", "claim", entry)
        if step == "return":
            started.do("reviewer", "return", entry, "--to", "dev", "--blocking", "x")
            assert started.status(entry) == "Ready for QA"
    started.do("reviewer", "pass", entry)
    assert started.status(entry) == "Done"


def test_a_group_is_not_tested_without_scenarios(reviewed):
    assert "scenarios" in reviewed.refuse("qa", "claim", reviewed.entry("test"))


def test_a_group_waits_for_all_its_tasks(started):
    started.scenarios_written(started.the_task)
    assert started.the_task in started.refuse("qa", "claim", started.entry("test"))


def test_a_task_added_later_needs_scenarios_of_its_own(started):
    started.scenarios_written(started.the_task)
    late = started.routed(started.the_epic, "Late")
    started.scenarios_written(late)
    started.reviewed(started.the_task)
    started.reviewed(late)
    started.do("qa", "claim", started.entry("test"))


def test_a_group_is_claimed_as_one_entry(reviewed):
    reviewed.scenarios_written(reviewed.the_task)
    entry = reviewed.entry("test")
    assert entry in reviewed.refuse("qa", "claim", reviewed.the_task)
    reviewed.do("qa", "claim", entry)
    assert reviewed.status(reviewed.the_task) == "In QA"


def test_a_passed_group_joins_develop(reviewed, in_qa):
    reviewed.do("qa", "pass", in_qa, "--note", "all scenarios passed")
    assert reviewed.status(reviewed.the_task) == "Done"
    assert reviewed.status(in_qa) == "Done"
    assert f"src/{reviewed.the_task}.sh" in in_develop(reviewed)
    assert not reviewed.worktree(reviewed.the_task).exists()


def test_a_failed_group_returns_the_task_at_fault(reviewed, in_qa):
    task = reviewed.the_task
    reviewed.do("qa", "return", task, "--to", "dev", "--blocking", "AC-1 fails on empty input")
    assert reviewed.status(task) == "Ready for Dev"
    assert reviewed.status(in_qa) == "Ready for QA"
    assert f"src/{task}.sh" not in in_develop(reviewed)
    reviewed.refuse("qa", "claim", in_qa)
    reviewed.do("developer", "claim", task)
    write(reviewed.worktree(task), {"src/fix.sh": "true\n"})
    reviewed.do("developer", "submit", task)
    reviewed.do("reviewer", "claim", task)
    reviewed.do("reviewer", "pass", task)
    reviewed.do("qa", "claim", in_qa)
    assert (reviewed.worktree(in_qa) / "src/fix.sh").exists()


def test_giving_the_test_back_frees_its_tasks(reviewed, in_qa):
    reviewed.do("qa", "unclaim", in_qa, "--note", "the environment is broken")
    assert reviewed.status(reviewed.the_task) == "Ready for QA"
    reviewed.do("qa", "claim", in_qa)


def test_a_group_is_tested_together_with_develop(reviewed):
    other = second_group(reviewed)
    reviewed.scenarios_written(reviewed.the_task)
    first, second = (i for i in reviewed.do("qa", "next").splitlines() if "Test group" in i)
    reviewed.do("qa", "claim", first.split()[0])
    reviewed.do("qa", "claim", second.split()[0])
    reviewed.do("qa", "pass", first.split()[0])
    # The second group was tested without the first one, so that test no longer counts.
    assert "repeat the test" in reviewed.refuse("qa", "pass", second.split()[0])
    assert reviewed.status(second.split()[0]) == "Ready for QA"
    reviewed.do("qa", "claim", second.split()[0])
    reviewed.do("qa", "pass", second.split()[0])
    assert {f"src/{reviewed.the_task}.sh", f"src/{other}.sh"} <= set(in_develop(reviewed))


def test_a_conflict_with_develop_cannot_pass(reviewed):
    reviewed.scenarios_written(reviewed.the_task)
    git(reviewed.root, "checkout", "-q", "develop")
    write(reviewed.root, {f"src/{reviewed.the_task}.sh": "false\n"})
    entry = reviewed.entry("test")
    assert f"src/{reviewed.the_task}.sh" in reviewed.refuse("qa", "claim", entry)
    assert reviewed.status(entry) == "Ready for QA"
    assert reviewed.status(reviewed.the_task) == "Ready for QA"
    reviewed.refuse("qa", "pass", entry)


@pytest.mark.parametrize("sound", [True, False])
def test_a_conflict_settled_by_hand_is_checked_before_the_test(reviewed, sound):
    reviewed.scenarios_written(reviewed.the_task)
    write(reviewed.root, {f"src/{reviewed.the_task}.sh": "false\n"})
    entry = reviewed.entry("test")
    reviewed.refuse("qa", "claim", entry)
    place = reviewed.worktree(entry)
    subprocess.run(["git", "merge", "-q", "develop"], cwd=place, check=False, capture_output=True)
    settled = {f"src/{reviewed.the_task}.sh": "true\n"}
    write(place, settled if sound else settled | {"tests/test_joined.sh": "echo broken; false\n"})
    said = reviewed.do("qa", "claim", entry)
    if sound:
        reviewed.do("qa", "pass", entry)
    else:
        assert "broken" in said
        reviewed.refuse("qa", "pass", entry)


def test_a_finished_group_takes_no_more_tasks(reviewed, in_qa):
    reviewed.do("qa", "pass", in_qa)
    late = reviewed.task(reviewed.the_epic, "Late")
    reviewed.do("developer", "claim", late)
    reviewed.do("developer", "edit", late, "--scope", "src", "--example", "1 -> 2")
    assert "group" in reviewed.refuse("developer", "route", late, "dev")


def test_a_finished_epic_gets_a_regression_test_and_closes(reviewed, in_qa):
    reviewed.do("qa", "pass", in_qa)
    assert reviewed.status(reviewed.the_epic) == "Open"
    entry = reviewed.entry("regression")
    reviewed.do("qa", "claim", entry)
    reviewed.do("qa", "pass", entry)
    assert reviewed.status(reviewed.the_epic) == "Done"


def test_a_defect_found_in_regression_becomes_a_task(reviewed, in_qa):
    reviewed.do("qa", "pass", in_qa)
    entry = reviewed.entry("regression")
    reviewed.do("qa", "claim", entry)
    said = reviewed.do("qa", "return", entry, "--blocking", "the log is lost on restart")
    defect = said.split()[-1]
    assert reviewed.status(defect) == "Draft"
    assert defect in reviewed.refuse("qa", "claim", entry)
    reviewed.do("main", "cancel", defect, "--note", "not a defect")
    reviewed.do("qa", "claim", entry)


def test_qa_adds_only_scenario_work_that_says_what_it_is_for(reviewed):
    reviewed.refuse("qa", "add", "Better scenarios")
    entry = reviewed.do("qa", "add", "Wrong input", "--about", f"{reviewed.the_task} AC-1")
    assert reviewed.status(entry) == "Ready for QA"
    reviewed.do("qa", "claim", entry)
    write(reviewed.worktree(entry), {"qa/scenarios/wrong.md": "wrong input\n"})
    reviewed.do("qa", "submit", entry)
    assert "qa/scenarios/wrong.md" in in_develop(reviewed)


def test_the_queue_starts_with_what_is_closest_to_develop(reviewed):
    upkeep = reviewed.do("qa", "add", "Wrong input", "--about", "AC-1")
    reviewed.scenarios_written(reviewed.the_task)
    test = reviewed.entry("test")
    reviewed.routed(reviewed.the_epic, "Other", group="two")
    queue = [line.split()[0] for line in reviewed.do("qa", "next").splitlines()][:3]
    assert queue == [test, reviewed.entry("scenarios"), upkeep]


def test_a_split_task_closes_with_its_last_subtask(project):
    epic = project.epic()
    parent = project.task(epic, "Replication")
    project.do("developer", "claim", parent)
    child = project.do("developer", "add", "Send", "--parent", parent, "--covers", "AC-1")
    project.do("developer", "split", parent)
    project.do("developer", "claim", child)
    project.do("developer", "edit", child, "--scope", "src", "--example", "1 -> 2")
    project.do("developer", "route", child, "dev")
    project.do("main", "sprint", "plan", "Log", "--try", "x", "--group", "log")
    project.reviewed(child)
    project.tested(child)
    assert project.status(parent) == "Done"


def test_joined_work_cannot_be_cancelled(reviewed):
    assert "joined" in reviewed.refuse("main", "cancel", reviewed.the_task, "--note", "x")


def test_cancelling_a_whole_group_leaves_nothing_in_the_queue(started):
    started.do("main", "cancel", started.the_task, "--note", "not needed")
    assert started.do("qa", "next") == "nothing is ready"


def test_two_authors_fill_the_queue_only_once(project):
    epic = project.epic()
    waiting = [project.task(epic, title) for title in ("One", "Two")]
    for task_id in waiting:
        project.do("developer", "claim", task_id)
        project.do("developer", "edit", task_id, "--scope", "src", "--example", "1 -> 2")
    routes = [
        subprocess.Popen(
            [COMMAND, "--as", "developer", "route", task_id, "dev"], stdout=subprocess.DEVNULL
        )
        for task_id in waiting
    ]
    assert [route.wait() for route in routes] == [0, 0]
    kinds = [item.meta["qa"] for item in store.load().values() if item.meta.get("qa")]
    assert sorted(kinds) == ["scenarios", "test"]


def test_moving_the_last_task_out_of_a_group_clears_its_queue(started):
    test = started.entry("test")
    started.do("developer", "claim", started.the_task)
    started.do(
        "developer", "return", started.the_task, "--to", "analysis", "--blocking", "wrong group"
    )
    started.do("developer", "claim", started.the_task)
    started.do("developer", "edit", started.the_task, "--group", "other")
    assert started.status(test) == "Cancelled"


def test_a_repeated_defect_is_a_defect_too(reviewed, in_qa):
    reviewed.do("qa", "pass", in_qa)
    entry = reviewed.entry("regression")
    reviewed.do("qa", "claim", entry)
    said = reviewed.do("qa", "return", entry, "--repeat", "still lost on restart")
    assert reviewed.status(said.split()[-1]) == "Draft"


def test_finishing_from_inside_the_worktree_that_is_removed(started, monkeypatch):
    """Agents run `task` in the folder that `claim` printed, and it is gone afterwards."""
    entry = started.entry("scenarios")
    started.do("qa", "claim", entry)
    text = f"Covers {started.the_task} AC-1\n"
    write(started.worktree(entry), {"qa/scenarios/append.md": text})
    monkeypatch.chdir(started.worktree(entry))
    said = started.do("qa", "submit", entry)
    assert not started.worktree(entry).exists()
    assert str(started.root) in said
    assert started.status(entry) == "Done"


def test_an_entry_shows_what_has_to_be_covered(started):
    said = started.do("qa", "show", started.entry("scenarios"))
    assert started.the_task in said
    assert "AC-1: works" in said


def test_an_epic_shows_its_tasks(started):
    epic = store.load()[started.the_task].parent
    assert started.the_task in started.do("main", "show", epic)


def test_the_regression_test_shows_the_epics_success_criteria(project):
    epic = project.do("main", "add", "Log", "--epic", "--ac", "survives a power cut")
    task = project.routed(epic)
    project.reviewed(task)
    project.tested(task)
    said = project.do("qa", "show", project.entry("regression"))
    assert "survives a power cut" in said


def test_documents_that_changed_during_a_test_do_not_undo_it(reviewed, in_qa):
    write(reviewed.root, {"docs/notes.md": "decided today\n"})
    reviewed.do("qa", "pass", in_qa)
    files = set(in_develop(reviewed))
    assert {f"src/{reviewed.the_task}.sh", "docs/notes.md"} <= files


def test_scenarios_are_returned_to_their_author(reviewed):
    entry = reviewed.entry("scenarios")
    reviewed.do("qa", "claim", entry)
    text = f"Covers {reviewed.the_task} AC-1\n"
    write(reviewed.worktree(entry), {"qa/scenarios/a.md": text, "qa/scenarios/a.sh": "true\n"})
    reviewed.do("qa", "submit", entry)
    reviewed.do("reviewer", "claim", entry)
    reviewed.do("reviewer", "return", entry, "--blocking", "the script can't fail")
    assert reviewed.status(entry) == "Ready for QA"
    reviewed.do("qa", "claim", entry)
    assert "nothing was committed" in reviewed.refuse("qa", "submit", entry)
