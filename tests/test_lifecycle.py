"""Verifies sections 3, 4 and 6 of the design: from idea to development."""

import shutil
import subprocess
import threading

import pytest
from conftest import git, write

from task import store, work
from task.cli import main


def test_draft_waits_for_approval(project):
    new = project.do("main", "add", "Append", "--parent", project.epic(), "--group", "log")
    assert project.status(new) == "Draft"
    project.refuse("architect", "claim", new)


def test_approving_an_epic_approves_its_breakdown(project):
    epic = project.epic()
    new = project.do("main", "add", "Append", "--parent", epic, "--group", "log")
    project.do("main", "approve", epic)
    assert project.status(new) == "TODO"


def test_task_without_an_epic_cannot_be_approved(project):
    new = project.do("developer", "propose", "Log is slow").split(":")[0]
    assert project.status(new) == "Draft"
    assert "epic" in project.refuse("main", "approve", new)


def test_an_item_closed_with_beads_itself_counts_as_cancelled(project):
    new = project.do("developer", "propose", "Log is slow").split(":")[0]
    subprocess.run(["bd", "close", new], check=True, capture_output=True)
    assert project.status(new) == "Cancelled"


def test_criteria_are_numbered(project):
    new = project.task(project.epic(), "Append", "--ac", "second")
    said = project.do("main", "show", new)
    assert "AC-1: Append works" in said
    assert "AC-2: second" in said


def test_architect_claims_and_routes(project):
    new = project.task(project.epic())
    project.do("architect", "claim", new)
    assert project.status(new) == "In Analysis"
    project.do("architect", "edit", new, "--scope", "src")
    project.do("architect", "route", new, "tdd")
    assert project.status(new) == "Ready for TDD"


def test_only_the_right_role_claims(project):
    new = project.task(project.epic())
    assert "architect" in project.refuse("developer", "claim", new)


def test_a_role_may_use_only_its_commands(project):
    new = project.task(project.epic())
    project.do("architect", "claim", new)
    assert "may not" in project.refuse("developer", "route", new, "dev")


def test_route_needs_scope_criteria_and_group(project):
    epic = project.epic()
    new = project.do("main", "add", "Vague", "--parent", epic)
    project.do("main", "approve", new)
    project.do("architect", "claim", new)
    said = project.refuse("architect", "route", new, "dev")
    assert all(word in said for word in ("scope", "criteria", "group"))


def test_route_refuses_an_unknown_requirement(project):
    new = project.task(project.epic(), "Append", "--req", "LOG-9")
    project.do("architect", "claim", new)
    project.do("architect", "edit", new, "--scope", "src")
    assert "LOG-9" in project.refuse("architect", "route", new, "dev")


def test_two_agents_cannot_claim_the_same_task(started, monkeypatch):
    new = started.the_task
    together = threading.Barrier(2)
    load = store.load

    def load_then_wait():
        items = load()
        together.wait()
        return items

    monkeypatch.setattr(store, "load", load_then_wait)
    codes = []
    agents = [
        threading.Thread(target=lambda: codes.append(main(["--as", "developer", "claim", new])))
        for _ in range(2)
    ]
    for agent in agents:
        agent.start()
    for agent in agents:
        agent.join()
    assert sorted(codes) == [0, 1]


def test_the_task_changes_only_before_it_is_routed(started):
    new = started.the_task
    started.refuse("architect", "edit", new, "--ac", "one more")
    started.refuse("main", "edit", new, "--ac", "one more")


def test_a_correction_reaches_a_routed_task(started):
    task, epic = started.the_task, started.the_epic
    first = started.routed(epic, "First", group="other")
    started.do("main", "correct", task, "--note", "the file is called log.sh", "--depends", first)
    shown = started.do("developer", "show", task)
    assert "the file is called log.sh" in shown
    assert first in started.refuse("developer", "claim", task)


def test_a_correction_replaces_a_criterion(started):
    task = started.the_task
    started.do("main", "correct", task, "--note", "English only", "--ac", "AC-1", "It says so")
    shown = started.do("developer", "show", task)
    assert "AC-1: It says so" in shown
    assert "AC-1 was: works" in shown
    refusal = started.refuse("main", "correct", task, "--note", "x", "--ac", "AC-9", "y")
    assert "AC-9" in refusal


def test_only_open_routed_tasks_are_corrected(project):
    new = project.task(project.epic())
    assert "TODO" in project.refuse("main", "correct", new, "--note", "too early")


def test_unclaim_puts_the_task_back_with_a_note(project):
    new = project.routed(project.epic(), to="devops")
    project.do("devops", "claim", new)
    project.do("main", "unclaim", new, "--note", "agent stopped")
    assert project.status(new) == "Ready for DevOps"
    assert "agent stopped" in project.do("main", "show", new)


def test_dependency_outside_the_group_waits_for_develop(project):
    epic = project.epic()
    first = project.routed(epic, "First", group="one")
    second = project.routed(epic, "Second", "--depends", first, group="two")
    assert first in project.refuse("developer", "claim", second)


@pytest.fixture
def two_groups(project):
    """A reviewed task in one group, and one in another that waits for it."""
    epic = project.epic()
    first = project.routed(epic, "First", group="one")
    second = project.routed(epic, "Second", "--depends", first, group="two")
    project.reviewed(first, {"src/shared.sh": "echo one\n"})
    return first, second


def test_brought_work_of_another_group_counts_before_it_is_tested(project, two_groups):
    first, second = two_groups
    assert first in project.refuse("developer", "claim", second)
    project.refuse("developer", "bring", "two", "one")
    project.do("main", "bring", "two", "one")
    project.reviewed(second)
    assert (project.worktree(second) / "src/shared.sh").exists()
    assert "already" in project.do("main", "bring", "two", "one")
    # Untested work must not reach `develop` in the company of the second group.
    test = next(i.id for i in store.load().values() if i.title == "Test group two")
    line = next(line for line in project.do("main", "board").splitlines() if test in line)
    assert f"waits for {first}" in line
    assert "circle" in project.refuse("main", "bring", "one", "two")


def test_a_conflict_between_groups_is_settled_in_a_commit_of_its_own(project, two_groups):
    _, second = two_groups
    other = project.routed(store.load()[second].parent, "Other", group="two")
    project.reviewed(other, {"src/shared.sh": "echo two\n"})
    before = git(project.root, "rev-parse", "group/two")
    assert "src/shared.sh" in project.refuse("main", "bring", "two", "one")
    assert git(project.root, "rev-parse", "group/two") == before
    assert not project.worktree("bring-two").exists()
    git(project.root, "worktree", "add", "-q", "-b", "settled", "../settled", "group/two")
    place = project.root.parent / "settled"
    git(place, "merge", "-q", "-s", "ours", "--no-edit", "group/one")
    project.do("main", "bring", "two", "one", "--commit", "settled")
    assert git(project.root, "rev-parse", "group/two") == git(place, "rev-parse", "HEAD")


def test_work_that_fails_together_is_not_brought(project, two_groups):
    _, second = two_groups
    other = project.routed(store.load()[second].parent, "Other", group="two")
    project.reviewed(other, {"tests/test_alone.sh": "test ! -e src/shared.sh\n"})
    before = git(project.root, "rev-parse", "group/two")
    assert "test failed" in project.refuse("main", "bring", "two", "one")
    assert git(project.root, "rev-parse", "group/two") == before


def test_groups_may_not_wait_for_each_other(project):
    epic = project.epic()
    a = project.routed(epic, "A", group="one")
    b = project.routed(epic, "B", "--depends", a, group="two")
    c = project.task(epic, "C", "--depends", b, group="one")
    project.do("architect", "claim", c)
    project.do("architect", "edit", c, "--scope", "src")
    assert "circle" in project.refuse("architect", "route", c, "dev")


def test_split_needs_every_criterion_covered(project, monkeypatch):
    parent = project.task(project.epic(), "Replication", "--ac", "receives")
    project.do("architect", "claim", parent)
    project.do("architect", "add", "Send", "--parent", parent, "--covers", "AC-1")
    assert "Send" not in project.do("main", "next")  # its Architect routes it too
    assert "AC-2" in project.refuse("architect", "split", parent)
    child = project.do("architect", "add", "Receive", "--parent", parent, "--covers", "AC-2")
    project.do("architect", "edit", child, "--scope", "src/receive.sh")
    project.do("architect", "split", parent)
    assert project.status(parent) == "Split"
    assert project.status(child) == "TODO"
    assert "Receive" not in project.do("main", "next")
    monkeypatch.setattr(work, "ROUTING_MINUTES", 0)
    assert "Receive" in project.do("main", "next")  # its Architect has forgotten it


def test_a_question_reaches_the_user_after_two_architects(project):
    new = project.task(project.epic())
    project.do("architect", "claim", new)
    project.do("architect", "return", new, "--to", "user", "--blocking", "which format?")
    assert project.status(new) == "TODO"
    project.do("architect", "claim", new)
    project.do("architect", "return", new, "--to", "user", "--blocking", "which format?")
    assert project.status(new) == "User Refinement Needed"
    project.do("main", "answer", new, "JSON")
    assert project.status(new) == "TODO"
    assert "JSON" in project.do("main", "show", new)


def test_cancelled_task_no_longer_blocks(project):
    epic = project.epic()
    first = project.routed(epic, "First", group="one")
    second = project.routed(epic, "Second", "--depends", first, group="two")
    project.do("main", "cancel", first, "--note", "not needed")
    assert project.status(first) == "Cancelled"
    project.do("developer", "claim", second)


@pytest.mark.usefixtures("project")
def test_reading_needs_no_role_and_writing_does(capsys):
    assert main(["board"]) == 0
    assert main(["propose", "Something"]) == 1
    assert "--as ROLE" in capsys.readouterr().err


def test_the_board_says_what_a_waiting_entry_waits_for(project):
    task = project.routed(project.epic())
    board = project.do("main", "board").splitlines()
    line = next(line for line in board if "Test group" in line)
    assert f"waits for {task} (Ready for Dev)" in line


def test_the_main_folder_shows_develop(project):
    """The settings and documents that `task` and the Architect read are those of `develop`."""
    assert git(project.root, "branch", "--show-current") == "develop"


def test_a_task_starts_with_the_work_of_the_group_it_depends_on(project):
    epic = project.epic()
    first = project.routed(epic, "First", group="one")
    second = project.routed(epic, "Second", "--depends", first, group="two")
    other = project.routed(epic, "Other", group="two")
    project.reviewed(other)  # the second group has work of its own by now
    project.reviewed(first, {"src/first.sh": "true\n"})
    entry = next(i for i in store.load().values() if i.title == "Write scenarios for group one")
    project.do("qa", "claim", entry.id)
    write(project.worktree(entry.id), {"qa/scenarios/one.md": f"Covers {first} AC-1\n"})
    project.do("qa", "submit", entry.id)
    test = next(i for i in store.load().values() if i.title == "Test group one")
    project.do("qa", "claim", test.id)
    project.do("qa", "pass", test.id)
    project.developed(second)
    assert (project.worktree(second) / "src/first.sh").exists()
    assert (project.worktree(second) / f"src/{other}.sh").exists()


def test_a_proposal_gets_its_epic_when_it_is_approved(project):
    new = project.do("developer", "propose", "Log is slow").split(":")[0]
    epic = project.epic()
    project.do("main", "approve", new, "--parent", epic)
    assert project.status(new) == "TODO"
    assert store.load()[new].parent == epic


def test_about_works_without_a_project(tmp_path, monkeypatch, capsys):
    monkeypatch.chdir(tmp_path)
    assert main(["about"]) == 0
    assert "free of charge" in capsys.readouterr().out


def test_missing_beads_is_explained(project, monkeypatch):
    (project.root / ".git" / "task-list.json").unlink(missing_ok=True)
    git_only = project.root / "only-git"
    git_only.mkdir()
    (git_only / "git").symlink_to(shutil.which("git"))
    monkeypatch.setenv("PATH", str(git_only))
    assert "setup-factory" in project.refuse("main", "board")


def test_ids_can_have_a_chosen_prefix(tmp_path, monkeypatch, capsys):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    write(tmp_path, {"factory.toml": ""})
    monkeypatch.chdir(tmp_path)
    assert main(["init", "--prefix", "fbc"]) == 0
    assert main(["--as", "main", "add", "Epic", "--epic"]) == 0
    assert capsys.readouterr().out.splitlines()[-1].startswith("fbc-")
