"""Whole test runs take turns, or they fill the memory. Implements: design section 9."""

import fcntl
import sys
import time
from contextlib import contextmanager
from pathlib import Path

from task import repo

PAUSE = 1  # seconds between two looks


@contextmanager
def place(count, folder):
    """Hold one of `count` places of this repository; 0 means no limit.

    A run that is killed gives its place back.
    """
    if not count:
        yield
        return
    common = Path(repo.git("rev-parse", "--path-format=absolute", "--git-common-dir", cwd=folder))
    files = [(common / f"test-place-{number}").open("w") for number in range(1, count + 1)]
    try:
        if not _taken(files):
            print(f"waiting: {count} test runs are under way", file=sys.stderr, flush=True)
            # The system serves those who wait for one lock in the order in which they came.
            with (common / "test-queue").open("w") as queue:
                fcntl.flock(queue, fcntl.LOCK_EX)
                while not _taken(files, queued=True):
                    time.sleep(PAUSE)
        yield
    finally:
        for file in files:
            file.close()


def _taken(files, *, queued=False):
    """Take a free place. Who hasn't queued yet doesn't push past those who wait."""
    if not queued and _someone_waits(Path(files[0].name).with_name("test-queue")):
        return False
    for file in files:
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            continue
        return True
    return False


def _someone_waits(path):
    with path.open("w") as queue:
        try:
            fcntl.flock(queue, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            return True
    return False
