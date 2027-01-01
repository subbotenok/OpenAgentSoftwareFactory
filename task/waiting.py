"""An agent waits for its task to come back, so that it keeps what it has read.

An agent's cached context lasts five minutes after its last step, so one wait ends before that and
the agent starts the next. Implements: design section 7.
"""

import json
import time
from datetime import UTC, datetime

from task import limits, repo, settings, sprint, store, views, work
from task.planning import find
from task.rules import QUEUES, Refused

ONE_WAIT = 170  # seconds; after 180 Claude Code moves a command to the background
PAUSE = 5
STILL_THERE = 330  # an agent between two waits still counts as waiting
OFFERS = "task-offered.json"
SLOW = "task-too-long.json"
MAIN_WAITS = 7200
STARTING = 300  # an agent just started needs this long at most until it claims its task
# Where a task can be while the role that handed it on may still be needed.
MAY_RETURN = {
    "developer": ("Ready for Review", "In Review", "Ready for TDD", "In TDD"),
    "devops": ("Ready for Review", "In Review", "Ready for TDD", "In TDD"),
    "qa": ("Ready for Review", "In Review"),
    "reviewer": (
        "Ready for QA",
        "In QA",
        "Ready for Dev",
        "Ready for DevOps",
        "In Progress",
        "Ready for TDD",
        "In TDD",
    ),
}


def wait(_items, args):
    if args.role == "main":
        return _next_start()
    if not args.id:
        raise Refused("name the task: task wait ID")
    ends = time.monotonic() + ONE_WAIT
    while True:
        items = store.load()
        item = find(items, args.id)
        if item.status in QUEUES and QUEUES[item.status][0] == args.role:
            _marker(item.id, args.role).unlink(missing_ok=True)
            said = work.claim(items, args)
            return f"{said}\n\n{views.news(store.load()[item.id])}"
        if item.status not in MAY_RETURN.get(args.role, ()):
            return _release(item, args.role, "nothing more is expected of you")
        limit = settings.load()["limits"]["wait_minutes"]
        waited = _minutes_since_handing_on(item, args.role)
        if waited >= limit:
            return _release(item, args.role, f"{limit} minutes are over")
        _marker(item.id, args.role).touch()
        if time.monotonic() >= ends:
            return (
                f"still waiting: {item.id} is {item.status} ({waited:.0f} of {limit} minutes). "
                "Run the same command again at once, without anything else."
            )
        time.sleep(PAUSE)


def _release(item, role, why):
    _marker(item.id, role).unlink(missing_ok=True)
    return f"released: {item.id} is {item.status}, {why}. End with your report."


def _minutes_since_handing_on(item, role):
    mine = [entry["at"] for entry in item.meta.get("records", []) if entry["role"] == role]
    if not mine:
        raise Refused(f"{item.id}: you handed nothing on, so there is nothing to wait for")
    return (datetime.now(UTC) - datetime.fromisoformat(mine[-1])).total_seconds() / 60


def _marker(task_id, role):
    folder = repo.root() / ".git" / "task-waiting"
    folder.mkdir(exist_ok=True)
    return folder / f"{task_id}-{role}"


def kept(item):
    """Whether an agent that knows this task waits to take it itself."""
    if item.status not in QUEUES:
        return False
    marker = _marker(item.id, QUEUES[item.status][0])
    return marker.exists() and time.time() - marker.stat().st_mtime < STILL_THERE


def _next_start():
    """For the Main Agent, in the background: ends as soon as there is an agent to start."""
    ends = time.monotonic() + MAIN_WAITS
    while time.monotonic() < ends:
        items = store.load()
        place = repo.root() / ".git" / OFFERS
        offered = json.loads(place.read_text()) if place.exists() else {}
        now = {item.id: f"{item.status} {len(item.meta.get('records', []))}"
               for item in work.startable(items)}  # fmt: skip
        if slow := _newly_slow(items):
            return "\n".join(slow)
        left = sprint.minutes_left(items)
        if left is not None and left <= 0 and not any(_moving(items, i) for i in items.values()):
            return "\n".join(sprint.clock(items))
        new = [items[name] for name in now if offered.get(name) != now[name]]
        if new:
            place.write_text(json.dumps(now))
            return "\n".join(["start:", *(work.row(item) for item in new)])
        starting = now and time.time() - place.stat().st_mtime < STARTING
        if not starting and not any(_moving(items, item) for item in items.values()):
            unclaimed = f"; named before, but claimed by nobody: {', '.join(now)}" if now else ""
            return f"nothing new to start, and no agent works or waits{unclaimed}"
        time.sleep(PAUSE)
    return "nothing to start for two hours; look at the board"


def _newly_slow(items):
    """Each task once halfway and once at the limit: whoever lets it go on isn't asked again."""
    place = repo.root() / ".git" / SLOW
    named = json.loads(place.read_text()) if place.exists() else []
    now, lines = [], []
    for title, found in (("too long:", limits.too_long(items)), ("review:", limits.halfway(items))):
        keys = {f"{title} {text.split()[0]}": text for text in found}
        now += keys
        if new := [text for key, text in keys.items() if key not in named]:
            lines += [title, *new]
    place.write_text(json.dumps(now))
    return lines


def _moving(items, item):
    return item.status.startswith("In ") or (item.status in QUEUES and kept(items[item.id]))
