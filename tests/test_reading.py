"""Reading documents by section, and what a task shows to its next worker."""

import pytest
from conftest import write

BOOK = """# The log

Beginning.

## 1. Entries

One line per entry.

```
## not a heading
```

### 1.1 Hash

Uses SHA-256, see LOG-1.

## 2. Files

Kept for ever.
"""


@pytest.fixture
def book(project):
    write(project.root, {"docs/log.md": BOOK})
    return project


def test_the_outline_names_sections_with_their_size(book):
    said = book.do("developer", "read", "log")
    assert "  1.1 Hash  [line 13, 7 words]" in said
    assert "not a heading" not in said


def test_a_section_is_found_by_number_or_words(book):
    assert "SHA-256" in book.do("developer", "read", "log", "§1.1")
    said = book.do("developer", "read", "docs/log.md", "files")
    assert "Kept for ever" in said
    assert "One line" not in said


def test_a_section_comes_with_its_parts(book):
    assert "SHA-256" in book.do("developer", "read", "log", "1")


def test_a_long_section_names_its_parts_instead(book):
    write(book.root, {"docs/log.md": BOOK.replace("Uses", "word " * 1000 + "Uses")})
    said = book.do("developer", "read", "log", "1")
    assert "1.1 Hash" in said
    assert "SHA-256" not in said
    assert "SHA-256" in book.do("developer", "read", "log", "1", "--all")


def test_an_unknown_section_shows_what_there_is(book):
    assert "1.1 Hash" in book.refuse("developer", "read", "log", "9")
    assert "no document" in book.refuse("developer", "read", "nothing")


def test_words_are_found_with_their_section(book):
    assert "docs/log.md § 1.1 Hash: Uses SHA-256" in book.do("qa", "read", "--find", "sha-256")


def test_a_requirement_comes_with_the_sections_that_name_it(book):
    said = book.do("developer", "read", "LOG-1")
    assert said.startswith("LOG-1 append an event")
    assert "docs/log.md § 1.1 Hash" in said


def test_a_heading_given_in_full_is_not_ambiguous(started):
    text = "# Page\n\n## Errors\n\nAll of them.\n\n## Errors at start\n\nTwo.\n"
    write(started.root, {"docs/errors.md": text})
    assert "All of them" in started.do("developer", "read", "errors", "Errors")
    assert "could be" in started.refuse("developer", "read", "errors", "Error")


def test_a_worktree_shows_its_own_documents(started, monkeypatch):
    started.do("developer", "claim", started.the_task)
    write(started.worktree(started.the_task), {"docs/new.md": "# New\n\nOnly here.\n"})
    monkeypatch.chdir(started.worktree(started.the_task))
    assert "Only here" in started.do("developer", "read", "new", "New")


def test_a_task_can_only_link_to_sections_that_exist(book):
    task = book.task(book.epic())
    book.do("developer", "claim", task)
    assert "no section 7" in book.refuse("developer", "edit", task, "--link", "log 7")
    book.do("developer", "edit", task, "--link", "log 1.1")
    assert "Read: log 1.1" in book.do("tdd", "show", task)


def test_a_task_shows_the_text_of_its_requirements(project):
    task = project.task(project.epic(), "Append", "--req", "LOG-1")
    assert "Requirement LOG-1 append an event" in project.do("developer", "show", task)


def test_a_document_with_a_dead_link_or_number_is_not_accepted(started):
    task = started.the_task
    started.do("main", "correct", task, "--note", "documents too", "--scope", "docs")
    started.do("developer", "claim", task)
    folder = started.worktree(task)
    write(folder, {"docs/log.md": "See [that](gone.md) and LOG-77.\n"})
    said = started.refuse("developer", "submit", task)
    assert "docs/log.md:1: no file gone.md" in said
    assert "docs/log.md:1: no requirement LOG-77" in said
    write(folder, {"docs/log.md": "See [that](requirements.md), LOG-2 and SHA-256.\n"})
    started.do("developer", "submit", task)


def test_the_reviewer_sees_what_tools_have_checked(started):
    settings = started.root / "factory.toml"
    text = settings.read_text().replace("[commands]", '[commands]\nreport = "echo compared {base}"')
    settings.write_text(text + '\n[proves]\ntest = "the behaviour the tests describe"\n')
    started.developed(started.the_task)
    said = started.do("reviewer", "show", started.the_task)
    assert "test passed: the behaviour the tests describe" in said
    assert "AC-1: named by no test" in said
    assert "compared " in said
    assert "{base}" not in said


def test_replaced_records_are_shortened(started):
    task = started.the_task
    for finding in ("first fault", "second fault"):
        started.developed(task, {f"src/{finding[:5]}.sh": "true\n"})
        started.do("reviewer", "claim", task)
        started.do("reviewer", "return", task, "--to", "dev", "--blocking", finding)
    said = started.do("developer", "show", task)
    assert "second fault" in said
    assert "first fault" not in said
    assert "first fault" in started.do("developer", "show", task, "--all")


def test_instructions_hold_the_role_and_its_skills(project):
    said = project.do("main", "instructions", "reviewer")
    assert "You are the Reviewer" in said
    assert "# Working on a task" in said
    assert "# Rules for all code" in said
    assert "description:" not in said
    rules = project.do("main", "instructions", "code-rules")
    assert rules.startswith("# Rules for all code")
