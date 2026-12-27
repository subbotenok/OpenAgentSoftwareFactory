"""The event log."""
import json
import os
import time

DEFAULT_ENCODING = "utf-8"


class BaseLog:
    """Base for different log backends."""

    def append(self, data):
        raise NotImplementedError


# Implements: LOG-1, LOG-2, LOG-3
class Log(BaseLog):
    def __init__(self, path, encoding=DEFAULT_ENCODING, compress=False):
        self.path = path
        self.encoding = encoding
        self.compress = compress
        self.lock = path + ".lock"

    def append(self, data):
        if os.path.exists(self.lock):
            raise RuntimeError("log is in use")
        open(self.lock, "w").close()
        n = len(self.read()) + 1
        with open(self.path, "a", encoding=self.encoding) as f:
            f.write(json.dumps({"n": n, "time": time.time(), "data": data}) + "\n")
            f.flush()
            os.fsync(f.fileno())
        os.remove(self.lock)

    def read(self):
        if not os.path.exists(self.path):
            return []
        events = []
        for line in open(self.path, encoding=self.encoding):
            try:
                events.append(json.loads(line))
            except ValueError:
                pass
        return events
