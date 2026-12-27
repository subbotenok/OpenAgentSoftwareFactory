"""What the project tells the environment about itself. Implements: design section 15."""

import tomllib

from task import repo
from task.rules import Refused

FILE = "agentkit.toml"
DEFAULTS = {
    "commands": {},
    "paths": {
        "tests": ["tests"],
        "requirements": "docs/requirements.md",
        "scenarios": "qa/scenarios",
    },
    "environments": {"names": []},
    "limits": {"agents": 5, "check_seconds": 600},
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
