"""Scenarios that run by themselves."""

from conftest import git, write

from task import running

GOOD = """# Adding
Covers: LOG-3, {} AC-1
Setup: qa/scenarios/setup.sh

1. Add:

   ```sh
   echo $((2 + ONE)); echo "took 13 ms"
   ```

   ```expect
   3
   took ... ms
   ```
"""
BAD = "# Bad\nCovers: {} AC-1\n\n```sh\necho 5; echo x\n```\n\n```expect\n4\nx\n```\n"
STOPS = "# Stops\nCovers: {} AC-1\n\n```sh\nfalse\n```\n\n```sh\necho 1\n```\n\n```expect\n1\n```\n"
BY_HAND = "# By hand\nCovers: {} AC-1\n\n1. Look at it.\n\n```sh\ntrue\n```\n"


def test_only_failures_and_the_rest_are_printed(started, monkeypatch):
    entry = started.entry("scenarios")
    started.do("qa", "claim", entry)
    folder = started.worktree(entry)
    texts = {"good": GOOD, "bad": BAD, "stops": STOPS, "hand": BY_HAND}
    files = {f"qa/scenarios/{k}.md": v.format(started.the_task) for k, v in texts.items()}
    write(folder, files | {"qa/scenarios/setup.sh": "ONE=1\n"})
    monkeypatch.chdir(folder)
    said = started.do("qa", "run", "--for", entry)
    assert "1 of 3 runnable scenarios passed" in said
    assert "good.md" not in said
    assert "-4\n  +5" in said
    assert "FAILED stops.md, block 1 (false):\n  it ended with 1" in said
    assert "yours to carry out (1):\n  hand.md" in said


def test_a_scenario_that_hangs_fails(started):
    text = "```sh\nsleep 30\n```\n\n```expect\n```\n"
    write(started.root, {"qa/scenarios/hangs.md": text})
    said = started.do("qa", "run", "qa/scenarios/hangs.md", "--seconds", "1")
    assert "the limit is 1 s" in said


def test_what_is_not_committed_is_named(started):
    write(started.root, {"qa/scenarios/one.md": "```sh\necho 1\n```\n\n```expect\n1\n```\n"})
    assert "last commit" not in started.do("qa", "run", "qa/scenarios/one.md")
    (started.root / "qa/scenarios/helper.sh").write_text("true\n")
    said = started.do("qa", "run", "qa/scenarios/one.md")
    assert "last commit; not in it: qa/scenarios/helper.sh" in said


def test_dots_stand_for_text_or_lines():
    assert running.matches("a\n...\nz", ["a", "b", "c", "z"])
    assert running.matches("a\n...\nz", ["a", "z"])
    assert running.matches("x (...)", ["x (1.5)"])
    assert not running.matches("a", ["a", "b"])
    assert not running.matches("x (1.5)", ["x (125)"])


def test_files_run_in_a_copy_without_the_tracker(started, tmp_path, monkeypatch):
    write(started.root, {"qa/scenarios/one.md": "```sh\necho 1\n```\n\n```expect\n1\n```\n"})
    git(tmp_path, "clone", "-q", started.root, "copy")
    monkeypatch.chdir(tmp_path / "copy")
    assert "1 of 1" in started.do("qa", "run", "qa/scenarios/one.md")
