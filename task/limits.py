"""How often a task came back and how long it was worked on. Implements: design section 6.

Both count from the last time an Architect sent the task on. At the limit the way is wrong, not the
last repair, so the task goes back to the Architect.
"""

from datetime import UTC, datetime

from task import settings
from task.rules import CATEGORIES

AT_WORK = ("In TDD", "In Progress", "In Review")


def since_routing(item):
    """Returns and minutes of work since the Architect sent the task on."""
    meta = item.meta
    rounds = meta.get("returns", 0) - meta.get("returns_before", 0)
    return rounds, total_minutes(item) - meta.get("minutes_before", 0)


def total_minutes(item):
    minutes = item.meta.get("minutes", 0)
    if CATEGORIES.get(item.status) == "wip" and (since := item.meta.get("since")):
        minutes += (datetime.now(UTC) - datetime.fromisoformat(since)).total_seconds() / 60
    return minutes


def start_anew(item):
    """What is stored when an Architect sends the task on: it gets its full measure again."""
    return {
        "returns_before": item.meta.get("returns", 0),
        "minutes_before": round(total_minutes(item)),
    }


def reached(item, *, returning=False):
    """Why the task belongs with the Architect, or nothing. A return just being made counts."""
    limits = settings.load()["limits"]
    rounds, minutes = since_routing(item)
    rounds += returning
    found = []
    if limits["returns"] and rounds >= limits["returns"]:
        found.append(f"came back {rounds} times")
    if limits["work_minutes"] and minutes >= limits["work_minutes"]:
        found.append(f"took {minutes:.0f} minutes of work")
    return " and ".join(found)


def line(item):
    rounds, minutes = since_routing(item)
    return f"{minutes:.0f} minutes of work, {rounds} returns since the Architect sent it on"


def halfway(items):
    """Tasks worth a look before they reach the limit: half the time is gone, or one came back."""
    limit = settings.load()["limits"]["work_minutes"]
    found = []
    for item in items.values():
        rounds, minutes = since_routing(item)
        late = limit and minutes >= limit / 2
        if item.status in AT_WORK and (rounds or late) and not reached(item):
            found.append(
                f"{item.id} has had {line(item)}, now {item.status}. Is it worth doing in this "
                "form? Why does it take so long? Cut, split, ask the user, or let it go on"
            )
    return found


def too_long(items):
    """Tasks in work that should go to the Architect now, without waiting for the next return."""
    return [
        f"{item.id} {why}, now {item.status}: look at it, and if it isn't about to end, "
        f'task --as main return {item.id} --to architect --blocking "WHY"'
        for item in items.values()
        if item.status in AT_WORK and (why := reached(item))
    ]
