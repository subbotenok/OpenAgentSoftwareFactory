"""Whole test runs take turns, or they fill the memory. Implements: design section 9."""

import fcntl
import sys
import time
from contextlib import contextmanager, nullcontext
from pathlib import Path

from task import repo

PAUSE = 1  # seconds between two looks


@contextmanager
def place(count, folder):
    """Hold one of `count()` places of this repository; 0 means no limit.

    The limit is asked for again while a run waits, so that a new one holds for all at once.
    A run that is killed gives its place back.
    """
    common = Path(repo.git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=folder))
    waiting = common / "test-queue"
    # Who hasn't queued yet doesn't push past those who wait.
    held = None if _someone_waits(waiting) else _taken(common, count())
    if held is None:
        print(f"waiting: {count()} test runs are under way", file=sys.stderr, flush=True)
        # The system serves those who wait for one lock in the order in which they came.
        with waiting.open("w") as queue:
            fcntl.flock(queue, fcntl.LOCK_EX)
            while (held := _taken(common, count())) is None:
                time.sleep(PAUSE)
    with held:
        yield


def _taken(common, count):
    """The open file of a free place, None if there is none."""
    if not count:
        return nullcontext()
    for number in range(1, count + 1):
        file = (common / f"test-place-{number}").open("w")
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            file.close()
            continue
        return file
    return None


def _someone_waits(path):
    with path.open("w") as queue:
        try:
            fcntl.flock(queue, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False
