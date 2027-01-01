"""Taking a task and handing it on. Implements: design sections 4 to 7."""

from datetime import UTC, datetime, timedelta

from task import checks, holds, limits, qa, repo, settings, sprint, store, waiting
from task.planning import find
from task.rules import CLOSED, DEVELOPMENT, QUEUES, Refused, queue_of

ROUTING_MINUTES = 15  # after a split its Architect still routes the parts
JOINED = ("Ready for QA", "In QA", "Done", "Cancelled")
# Where each role's work can go back to (design section 6).
RETURNS = {
    "In Analysis": ("user",),
    "In TDD": ("architect",),
    "In Progress": ("tdd", "architect"),
    "In Review": ("dev", "tdd", "architect"),
    "In QA": ("dev", "tdd", "architect"),
}


def obstacles(items, item):
    """Why a waiting task can't be taken yet."""
    if item.status == "Ready for QA":
        return qa.obstacles(items, item)
    if item.status not in DEVELOPMENT:
        return []
    found = []
    for other in (items[other_id] for other_id in item.depends):
        same_group = other.meta.get("group") == item.meta["group"]
        # Within a group, waiting for Done would mean waiting for the group itself.
        # Work of another group counts early if `task bring` has joined it here.
        if other.status in CLOSED or (
            other.status in JOINED and (same_group or _is_here(other, item))
        ):
            continue
        found.append(f"waits for {other.id} ({other.status})")
    if item.meta["group"] not in sprint.groups(items):
        found.append(f"group {item.meta['group']} is not in the current sprint")
    elif (left := sprint.minutes_left(items)) is not None and left <= 0:
        found.append("the sprint's time is over")
    return found


def _is_here(other, item):
    """Whether the reviewed work of another group has been brought into the item's group."""
    commit = other.meta.get("submitted")
    return bool(commit) and repo.contains(repo.group_branch(item.meta["group"]), commit)


def model_for(item):
    """Sonnet in general, Opus for judgement, complex tasks and difficulties (section 8)."""
    if item.status in ("TODO", "Ready for Review"):
        return "opus"
    return "opus" if item.meta.get("complex") or item.meta.get("level", 0) else "sonnet"


def claim(items, args):
    item = find(items, args.id)
    if item.status not in QUEUES:
        raise Refused(f"{item.id} is {item.status}; there is nothing to claim")
    role, working = QUEUES[item.status]
    if args.role != role:
        raise Refused(f"{item.id} is {item.status}; it waits for: {role}")
    if reasons := obstacles(items, item):
        raise Refused(f"{item.id} {'; '.join(reasons)}")
    store.change(item, working)
    if role == "architect":
        return f"{item.id} is yours"
    if qa.kind(item) and not qa.is_scenario_work(item):
        return qa.start(store.load(), item.id)
    target = repo.target(item)
    place = repo.worktree(item.id, f"task/{item.id}", target)
    said = f"{item.id} is yours; work in {place}, compare with {target}"
    fresh = item.status in DEVELOPMENT and repo.contains(target, f"task/{item.id}")
    if fresh and (files := repo.bring_develop(place, target)):
        said += f"\n{target} is without the latest develop, because of: {', '.join(files)}"
    return said


def _claimed(items, args):
    item = find(items, args.id)
    if item.status not in RETURNS:
        raise Refused(f"{item.id} is {item.status}; nobody is working on it")
    role = QUEUES[queue_of(item)][0]
    if args.role not in (role, "main"):
        raise Refused(f"{item.id} is {item.status}; it is with: {role}")
    return item


def _held_directly(items, args):
    item = _claimed(items, args)
    if item.status == "In QA" and not qa.kind(item):
        raise Refused(f"{item.id} is tested with its group; name the group's entry instead")
    return item


def unclaim(items, args):
    item = _held_directly(items, args)
    records = store.record(item, args.role, "given back", note=args.note)
    store.change(item, queue_of(item), records=records)
    qa.free_members(items, item)
    return f"{item.id} is {queue_of(item)} again"


def submit(items, args):
    item = _claimed(items, args)
    if item.status == "In QA" and qa.is_scenario_work(item):
        return qa.submit(item, args)
    if item.status not in ("In TDD", "In Progress"):
        raise Refused(f"{item.id} is {item.status}; there is nothing to submit")
    folder, base = repo.folder(item.id), repo.target(item)
    try:
        if item.status == "In TDD":
            return _submit_tests(item, args, folder, base)
        checks.moved_since_return(item, folder, args.note)
        results = checks.development(item, folder, base, settings.load())
    except Refused as failure:
        # The task stays with its developer; the record is for the sprint evaluation.
        reason = str(failure).splitlines()[0]
        store.change(item, records=store.record(item, args.role, "checks failed", note=reason))
        raise
    commit = repo.head(cwd=folder)
    facts = checks.facts(item, folder, base, results)
    records = store.record(
        item, args.role, "submitted", commit=commit, note=args.note,
        checks=results, lines=checks.lines(folder, base),
    )  # fmt: skip
    store.change(item, "Ready for Review", submitted=commit, facts=facts, records=records)
    return f"{item.id} is ready for review; now: task --as {args.role} wait {item.id}"


def _submit_tests(item, args, folder, base):
    if not args.note:
        raise Refused("explain why each new test fails: --note")
    again = item.meta.get("locked")
    locked = checks.tdd(item, folder, base, settings.load())
    records = store.record(item, args.role, "tests ready", commit=locked["commit"], note=args.note)
    # Corrected tests that pass leave the developer nothing to do.
    failure = ""
    if again and item.meta.get("submitted"):
        results, failure = checks.passing(folder, base)
        if results:
            facts = checks.facts(item, folder, base, results)
            store.change(
                item, "Ready for Review",
                locked=locked, submitted=locked["commit"], facts=facts, records=records,
            )  # fmt: skip
            return f"{item.id} is ready for review; the code passes the corrected tests"
        records[-1]["failed"] = failure.splitlines()[0]
    store.change(item, item.meta["lane"], locked=locked, records=records)
    said = f"{item.id} is {item.meta['lane']}"
    return f"{said}; the code doesn't pass yet: {failure}" if failure else said


def give_pass(items, args):
    item = _held_directly(items, args)
    if item.status == "In QA" and not qa.is_scenario_work(item):
        return qa.give_pass(items, item, args)
    if item.status != "In Review":
        raise Refused(f"{item.id} is {item.status}; there is no review to pass")
    folder, target = repo.folder(item.id), repo.target(item)
    if repo.head(cwd=folder) != item.meta["submitted"]:
        raise Refused(f"{item.id} has moved since it was submitted; the review doesn't count")
    if problem := checks.join(folder, target):
        # Another task's work is in the way, so it says nothing about this one.
        said = _send_back(
            item, args.role, "dev", [{"kind": "blocking", "text": problem}], counts=False
        )
        return f"{said}: {problem}"
    records = store.record(
        item, args.role, "passed with remarks" if args.minor else "passed",
        commit=item.meta["submitted"], note=args.note, findings=_findings(args),
    )  # fmt: skip
    if qa.kind(item):
        return qa.finish(item, records)
    store.change(item, "Ready for QA", records=records)
    return f"{item.id} passed and joined {target}"


def _findings(args):
    return [
        {"kind": kind, "text": text}
        for kind in ("blocking", "repeat", "minor")
        for text in getattr(args, kind)
    ]


def give_back(items, args):
    item = find(items, args.id)
    from_queue = args.role == "main" and item.status in DEVELOPMENT and args.to == "architect"
    item = item if from_queue else _claimed(items, args)
    if not args.blocking and not args.repeat:
        raise Refused("only blocking findings return a task: --blocking or --repeat")
    if item.status == "In QA" and qa.kind(item):
        if qa.kind(item) == "regression":
            return qa.report_defects(items, item, args)
        raise Refused("return the task at fault, or give the entry back: unclaim ID --note WHY")
    if qa.kind(item):  # scenarios in review have only one author
        args.to = "dev"
    if not from_queue and args.to not in RETURNS[item.status]:
        raise Refused(f"from {item.status} a task can go to: {', '.join(RETURNS[item.status])}")
    if args.to == "user":
        return _ask_user(item, args)
    if item.status == "In QA":
        qa.stop_test(items, item)
    if args.to == "architect":
        records = store.record(item, args.role, "returned", findings=_findings(args))
        store.change(item, "TODO", records=records)
        return f"{item.id} goes back to the Architect"
    return _send_back(item, args.role, args.to, _findings(args))


def _send_back(item, role, to, findings, *, counts=True):
    """Return a task for more work, with more help each time it is stuck (design section 6)."""
    if qa.kind(item):
        store.change(
            item, "Ready for QA", records=store.record(item, role, "returned", findings=findings)
        )
        return f"{item.id} is Ready for QA, with {len(findings)} findings"
    returns, level = item.meta.get("returns", 0) + counts, item.meta.get("level", 0)
    repeated = any(finding["kind"] == "repeat" for finding in findings)
    if repeated or (level == 0 and returns >= 2):  # noqa: PLR2004
        level += 1
    # Levels: 0 Sonnet, 1 Opus, 2 the Architect, 3 a second Architect, 4 the user.
    status = "Ready for TDD" if to == "tdd" and item.meta.get("tdd") else item.meta["lane"]
    if repeated and level > 1:
        status = "TODO" if level < 4 else "User Refinement Needed"  # noqa: PLR2004
    why = limits.reached(item, returning=True) if counts and status != "TODO" else ""
    if why and status != "User Refinement Needed":
        status = "TODO"
        why = f"{why} since the Architect sent it on: the way is wrong, not only the last repair"
    records = store.record(item, role, "returned", findings=findings, note=why)
    store.change(item, status, records=records, returns=returns, level=level)
    said = f"{item.id} is {status}, with {len(findings)} findings"
    return f"{said}; it {why}" if why else said


def _ask_user(item, args):
    """The user is asked only when a second Architect can't settle it either (section 8)."""
    unresolved = item.meta.get("unresolved", 0) + 1
    status = "TODO" if unresolved == 1 else "User Refinement Needed"
    records = store.record(item, args.role, "unresolved", findings=_findings(args))
    store.change(item, status, records=records, unresolved=unresolved)
    return f"{item.id} goes to {'a second Architect' if unresolved == 1 else 'the user'}"


def hold(items, args):
    item = _held_directly(items, args)
    said = holds.hold(items, args, item)
    qa.free_members(items, item)
    return said


def ready(items, _args):
    """What can be taken now, finished work first (design section 13), and what takes too long."""
    lines = [*map(row, startable(items)), *limits.too_long(items)]
    left = sprint.minutes_left(items)
    if left is not None and left <= 0:
        lines += sprint.clock(items)
    return "\n".join(lines) or "nothing is ready"


def startable(items):
    """What needs a new agent: nobody who already knows the task waits for it."""
    order = list(QUEUES)
    waiting_items = [
        i for i in items.values()
        if i.status in order and not waiting.kept(i) and not obstacles(items, i)
        and not _being_split(items, i)
    ]  # fmt: skip
    return sorted(waiting_items, key=lambda item: (order.index(item.status), qa.rank(item)))


def _being_split(items, item):
    """Its Architect is still at work: on the whole, or routing the parts after the split."""
    parent = items.get(item.parent)
    if item.status != "TODO" or parent is None or item.meta.get("records"):
        return False
    if parent.status != "Split":
        return parent.status == "In Analysis"
    split = datetime.fromisoformat(parent.meta["records"][-1]["at"])
    return datetime.now(UTC) - split < timedelta(minutes=ROUTING_MINUTES)


def row(item):
    return f"{item.id}  {QUEUES[item.status][0]}  {model_for(item)}  {item.title}"
