"""Sprints. Implements: design section 12."""

from task import store
from task.rules import CLOSED, Refused


def current(items):
    return next((i for i in items.values() if i.kind == "milestone" and i.status == "Open"), None)


def groups(items):
    now = current(items)
    return now.meta["groups"] if now else []


def _known(items, names):
    known = {item.meta.get("group") for item in items.values()}
    if unknown := set(names) - known:
        raise Refused(f"no task belongs to group {', '.join(sorted(unknown))}")


def plan(items, args):
    if now := current(items):
        raise Refused(f"sprint {now.id} is still open; close it first")
    _known(items, args.group)
    return store.create(
        args.goal, "Open", kind="milestone", groups=args.group, **{"try": args.steps}
    )


def extend(items, args):
    now = _open(items)
    _known(items, args.group)
    store.change(now, groups=sorted({*now.meta["groups"], *args.group}))
    return f"{now.id} now has: {', '.join(sorted({*now.meta['groups'], *args.group}))}"


def close(items, args):
    now = _open(items)
    left = [
        item.id
        for item in items.values()
        if item.meta.get("group") in now.meta["groups"] and item.status not in (*CLOSED, "Split")
    ]
    if left and not args.unfinished:
        raise Refused(f"not finished: {', '.join(left)}; say what happens to them: --unfinished")
    store.change(now, "Done", left=left, unfinished=args.unfinished)
    return f"{now.id} closed; write the evaluation from `task stats`"


def _open(items):
    if not (now := current(items)):
        raise Refused("no sprint is open")
    return now
