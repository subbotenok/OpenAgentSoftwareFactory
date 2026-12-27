import os
import tempfile
import unittest

from src.log import Log


class LogTest(unittest.TestCase):
    def setUp(self):
        self.path = os.path.join(tempfile.mkdtemp(), "log")

    # Verifies: LOG-1
    def test_append(self):
        log = Log(self.path)
        log.append("a")
        log.append("b")
        self.assertEqual([e["n"] for e in log.read()], [1, 2])

    # Verifies: LOG-2
    def test_second_writer(self):
        log = Log(self.path)
        open(log.lock, "w").close()
        self.assertRaises(RuntimeError, log.append, "x")

    # Verifies: LOG-3
    def test_damaged_line_is_ignored(self):
        log = Log(self.path)
        log.append("a")
        with open(self.path, "a") as f:
            f.write('{"n": 2')
        self.assertEqual(len(log.read()), 1)
