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
        _take(files)
        yield
    finally:
        for file in files:
            file.close()


def _take(files):
    told = False
    while True:
        for file in files:
            try:
                fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                continue
            return
        if not told:
            print(f"waiting: {len(files)} test runs are under way", file=sys.stderr, flush=True)
            told = True
        time.sleep(PAUSE)
