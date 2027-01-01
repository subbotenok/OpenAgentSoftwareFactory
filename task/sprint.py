"""Sprints. Implements: design section 12."""

from datetime import UTC, datetime

from task import limits, settings, store
from task.rules import CLOSED, DEVELOPMENT, Refused

AT_WORK = ("In TDD", "In Progress", "In Review")
BEGUN = (*AT_WORK, *DEVELOPMENT, "Ready for Review")


def current(items):
    return next((i for i in items.values() if i.kind == "milestone" and i.status == "Open"), None)


def groups(items):
    now = current(items)
    return now.meta["groups"] if now else []


def minutes_left(items):
    """Of the open sprint; nothing if none is open or sprints have no limit."""
    now = current(items)
    limit = settings.load()["limits"]["sprint_minutes"]
    if not now or not limit or not (began := now.meta.get("began")):
        return None
    return limit - (datetime.now(UTC) - datetime.fromisoformat(began)).total_seconds() / 60


def clock(items):
    left = minutes_left(items)
    if left is None:
        return []
    if left > 0:
        return [f"The sprint has {left:.0f} minutes left"]
    return [
        (
            f"The sprint's time is over since {-left:.0f} minutes: start nothing, let agents "
            'hand in or unclaim, then sprint close --partly ID "WHY" for each begun task'
        )
    ]


def _known(items, names):
    known = {item.meta.get("group") for item in items.values()}
    if unknown := set(names) - known:
        raise Refused(f"no task belongs to group {', '.join(sorted(unknown))}")


def plan(items, args):
    if now := current(items):
        raise Refused(f"sprint {now.id} is still open; close it first")
    _known(items, args.group)
    # What the last sprint left isn't forgotten, and nobody has to choose it again.
    carried = {i.meta.get("group") for i in items.values() if i.meta.get("carried")
               and i.status not in CLOSED} - {None}  # fmt: skip
    return store.create(
        args.goal, "Open", kind="milestone", groups=sorted({*args.group, *carried}),
        began=datetime.now(UTC).isoformat(timespec="seconds"), **{"try": args.steps},
    )  # fmt: skip


def extend(items, args):
    now = _open(items)
    _known(items, args.group)
    store.change(now, groups=sorted({*now.meta["groups"], *args.group}))
    return f"{now.id} now has: {', '.join(sorted({*now.meta['groups'], *args.group}))}"


def close(items, args):
    """What isn't finished moves on. What was begun is half done: why, is said for each task."""
    now = _open(items)
    left = [
        item for item in items.values()
        if item.meta.get("group") in now.meta["groups"] and item.status not in (*CLOSED, "Split")
    ]  # fmt: skip
    if busy := [item.id for item in left if item.status in AT_WORK]:
        raise Refused(f"still at work: {', '.join(busy)}; let them hand in, or unclaim them")
    begun = {i.id: i for i in left if i.status in BEGUN and limits.total_minutes(i) > 0}
    why = dict(args.partly)
    if unsaid := [name for name in begun if not why.get(name, "").strip()]:
        raise Refused(f'partially complete: {", ".join(unsaid)}; say why: --partly ID "WHY"')
    if unknown := [name for name in why if name not in begun]:
        raise Refused(f"not begun and unfinished in this sprint: {', '.join(unknown)}")
    for name, item in begun.items():
        note = f"partially complete at the end of sprint {now.id}: {why[name]}"
        # The Architect analyses it before anybody goes on.
        store.change(
            item, "TODO", partly=why[name], carried=True,
            records=store.record(item, "main", "partially complete", note=note),
        )  # fmt: skip
    for item in left:
        if item.id not in begun:
            store.change(item, carried=True)
    store.change(now, "Done", left=[item.id for item in left], partly=why)
    lines = [f"{now.id} closed"]
    if begun:
        lines.append(f"partially complete, to the Architect: {', '.join(begun)}")
    if rest := [item.id for item in left if item.id not in begun]:
        lines.append(f"moved to the next sprint: {', '.join(rest)}")
    return "\n".join(lines)


def _open(items):
    if not (now := current(items)):
        raise Refused("no sprint is open")
    return now
