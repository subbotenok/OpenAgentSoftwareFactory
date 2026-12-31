"""All agents share the last list of tasks (design section 2)."""

import json
import os
import subprocess
import threading
import time

import pytest

from task import store


@pytest.fixture
def calls(started, monkeypatch):
    """The commands given to Beads."""
    monkeypatch.chdir(started.root)
    given = []
    real = subprocess.run

    def run(command, **options):
        if command[0] == "bd":
            given.append(command[1])
        return real(command, **options)

    (started.root / ".git" / store.LIST).unlink(missing_ok=True)
    monkeypatch.setattr(store.subprocess, "run", run)
    return given


def test_the_list_is_fetched_once_until_something_changes(started, calls):
    first = store.load()
    assert store.load() == first
    assert calls == ["list"]
    store.change(first[started.the_task], title="Another title")
    assert store.load()[started.the_task].title == "Another title"
    assert calls == ["list", "update", "list"]


def test_agents_that_ask_at_the_same_time_share_one_fetch(calls):
    asking = [threading.Thread(target=store.load) for _ in range(5)]
    for one in asking:
        one.start()
    for one in asking:
        one.join()
    assert calls == ["list"]


def test_a_change_during_the_fetch_makes_it_old(started, calls):
    store.load()
    last = started.root / ".git" / store.LIST
    (started.root / ".git" / store.CHANGED).touch()
    os.utime(last, (time.time() - 1, time.time() - 1))
    store.load()
    assert calls == ["list", "list"]


@pytest.mark.usefixtures("calls")
def test_a_change_made_with_beads_itself_is_seen_after_a_while(started):
    store.load()
    last = started.root / ".git" / store.LIST
    begun = time.time() - store.FRESH - 1
    last.write_text(json.dumps([]))
    os.utime(last, (begun, begun))
    assert started.the_task in store.load()
