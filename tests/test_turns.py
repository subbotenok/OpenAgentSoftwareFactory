"""Whole test runs take turns (design section 9)."""

import fcntl
import subprocess
import threading
import time

from conftest import write

from task import checks, repo, turns

GOOD = {"src/log.sh": "echo LOG-1\n", "tests/test_log.sh": "sh src/log.sh | grep -q LOG-1\n"}


def held_places(folder, count, seconds, most):
    """Take a place like a test run, and note how many hold one at the same time."""
    with turns.place(lambda: count, folder):
        most.append(+1)
        time.sleep(seconds)
        most.append(-1)


def test_no_more_runs_than_places_at_once(started, capsys):
    steps = []
    runs = [
        threading.Thread(target=held_places, args=(started.root, 2, 0.3, steps)) for _ in range(5)
    ]
    for run in runs:
        run.start()
    for run in runs:
        run.join()
    at_once = [sum(steps[:end]) for end in range(len(steps) + 1)]
    assert max(at_once) == 2
    assert at_once[-1] == 0
    assert "waiting: 2 test runs are under way" in capsys.readouterr().err


def test_a_worktree_shares_the_places_and_a_killed_run_gives_its_own_back(started):
    started.do("developer", "claim", started.the_task)
    place = started.root / ".git" / "test-place-1"
    with turns.place(lambda: 1, started.worktree(started.the_task)):
        pass
    holder = subprocess.Popen(["flock", place, "sleep", "60"])
    while subprocess.run(["flock", "-n", place, "true"], check=False).returncode == 0:
        time.sleep(0.05)
    subprocess.run(["pkill", "-P", str(holder.pid)], check=False)
    holder.wait()
    with turns.place(lambda: 1, started.root):
        pass


def test_without_a_limit_nobody_waits(started):
    with turns.place(lambda: 1, started.root), turns.place(lambda: 0, started.root):
        pass


def test_a_submission_waits_for_a_free_place(started):
    with (started.root / "factory.toml").open("a") as settings:
        settings.write("\n[limits]\ntest_places = 1\n")
    started.do("developer", "claim", started.the_task)
    write(started.worktree(started.the_task), GOOD)
    with (started.root / ".git" / "test-place-1").open("w") as taken:
        fcntl.flock(taken, fcntl.LOCK_EX)
        threading.Timer(1.5, taken.close).start()
        said = started.do("developer", "submit", started.the_task)
    assert "waiting: 1 test runs are under way" in said
    assert started.status(started.the_task) == "Ready for Review"


def test_who_came_first_is_served_first(started):
    order = []

    def run(number):
        with turns.place(lambda: 1, started.root):
            order.append(number)
            time.sleep(0.05)

    with turns.place(lambda: 1, started.root):
        runs = [threading.Thread(target=run, args=(number,)) for number in range(5)]
        for waiting in runs:
            waiting.start()
            time.sleep(0.2)
    for waiting in runs:
        waiting.join()
    assert order == [0, 1, 2, 3, 4]


def test_one_at_a_time_joins_a_branch(started, monkeypatch):
    monkeypatch.chdir(started.root)
    started.do("developer", "claim", started.the_task)
    folder = started.worktree(started.the_task)
    write(folder, GOOD)
    joining = threading.Thread(target=checks.join, args=(folder, "develop"))
    with repo.lock("join-develop"):
        joining.start()
        time.sleep(0.5)
        assert joining.is_alive()
    joining.join(20)
    assert repo.head("develop") == repo.head(cwd=folder)


def test_a_new_limit_holds_for_those_who_wait_already(started):
    limit = [1]
    begun = threading.Event()

    def run():
        with turns.place(lambda: limit[0], started.root):
            begun.set()

    waiting = threading.Thread(target=run)
    with turns.place(lambda: 1, started.root):
        waiting.start()
        assert not begun.wait(0.5)
        limit[0] = 2
        assert begun.wait(5)
    waiting.join()
