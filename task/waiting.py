"""An agent waits for its task to come back, so that it keeps what it has read.

An agent's cached context lasts five minutes after its last step, so one wait ends before that and
the agent starts the next. Implements: design section 7.
"""

import json
import time
from datetime import UTC, datetime

from task import limits, repo, settings, sprint, store, views, work
from task.planning import find
from task.rules import AUTHORS, QUEUES, Refused, author_of, taker

ONE_WAIT = 170  # seconds; after 180 Claude Code moves a command to the background
PAUSE = 5
STILL_THERE = 330  # an agent between two waits still counts as waiting
OFFERS = "task-offered.json"
SLOW = "task-too-long.json"
MAIN_WAITS = 7200
STARTING = 300  # an agent just started needs this long at most until it claims its task
# Where a task can be while the role that handed it on may still be needed.
MAY_RETURN = {
    **dict.fromkeys(AUTHORS, ("Ready for Review", "In Review", "Ready for TDD", "In TDD")),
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


def wait(_items, args):  # noqa: PLR0911  # one for each way a wait ends
    if args.role == "main":
        return _next_start()
    if not args.id:
        raise Refused("name the task: task wait ID")
    ends = time.monotonic() + ONE_WAIT
    while True:
        items = store.load()
        item = find(items, args.id)
        if item.status == "TODO" and item.meta.get("fresh"):
            return _release(item, args.role, "another author looks at it with fresh eyes")
        if item.status in QUEUES and taker(item) == args.role:
            release(item.id, args.role)
            said = work.claim(items, args)
            return f"{said}\n\n{views.news(store.load()[item.id])}"
        if item.status not in MAY_RETURN.get(args.role, ()):
            if args.role in AUTHORS and (said := _followers(items, item)):
                return said
            return _release(item, args.role, "nothing more is expected of you")
        limit = settings.load()["limits"]["wait_minutes"]
        waited = _minutes_since_handing_on(item, args.role)
        if waited >= limit:
            return _release(item, args.role, f"{limit} minutes are over")
        keep(item.id, args.role)
        if time.monotonic() >= ends:
            return (
                f"still waiting: {item.id} is {item.status} ({waited:.0f} of {limit} minutes). "
                "Run the same command again at once, without anything else."
            )
        time.sleep(PAUSE)


def keep(task_id, role):
    _marker(task_id, role).touch()


def release(task_id, role):
    _marker(task_id, role).unlink(missing_ok=True)


def release_pattern(items, item):
    """Others may take the remaining followers of its pattern now."""
    release(item.meta["like"], author_of(items[item.meta["like"]]))


def _followers(items, item):
    """Tasks of the same kind go to whoever has just finished their pattern."""
    free = sorted(
        other.id for other in items.values()
        if other.meta.get("like") == item.id and other.status == "TODO"
        and author_of(other) == author_of(item) and not work.obstacles(items, other)
    )  # fmt: skip
    if not free:
        return ""
    keep(item.id, author_of(item))  # for a few minutes nobody else is started for them
    return (
        f"{item.id} is {item.status}. Built like it: {', '.join(free)}. If you have finished fewer "
        f"than three tasks, go on: task --as {author_of(item)} claim {free[0]}. "
        "Otherwise end with your report."
    )


def _release(item, role, why):
    release(item.id, role)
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
    role = taker(item)
    pattern = item.meta.get("like") if item.status == "TODO" else None
    return _is_there(item.id, role) or bool(pattern and _is_there(pattern, role))


def _is_there(task_id, role):
    marker = _marker(task_id, role)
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
