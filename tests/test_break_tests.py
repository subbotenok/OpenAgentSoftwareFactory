"""The report on tests that notice nothing."""

import subprocess
from pathlib import Path

from conftest import git, write

SCRIPT = Path(__file__).parents[1] / "bin" / "break-tests"
RED = "from src.gate import allowed\n\nassert allowed(3)\n"
CODE = "def allowed(age):\n    if age is None:\n        raise ValueError\n    return age >= 18\n"
TEST = """from src.gate import allowed

assert allowed(30) and not allowed(3)
"""


def test_a_missed_limit_and_failure_are_reported(tmp_path):
    git(tmp_path, "init", "-q", "-b", "main")
    git(tmp_path, "config", "user.name", "Test")
    git(tmp_path, "config", "user.email", "test@example.invalid")
    write(tmp_path, {"README.md": "x"})
    write(tmp_path, {"src/gate.py": CODE, "tests/test_gate.py": TEST, "tests/test_red.py": RED})
    done = subprocess.run(
        [SCRIPT, "HEAD~1", "--run", "PYTHONPATH=. python3 {tests}", "--jobs", "2"],
        cwd=tmp_path, capture_output=True, text=True, check=True,
    )  # fmt: skip
    assert "src/gate.py:4  age >= 18  ->  (age) > (18)" in done.stdout
    assert "src/gate.py:3  raise ValueError  ->  pass" in done.stdout
    assert "return None" not in done.stdout  # the test notices this one
    assert "FAILS without any break: PYTHONPATH=. python3 tests/test_red.py" in done.stdout
