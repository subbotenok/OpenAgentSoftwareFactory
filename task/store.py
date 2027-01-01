"""Tasks in Beads. This is the only module that calls `bd`. Implements: design section 2."""

import json
import os
import subprocess
import time
from dataclasses import dataclass, field
from datetime import UTC, datetime

from task import repo
from task.rules import CATEGORIES, Refused

SLUGS = {name: name.lower().replace(" ", "_") for name in CATEGORIES}
# A person may close an item with `bd` itself; that must not stop the command for everybody.
NAMES = {slug: name for name, slug in SLUGS.items()} | {"open": "Open", "closed": "Cancelled"}
READING = ("list", "show")
LIST = "task-list.json"  # the last list, shared by all agents
CHANGED = "task-changed"  # touched after every change
CLOCKS = 0.05
FRESH = 60  # seconds; a change made with `bd` itself is seen after that at the latest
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
    finally:
        if args[0] not in READING and (git := repo.root() / ".git").is_dir():
            (git / CHANGED).touch()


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


def _listed():
    """The list as Beads prints it. Beads answers one at a time, and many agents wait and ask."""
    last = repo.root() / ".git" / LIST
    if _is_fresh(last):
        return last.read_text()
    with repo.lock("list"):
        if _is_fresh(last):  # another one has fetched it meanwhile
            return last.read_text()
        begun = time.time()
        text = _checked(_bd("list", "--all", "--limit", "0", "--json"))
        part = last.with_suffix(".part")
        part.write_text(text)
        os.utime(part, (begun, begun))  # a change during the fetch makes it old at once
        part.replace(last)
        return text


def _is_fresh(last):
    try:
        begun = last.stat().st_mtime
    except FileNotFoundError:
        return False
    changed = last.with_name(CHANGED)
    since = changed.stat().st_mtime if changed.exists() else 0
    # The file system's clock runs a little behind the program's.
    return since + CLOCKS < begun and time.time() - begun < FRESH


def load():
    """Every item by id."""
    listed = json.loads(_listed() or "[]")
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
    if status and status != item.status:
        meta = _worked(item) | meta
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


def _worked(item):
    """The clock of the work on a task: it runs while somebody has it."""
    now = datetime.now(UTC)
    values = {"since": now.isoformat(timespec="seconds")}
    if CATEGORIES.get(item.status) == "wip" and (since := item.meta.get("since")):
        spent = (now - datetime.fromisoformat(since)).total_seconds() / 60
        values["minutes"] = round(item.meta.get("minutes", 0) + spent, 1)
    return values


def record(item, role, result, **details):
    """The task's handoff records with one more at the end (design section 7)."""
    entry = {
        "at": datetime.now(UTC).isoformat(timespec="seconds"),
        "stage": item.status,
        "role": role,
        "result": result,
    }
    return [*item.meta.get("records", []), entry | {k: v for k, v in details.items() if v}]
