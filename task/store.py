"""Tasks in Beads. This is the only module that calls `bd`. Implements: design section 2."""

import json
import os
import subprocess
from dataclasses import dataclass, field
from datetime import UTC, datetime

from task import repo
from task.rules import CATEGORIES, Refused

SLUGS = {name: name.lower().replace(" ", "_") for name in CATEGORIES}
# A person may close an item with `bd` itself; that must not stop the command for everybody.
NAMES = {slug: name for name, slug in SLUGS.items()} | {"open": "Open", "closed": "Cancelled"}
LOST_RACE = 13  # exit code of `bd update` when the --if-status guard no longer holds


@dataclass(frozen=True)
class Item:
    """An epic, a task, a QA entry or a sprint."""

    id: str
    title: str
    kind: str
    status: str
    parent: str | None
    depends: tuple[str, ...]
    updated: str
    meta: dict = field(default_factory=dict)


def _bd(*args, text=None):
    # Beads reports usage to its authors unless told not to.
    env = os.environ | {"DO_NOT_TRACK": "1", "BD_NON_INTERACTIVE": "1"}
    try:
        return subprocess.run(
            ["bd", *args], cwd=repo.root(), env=env,
            input=text, capture_output=True, text=True, check=False,
        )  # fmt: skip
    except FileNotFoundError:
        raise Refused("Beads (`bd`) is not on the PATH; run setup-factory") from None


def _checked(done):
    if done.returncode:
        raise Refused(f"Beads failed: {done.stderr.strip() or done.stdout.strip()}")
    return done.stdout


def init(prefix=None):
    prefix = prefix or repo.root().name.lower()
    _checked(_bd("init", "--quiet", "--prefix", prefix, "--skip-agents", "--skip-hooks"))
    statuses = ",".join(
        f"{SLUGS[name]}:{category}"
        for name, category in CATEGORIES.items()
        if name != "In Progress"  # Beads has this one built in and refuses a second
    )
    _checked(_bd("config", "set", "status.custom", statuses))


def load():
    """Every item by id."""
    listed = json.loads(_checked(_bd("list", "--all", "--limit", "0", "--json")) or "[]")
    return {
        raw["id"]: Item(
            id=raw["id"],
            title=raw["title"],
            kind=raw["issue_type"],
            status=NAMES[raw["status"]],
            parent=raw.get("parent"),
            depends=tuple(
                link["depends_on_id"]
                for link in raw.get("dependencies", ())
                if link["type"] == "blocks"
            ),
            updated=raw["updated_at"],
            meta=raw.get("metadata", {}),
        )
        for raw in listed
    }


def create(title, status, *, kind="task", parent=None, depends=(), **meta):
    args = ["create", title, "--silent", "--type", kind, "--metadata", "@/dev/stdin"]
    args += ["--status", SLUGS.get(status, "open")]
    if parent:
        args += ["--parent", parent]
    if depends:
        args += ["--deps", ",".join(depends)]
    return _checked(_bd(*args, text=json.dumps(meta))).strip()


def depend(item, others):
    for other in others:
        _checked(_bd("dep", "add", item.id, other))


def move(item, epic):
    _checked(_bd("update", item.id, "--quiet", "--parent", epic))


def change(item, status=None, title=None, **meta):
    """Write new values, but only if nobody has changed the status in the meantime."""
    done = _bd(
        "update", item.id, "--quiet", "--force", "--metadata", "@/dev/stdin",
        "--if-status", SLUGS.get(item.status, "open"),
        "--status", SLUGS.get(status or item.status, "open"),
        *(("--title", title) if title else ()),
        text=json.dumps(meta),
    )  # fmt: skip
    if done.returncode == LOST_RACE:
        raise Refused(f"{item.id} is no longer {item.status}: another agent was faster")
    _checked(done)


def record(item, role, result, **details):
    """The task's handoff records with one more at the end (design section 7)."""
    entry = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": item.status,
        "role": role,
        "result": result,
    }
    return [*item.meta.get("records", []), entry | {k: v for k, v in details.items() if v}]
