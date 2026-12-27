"""Helpers for files."""
import os


def write_through(file, text):
    """Write text and make sure it is on the disk before returning."""
    file.write(text)
    file.flush()
    os.fsync(file.fileno())
