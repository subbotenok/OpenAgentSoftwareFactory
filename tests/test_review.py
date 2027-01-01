"""Verifies sections 5, 6, 7 and 11 of the design: review, returns, joining and holds."""

import pytest
from conftest import git, write


@pytest.fixture
def in_review(started):
    new = started.the_task
    started.developed(new)
    started.do("reviewer", "claim", new)
    return new


def again(started, task_id, *finding, role="developer"):
    """One more round: fix something, submit, and get it returned."""
    started.do(role, "claim", task_id)
    folder = started.worktree(task_id)
    rounds = len(git(folder, "log", "--oneline").splitlines())
    write(folder, {"src/round.sh": f"echo {rounds}\n"})
    started.do(role, "submit", task_id)
    started.do("reviewer", "claim", task_id)
    return started.do("reviewer", "return", task_id, "--to", "dev", *finding)


def test_a_passed_task_joins_its_group(started, in_review):
    started.do("reviewer", "pass", in_review, "--minor", "a name says nothing")
    assert started.status(in_review) == "Ready for QA"
    assert f"src/{in_review}.sh" in git(started.root, "ls-tree", "-r", "--name-only", "group/log")
    assert "a name says nothing" in started.do("main", "show", in_review)


def test_a_dependent_task_starts_after_the_join(started):
    first = started.the_task
    second = started.routed(started.the_epic, "Second", "--depends", first)
    started.refuse("developer", "claim", second)
    started.reviewed(first)
    started.do("developer", "claim", second)
    assert (started.worktree(second) / f"src/{first}.sh").exists()


def test_a_review_counts_only_for_the_submitted_commit(started, in_review):
    write(started.worktree(in_review), {"src/late.sh": "true\n"})
    assert "submitted" in started.refuse("reviewer", "pass", in_review)


def test_a_return_needs_a_blocking_finding(started, in_review):
    started.refuse("reviewer", "return", in_review, "--to", "dev", "--minor", "a name")


def test_a_conflict_with_the_group_returns_the_task(started):
    ours, theirs = started.the_task, started.routed(started.the_epic, "Theirs")
    started.do("developer", "claim", ours)
    started.do("developer", "claim", theirs)
    for task_id in (ours, theirs):
        write(started.worktree(task_id), {"src/log.sh": f"echo {task_id}\n"})
        started.do("developer", "submit", task_id)
        started.do("reviewer", "claim", task_id)
    started.do("reviewer", "pass", ours)
    assert "src/log.sh" in started.do("reviewer", "pass", theirs)
    assert started.status(theirs) == "Ready for Dev"
    assert git(started.worktree(theirs), "status", "--porcelain") == ""


def test_tests_that_break_in_the_group_return_the_task(started):
    ours, theirs = started.the_task, started.routed(started.the_epic, "Theirs")
    started.do("developer", "claim", theirs)
    write(started.worktree(theirs), {"tests/test_one.sh": "test $(ls src | wc -l) -lt 2\n"})
    write(started.worktree(theirs), {"src/theirs.sh": "true\n"})
    started.do("developer", "submit", theirs)
    started.reviewed(ours)
    before = git(started.root, "rev-parse", "group/log")
    started.do("reviewer", "claim", theirs)
    started.do("reviewer", "pass", theirs)
    assert started.status(theirs) == "Ready for Dev"
    assert git(started.root, "rev-parse", "group/log") == before


def test_the_second_return_leads_to_a_new_analysis(started, in_review):
    """The way is wrong then, not only the last repair."""
    started.do("reviewer", "return", in_review, "--to", "dev", "--blocking", "AC-1 fails")
    assert "sonnet" in started.do("main", "next")
    said = again(started, in_review, "--blocking", "something new")
    assert "came back 2 times" in said
    assert started.status(in_review) == "TODO"
    assert "came back 2 times" in started.do("main", "show", in_review)


def test_after_a_new_analysis_a_stronger_model_gets_the_full_measure_again(started, in_review):
    started.do("reviewer", "return", in_review, "--to", "dev", "--blocking", "one")
    again(started, in_review, "--blocking", "two")
    started.do("developer", "claim", in_review)
    started.do("developer", "route", in_review, "dev")
    started.do("developer", "unclaim", in_review, "--note", "for another agent")
    assert "opus" in started.do("main", "next")
    again(started, in_review, "--blocking", "three")
    assert started.status(in_review) == "Ready for Dev"
    again(started, in_review, "--blocking", "four")
    assert started.status(in_review) == "TODO"


def test_a_repeated_finding_climbs_to_the_user(started, in_review):
    started.do("reviewer", "return", in_review, "--to", "dev", "--blocking", "AC-1 fails")
    for _ in range(2):
        again(started, in_review, "--repeat", "AC-1 fails")
        if started.status(in_review) == "TODO":
            started.do("developer", "claim", in_review)
            started.do("developer", "route", in_review, "dev")
            started.do("developer", "unclaim", in_review, "--note", "for another agent")
    again(started, in_review, "--repeat", "AC-1 fails")
    assert started.status(in_review) == "User Refinement Needed"


def test_devops_work_returns_to_devops(started):
    new = started.routed(started.the_epic, "Append", "--author", "devops", lead="devops")
    started.developed(new, role="devops")
    started.do("reviewer", "claim", new)
    started.do("reviewer", "return", new, "--to", "dev", "--blocking", "x")
    assert started.status(new) == "Ready for DevOps"


def test_a_task_without_tdd_gets_its_tests_corrected_by_the_developer(started, in_review):
    started.do("reviewer", "return", in_review, "--to", "tdd", "--blocking", "no real test")
    assert started.status(in_review) == "Ready for Dev"


# --- On Hold ---


def held(started, until):
    new = started.the_task
    started.do("developer", "claim", new)
    started.do(
        "developer", "hold", new,
        "--reason", "format undecided", "--until", until, "--why", "the user is asked",
    )  # fmt: skip
    return new


@pytest.mark.parametrize("missing", ["--reason", "--until", "--why"])
def test_a_hold_needs_all_its_reasons(started, missing):
    new = started.the_task
    started.do("developer", "claim", new)
    given = {"--reason": "x", "--until": "date:2030-01-01", "--why": "x"}
    del given[missing]
    with pytest.raises(SystemExit):
        started.attempt("developer", "hold", new, *(w for pair in given.items() for w in pair))


def test_a_hold_needs_a_condition_that_can_be_checked(started):
    new = started.the_task
    started.do("developer", "claim", new)
    for until in ("someday", "date:soon", "task:nothing", "command:"):
        started.refuse("developer", "hold", new, "--reason", "x", "--until", until, "--why", "x")


def test_main_ends_a_hold_whose_condition_became_pointless(started):
    task = held(started, "date:2099-01-01")
    assert "--note" in started.refuse("main", "resume", task)
    started.refuse("developer", "resume", task, "--note", "I think so")
    started.do("main", "resume", task, "--note", "not needed any more")


def test_a_hold_resumes_to_its_queue_when_the_condition_is_met(started):
    new = held(started, "command:test -e ready")
    assert started.status(new) == "On Hold"
    assert "waiting" in started.do("main", "holds")
    started.refuse("main", "resume", new)
    (started.root / "ready").touch()
    assert "met" in started.do("main", "holds")
    started.do("main", "resume", new)
    assert started.status(new) == "Ready for Dev"


@pytest.mark.parametrize(
    ("until", "state"), [("date:2020-01-01", "met"), ("date:2999-01-01", "waiting")]
)
def test_a_hold_until_a_date(started, until, state):
    held(started, until)
    assert state in started.do("main", "holds")


def test_a_hold_until_a_task_is_done(started):
    other = started.task(started.epic("Other"), "Other")
    held(started, f"task:{other}")
    assert "waiting" in started.do("main", "holds")
    started.do("main", "cancel", other, "--note", "dropped")
    assert "never" in started.do("main", "holds")


def test_only_the_user_ends_a_hold_that_waits_for_the_user(started):
    new = held(started, "user:choose the format")
    started.refuse("developer", "resume", new)
    assert "--note" in started.refuse("main", "resume", new)
    started.do("main", "resume", new, "--note", "use the account of the club")
    assert "account of the club" in started.do("developer", "show", new)


def test_a_hold_does_not_hide_uncommitted_work(started):
    started.do("developer", "claim", started.the_task)
    (started.worktree(started.the_task) / "half.sh").write_text("true\n")
    given = ("--reason", "x", "--until", "date:2030-01-01", "--why", "x")
    assert "half.sh" in started.refuse("developer", "hold", started.the_task, *given)
