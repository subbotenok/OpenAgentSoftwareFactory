"""Verifies section 9 of the design: a short selection for one task, everything for the group."""

import pytest
from conftest import git, write


@pytest.fixture
def both(started):
    """A project whose full suite finds a fault that the short selection doesn't look for."""
    text = (started.root / "factory.toml").read_text()
    short = """test = "git diff --name-only {base}..HEAD | grep -q src/"
full_test = "! grep -rq broken src"
"""
    write(started.root, {"factory.toml": text.replace('test = "sh tests/run.sh"\n', short)})
    return started


def test_a_task_is_accepted_with_the_short_selection(both):
    both.reviewed(both.the_task, {"src/a.sh": "echo broken\n"})
    assert both.status(both.the_task) == "Ready for QA"


def test_the_group_is_tested_with_everything(both):
    both.reviewed(both.the_task, {"src/a.sh": "echo broken\n"})
    both.scenarios_written(both.the_task)
    entry = both.entry("test")
    assert "can't be tested" in both.do("qa", "claim", entry)
    both.refuse("qa", "pass", entry)


def test_a_sound_group_reaches_develop(both):
    both.reviewed(both.the_task, {"src/a.sh": "echo fine\n"})
    both.tested(both.the_task)
    assert "src/a.sh" in git(both.root, "ls-tree", "-r", "--name-only", "develop")


def test_a_join_looks_at_the_work_of_the_task(both):
    second = both.routed(both.the_epic, "Second")
    both.developed(second, {"src/b.sh": "true\n"})
    both.reviewed(both.the_task, {"src/a.sh": "true\n"})
    both.do("reviewer", "claim", second)
    assert "joined" in both.do("reviewer", "pass", second)
