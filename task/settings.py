"""What the project tells the environment about itself. Implements: design section 15."""

import tomllib

from task import repo
from task.rules import Refused

FILE = "factory.toml"
DEFAULTS = {
    "commands": {},
    "new_tests": {},
    "paths": {
        "tests": ["tests"],
        "requirements": "docs/requirements.md",
        "documents": ["docs"],
        "scenarios": "qa/scenarios",
        "guarded": [],
    },
    "environments": {"names": []},
    "proves": {},
    "limits": {
        "agents": 5,
        "returns": 2,
        "work_minutes": 60,
        "sprint_minutes": 120,
        "check_seconds": 600,
        "wait_minutes": 40,
        "test_runs": 1,
        "test_places": 0,
    },
}


def load():
    path = repo.root() / FILE
    if not path.exists():
        raise Refused(f"{FILE} is missing: set the project up first")
    given = tomllib.loads(path.read_text())
    unknown = given.keys() - DEFAULTS.keys()
    if unknown:
        raise Refused(f"{FILE} has unknown sections: {', '.join(sorted(unknown))}")
    return {section: values | given.get(section, {}) for section, values in DEFAULTS.items()}
