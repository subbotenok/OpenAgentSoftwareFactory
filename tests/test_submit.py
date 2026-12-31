"""Verifies sections 8 and 9 of the design: TDD, static analysis and checks."""

import subprocess

import pytest
from conftest import git, write

from task import checks


@pytest.fixture
def project(copy, request):
    return copy("tdd" if "tdd" in request.fixturenames else "requirement")


@pytest.fixture
def claimed(project):
    project.do("developer", "claim", project.the_task)
    return project.the_task


GOOD = {
    "src/log.sh": "# Implements: LOG-1\ntrue\n",
    "tests/test_log.sh": "# Verifies: LOG-1\ntrue\n",
}


def test_good_work_goes_to_review(project, claimed):
    write(project.worktree(claimed), GOOD)
    project.do("developer", "submit", claimed)
    assert project.status(claimed) == "Ready for Review"


def test_a_long_check_is_announced(project, claimed):
    write(project.worktree(claimed), GOOD)
    assert "running test: " in project.do("developer", "submit", claimed)


def test_a_failed_check_stays_with_the_developer(project, claimed):
    write(project.worktree(claimed), GOOD | {"tests/test_log.sh": "echo broken LOG-1; false\n"})
    assert "broken LOG-1" in project.refuse("developer", "submit", claimed)
    assert project.status(claimed) == "In Progress"


def test_uncommitted_work_is_refused(project, claimed):
    write(project.worktree(claimed), GOOD)
    (project.worktree(claimed) / "src/forgotten.sh").write_text("true\n")
    assert "forgotten.sh" in project.refuse("developer", "submit", claimed)


def test_nothing_changed_is_refused(project, claimed):
    assert "nothing" in project.refuse("developer", "submit", claimed)


def test_a_returned_commit_is_not_submitted_again_unexplained(project, claimed):
    write(project.worktree(claimed), GOOD)
    project.do("developer", "submit", claimed)
    project.do("reviewer", "claim", claimed)
    project.do("reviewer", "return", claimed, "--to", "dev", "--blocking", "x")
    project.do("developer", "claim", claimed)
    assert "nothing was committed" in project.refuse("developer", "submit", claimed)
    project.do("developer", "submit", claimed, "--note", "x is right: see the design")
    assert project.status(claimed) == "Ready for Review"


def test_a_file_outside_the_scope_is_refused(project, claimed):
    write(project.worktree(claimed), GOOD | {"docs/extra.md": "x\n"})
    assert "docs/extra.md" in project.refuse("developer", "submit", claimed)


def test_a_correction_widens_the_scope(project, claimed):
    write(project.worktree(claimed), GOOD | {"docs/extra.md": "x\n"})
    project.do("main", "correct", claimed, "--note", "needs its page", "--scope", "docs/extra.md")
    project.do("developer", "submit", claimed)


def test_scope_does_not_match_a_similar_name(project, claimed):
    write(project.worktree(claimed), GOOD | {"src2/log.sh": "true\n"})
    assert "src2/log.sh" in project.refuse("developer", "submit", claimed)


def test_a_file_moved_out_of_the_scope_is_refused(project, claimed):
    write(project.worktree(claimed), GOOD)
    git(project.worktree(claimed), "mv", "docs/requirements.md", "src/requirements.md")
    git(project.worktree(claimed), "commit", "-qm", "move")
    assert "docs/requirements.md" in project.refuse("developer", "submit", claimed)


def merged_with_develop(project, claimed):
    """The state after `develop` moved, the group did not, and the developer merged by hand."""
    write(project.root, {"docs/other.md": "from another group\n", "src/shared.sh": "develop\n"})
    place = project.worktree(claimed)
    write(place, GOOD | {"src/shared.sh": "mine\n"})
    subprocess.run(["git", "merge", "-q", "develop"], cwd=place, check=False, capture_output=True)
    write(place, {"src/shared.sh": "develop\nmine\n"}, "merge develop")
    return place


def test_files_that_came_from_develop_are_not_the_tasks_own(project, claimed):
    merged_with_develop(project, claimed)
    project.do("developer", "submit", claimed)
    assert project.status(claimed) == "Ready for Review"


def test_files_of_the_group_are_not_the_tasks_own_after_two_merges(project, claimed, monkeypatch):
    """The group got `develop` by another task, and this one merged it for itself."""
    group = git(project.root, "for-each-ref", "--format=%(refname:short)", "refs/heads/group/*")
    place = project.root.parent / "group"
    git(project.root, "worktree", "add", "-q", place, group)
    write(place, {"docs/of_the_group.md": "x\n"})
    folder = project.worktree(claimed)
    git(folder, "merge", "-q", group)
    monkeypatch.setenv("GIT_COMMITTER_DATE", "2099-01-01T00:00:00Z")  # Git names the newest first
    write(project.root, {"docs/other.md": "from another group\n"})
    monkeypatch.delenv("GIT_COMMITTER_DATE")
    for merging in (place, folder):
        git(merging, "merge", "-q", "develop")
    write(folder, GOOD)
    project.do("developer", "submit", claimed)


def test_a_change_hidden_in_a_merge_of_develop_is_refused(project, claimed):
    write(merged_with_develop(project, claimed), {"docs/other.md": "changed\n"})
    answer = project.refuse("developer", "submit", claimed)
    assert "docs/other.md" in answer
    assert "src/shared.sh" not in answer


def test_a_file_from_develop_that_was_dropped_is_refused(project, claimed):
    place = merged_with_develop(project, claimed)
    git(place, "rm", "-q", "docs/other.md")
    git(place, "commit", "-qm", "drop")
    assert "docs/other.md" in project.refuse("developer", "submit", claimed)


def test_a_secret_is_refused(project, claimed):
    key = "-----BEGIN RSA PRIVATE" + " KEY-----"
    write(project.worktree(claimed), GOOD | {"src/key.pem": f"{key}\n"})
    said = project.refuse("developer", "submit", claimed)
    assert "secret" in said
    assert "src/key.pem" in said


@pytest.mark.parametrize("place", ["code", "tests"])
def test_the_requirement_must_be_named(project, claimed, place):
    silent = {"code": "src/log.sh", "tests": "tests/test_log.sh"}[place]
    write(project.worktree(claimed), GOOD | {silent: "true\n"})
    said = project.refuse("developer", "submit", claimed)
    assert "LOG-1" in said
    assert place in said


def test_everything_unnamed_is_said_at_once(project, claimed):
    write(project.worktree(claimed), {"src/log.sh": "true\n", "tests/test_log.sh": "true\n"})
    said = project.refuse("developer", "submit", claimed)
    assert "in the code; LOG-1 is named nowhere in the tests" in said


def test_a_document_alone_names_its_requirement_in_no_test(project, claimed):
    project.do("main", "correct", claimed, "--note", "a page only", "--scope", "docs/page.md")
    write(project.worktree(claimed), {"docs/page.md": "# Page\n\nHow entries are appended.\n"})
    project.do("developer", "submit", claimed)
    assert project.status(claimed) == "Ready for Review"


def test_an_absent_check_is_reported_as_absent(project, claimed):
    write(project.worktree(claimed), GOOD)
    project.do("developer", "submit", claimed)
    said = project.do("reviewer", "show", claimed)
    assert "lint: absent" in said
    assert "test: passed" in said


def test_the_reviewer_sees_how_much_was_added_and_removed(project, claimed):
    folder = project.worktree(claimed)
    write(folder, GOOD)
    write(folder, {"src/log.sh": "# Implements: LOG-1\n:\n"})
    project.do("developer", "submit", claimed)
    assert "+5 -1" in project.do("reviewer", "show", claimed)


# --- TDD ---


@pytest.fixture
def tdd(project):
    project.do("tdd", "claim", project.the_task)
    return project.the_task


def failing(task_id):
    return {"tests/test_log.sh": f"# Verifies: {task_id} AC-1\nsh src/log.sh\n"}


def test_failing_tests_go_on_to_development(project, tdd):
    write(project.worktree(tdd), failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "src/log.sh does not exist yet")
    assert project.status(tdd) == "Ready for Dev"


def test_new_tests_pass_the_checks_that_need_no_code(project, tdd):
    settings = project.root / "factory.toml"
    settings.write_text(settings.read_text().replace("[commands]", '[commands]\nlint = "false"'))
    write(project.worktree(tdd), failing(tdd))
    assert "lint failed" in project.refuse("tdd", "submit", tdd, "--note", "log.sh is missing")
    assert project.status(tdd) == "In TDD"


def test_new_tests_run_alone_if_the_project_says_how(project, tdd):
    settings = project.root / "factory.toml"
    each = "for t in {tests}; do echo $t >> ../ran; sh $t || exit 1; done"
    alone = f'\n[new_tests]\n"test_*.sh" = "{each}"\n'
    settings.write_text(settings.read_text().replace('"sh tests/run.sh"', '"touch ../all"') + alone)
    folder = project.worktree(tdd)
    write(folder, {"tests/test_log.sh": f"# {tdd} AC-1\ntrue\n", "tests/help.sh": "false\n"})
    assert "prove nothing" in project.refuse("tdd", "submit", tdd, "--note", "x")
    write(folder, failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "src/log.sh does not exist yet")
    assert (folder.parent / "ran").read_text().split() == ["tests/test_log.sh"] * 2
    assert not (folder.parent / "all").exists()


def test_tests_that_pass_prove_nothing(project, tdd):
    write(project.worktree(tdd), {"tests/test_log.sh": f"# {tdd} AC-1\ntrue\n"})
    assert "pass" in project.refuse("tdd", "submit", tdd, "--note", "x")


def test_every_tdd_criterion_needs_a_test(project, tdd):
    write(project.worktree(tdd), {"tests/test_log.sh": f"# {tdd} AC-11\nfalse\n"})
    assert "AC-1" in project.refuse("tdd", "submit", tdd, "--note", "x")


def test_one_line_may_name_several_criteria():
    line = "# Verifies: LOG-3 (log-a3f8.2 AC-1, AC-3 and AC-14), one writer"
    named = [n for n in range(1, 20) if checks.names(line, "log-a3f8.2", f"AC-{n}")]
    assert named == [1, 3, 14]
    assert not checks.names("log-a3f8.2 AC-1, see log-b2 AC-3", "log-a3f8.2", "AC-3")


def test_the_failure_must_be_explained(project, tdd):
    write(project.worktree(tdd), failing(tdd))
    assert "--note" in project.refuse("tdd", "submit", tdd)


def test_the_developer_cannot_change_locked_tests(project, tdd):
    folder = project.worktree(tdd)
    write(folder, failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "x")
    project.do("developer", "claim", tdd)
    write(folder, {"src/log.sh": "true\n", "tests/test_log.sh": "true\n"})
    assert "tests/test_log.sh" in project.refuse("developer", "submit", tdd)
    write(folder, failing(tdd) | {"tests/test_mine.sh": "true\n"})
    project.do("developer", "submit", tdd)


def test_a_merge_may_change_locked_tests_but_nobody_else(project, tdd):
    lines = [f"# line {n}\n" for n in range(9)]
    write(project.root, {"tests/test_shared.sh": "".join(lines)})
    folder = project.worktree(tdd)
    git(folder, "merge", "-q", "develop")
    mine = [*lines, f"# {tdd} AC-1\ntest -e src/log.sh\n"]
    write(folder, failing(tdd) | {"tests/test_shared.sh": "".join(mine)})
    project.do("tdd", "submit", tdd, "--note", "x")
    project.do("developer", "claim", tdd)
    write(project.root, {"tests/test_shared.sh": "".join(["# theirs\n", *lines[1:]])})
    git(folder, "merge", "-q", "develop")
    write(folder, {"src/log.sh": "true\n"})
    merged = (folder / "tests/test_shared.sh").read_text()
    write(folder, {"tests/test_shared.sh": merged.replace("test -e", "true")})
    assert "tests/test_shared.sh" in project.refuse("developer", "submit", tdd)
    write(folder, {"tests/test_shared.sh": merged})
    project.do("developer", "submit", tdd)


def test_corrected_tests_may_pass_when_the_code_exists(project, tdd):
    folder = project.worktree(tdd)
    write(folder, failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "x")
    project.do("developer", "claim", tdd)
    write(folder, {"src/log.sh": "true\n"})
    project.do("developer", "return", tdd, "--to", "tdd", "--blocking", "AC-1 is untested")
    project.do("tdd", "claim", tdd)
    write(folder, {"tests/test_log.sh": f"# {tdd} AC-1\nsh src/log.sh && true\n"})
    project.do("tdd", "submit", tdd, "--note", "corrected")
    project.do("developer", "claim", tdd)
    project.do("developer", "submit", tdd)


def test_tests_that_are_in_the_group_already_stay_locked(project, tdd):
    """As when the test of the group sends a task back: only the correction is new."""
    folder = project.worktree(tdd)
    write(folder, failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "x")
    project.do("developer", "claim", tdd)
    write(folder, {"src/log.sh": "true\n"})
    group = git(project.root, "for-each-ref", "--format=%(refname)", "refs/heads/group/*")
    git(project.root, "update-ref", group, git(folder, "rev-parse", "HEAD"))
    project.do("developer", "return", tdd, "--to", "tdd", "--blocking", "AC-1 is half tested")
    project.do("tdd", "claim", tdd)
    write(folder, {"tests/test_more.sh": "true\n"})
    project.do("tdd", "submit", tdd, "--note", "one more")
    project.do("developer", "claim", tdd)
    write(folder, {"tests/test_log.sh": "true\n"})
    assert "tests/test_log.sh" in project.refuse("developer", "submit", tdd)


def test_a_change_to_tests_alone_needs_no_code(project, claimed):
    write(project.worktree(claimed), {"tests/test_log.sh": GOOD["tests/test_log.sh"]})
    project.do("developer", "submit", claimed)


def test_outdated_tests_go_back_before_anyone_implements(project, tdd):
    write(project.worktree(tdd), failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "src/log.sh does not exist yet")
    note = ("--note", "the limit is 10 now", "--ac", "AC-1", "at most 10")
    project.do("main", "correct", tdd, *note, "--back-to", "tdd")
    assert project.status(tdd) == "Ready for TDD"


def test_corrected_tests_that_pass_go_straight_to_review(project, tdd):
    write(project.worktree(tdd), failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "src/log.sh does not exist yet")
    project.developed(tdd, {"src/log.sh": "true\n"})
    project.do("reviewer", "claim", tdd)
    project.do("reviewer", "return", tdd, "--to", "tdd", "--blocking", "a test can't fail")
    project.do("tdd", "claim", tdd)
    write(project.worktree(tdd), {"tests/test_more.sh": f"# {tdd} AC-1\ntrue\n"})
    assert "ready for review" in project.do("tdd", "submit", tdd, "--note", "one more")
    assert project.status(tdd) == "Ready for Review"


def test_corrected_tests_that_fail_say_which_check_failed(project, tdd):
    write(project.worktree(tdd), failing(tdd))
    project.do("tdd", "submit", tdd, "--note", "src/log.sh does not exist yet")
    project.developed(tdd, {"src/log.sh": "true\n"})
    project.do("reviewer", "claim", tdd)
    project.do("reviewer", "return", tdd, "--to", "tdd", "--blocking", "AC-1 is half tested")
    project.do("tdd", "claim", tdd)
    write(project.worktree(tdd), {"tests/test_more.sh": f"# {tdd} AC-1\necho lost; false\n"})
    said = project.do("tdd", "submit", tdd, "--note", "one more")
    assert "Ready for Dev" in said
    assert "test failed" in said
    assert "lost" in said
    assert "test failed" in project.do("main", "show", tdd, "--all")


def test_a_developer_adds_a_missing_file_to_the_scope(started):
    task = started.the_task
    note = ("--note", "the build names each file")
    assert "not with you" in started.refuse(
        "developer", "correct", task, *note, "--scope", "Makefile"
    )
    started.do("developer", "claim", task)
    started.refuse("developer", "correct", task, *note, "--ac", "AC-1", "less")
    started.do("developer", "correct", task, *note, "--scope", "Makefile")
    write(started.worktree(task), {"Makefile": "all:\n"})
    started.do("developer", "submit", task)
    assert "the build names each file" in started.do("reviewer", "show", task)


def test_a_test_that_fails_by_chance_is_found_at_submission(started):
    with (started.root / "factory.toml").open("a") as settings:
        settings.write("\n[limits]\ntest_runs = 3\n")
    started.do("developer", "claim", started.the_task)
    once = "[ ! -e ../ran ] || exit 1\ntouch ../ran\n"
    write(started.worktree(started.the_task), {"tests/test_once.sh": once})
    assert "in run 2" in started.refuse("developer", "submit", started.the_task)
