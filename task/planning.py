"""From an idea to a routed task. Implements: design sections 3, 4 and 8 (the analysis)."""

import re

from task import checks, documents, limits, qa, repo, settings, store
from task.rules import AUTHORS, BEFORE_ROUTING, CLOSED, Refused, author_of

FIELDS = (
    "goal", "words", "criteria", "examples", "requirements", "scope", "out", "links", "like",
    "group", "complex", "stage", "author",
)  # fmt: skip


def find(items, task_id):
    if task_id not in items:
        raise Refused(f"there is no task {task_id}")
    return items[task_id]


def epic_of(items, item):
    while item.parent:
        item = items[item.parent]
    return item if item.kind == "epic" else None


def stage_of(items, item):
    """Its own stage, or that of the nearest parent that has one."""
    while item and not item.meta.get("stage"):
        item = items.get(item.parent)
    return item.meta["stage"] if item else None


def _given(items, args):
    if args.words and args.role != "main":
        raise Refused("--words is what the user said; only the Main Agent hears that")
    if args.like and find(items, args.like).meta.get("like"):
        raise Refused(f"{args.like} follows a pattern itself; name that one")
    return {name: getattr(args, name) for name in FIELDS if getattr(args, name)}


def add(items, args):
    if args.epic:
        if args.role != "main":
            raise Refused("only the Main Agent adds epics")
        return store.create(args.title, "Open", kind="epic", **_given(items, args))
    if args.role == "qa":
        return qa.add_upkeep(args)
    meta = _given(items, args)
    parent = find(items, args.parent) if args.parent else None
    if parent is None or parent.kind == "epic":
        if args.role != "main":
            raise Refused("use `task propose` for something new")
        status = "Draft"
    else:
        # A subtask carries criteria its parent already got approved, so it needs no approval.
        if parent.status != "In Analysis":
            raise Refused(f"{parent.id} is {parent.status}; subtasks are added during analysis")
        status = "TODO"
        meta = {"group": parent.meta.get("group")} | meta | {"covers": args.covers}
        covered = [_criterion(parent, name) for name in args.covers]
        meta["criteria"] = covered + meta.get("criteria", [])
    return store.create(
        args.title, status, parent=args.parent, depends=args.depends,
        defect_of=args.defect_of, **meta,
    )  # fmt: skip


def _criterion(item, name, kind="criteria", letters="AC"):
    number = re.fullmatch(rf"{letters}-(\d+)", name)
    texts = item.meta.get(kind, [])
    if not number or not 1 <= int(number[1]) <= len(texts):
        raise Refused(f"{item.id} has no {name}")
    return texts[int(number[1]) - 1]


def propose(items, args):
    if args.parent:
        find(items, args.parent)
    note = store.create(args.title, "Draft", parent=args.parent, goal=args.goal, by=args.role)
    return f"{note}: recorded as a Draft; go on with your own task"


def edit(items, args):
    item = find(items, args.id)
    allowed = ("In Analysis",) if args.role in AUTHORS else ("Draft", "TODO", "Open")
    parent = items.get(item.parent)
    part = item.status == "TODO" and parent and parent.status == "In Analysis"
    if item.status not in allowed and not part:
        raise Refused(f"{item.id} is {item.status}; you may edit: {', '.join(allowed)}")
    if item.status == "In Analysis":
        _is_led_by(item, args.role)
    if args.like == item.id:
        raise Refused("a task can't be its own pattern")
    for link in args.links or ():
        documents.check_link(link)
    other = item.status == "In Analysis" and args.author and args.author != args.role
    store.change(item, "TODO" if other else None, title=args.title, **_given(items, args))
    store.depend(item, args.depends)
    if args.group:
        qa.settle(item)  # the group it leaves may be empty now
    return f"{item.id} changed" + (f"; it waits for a {args.author} now, so end" if other else "")


def correct(items, args):
    """What is learned after routing reaches the next agent. A new criterion replaces the old one,
    whose text goes into the record, so that nobody works by an outdated one. Tests and code that
    were made for the old one go back with it: a decision that stands in a note only is overlooked.
    """
    item = find(items, args.id)
    if item.status in (*BEFORE_ROUTING, *CLOSED):
        raise Refused(f"{item.id} is {item.status}; only routed, open tasks are corrected")
    if args.role != "main":
        if _decides(args) or args.back_to or args.depends or args.words or not args.scope:
            raise Refused("you may only add files to the scope: --scope; return the task for more")
        if item.status not in ("In TDD", "In Progress"):
            raise Refused(f"{item.id} is {item.status}; it is not with you")
        if not item.meta.get("tdd"):
            _check_guarded(item, args.scope)
    note, texts = args.note, {}
    for kind, letters, given in (("criteria", "AC", args.ac), ("examples", "EX", args.ex)):
        texts[kind] = list(item.meta.get(kind, []))
        for name, text in given:
            note += f"\n{name} was: {_criterion(item, name, kind, letters)}"
            texts[kind][int(name.partition("-")[2]) - 1] = text
    records = store.record(item, args.role, "corrected", note=note)
    scope = [*item.meta.get("scope", []), *args.scope]
    words = [*item.meta.get("words", []), *args.words]
    status = _status_after(item, args)
    store.change(item, status, records=records, scope=scope, words=words, **texts)
    store.depend(item, args.depends)
    said = f"{item.id} corrected; it is {status}"
    if not (_decides(args) or args.scope or args.depends or args.back_to):
        said += (
            "\nIf this note decides what is wanted, change the criterion or example too: --ac, --ex"
        )
    return said


def _decides(args):
    return args.ac or args.ex


def _status_after(item, args):
    """Where a corrected task goes on: with the tests, with the code, or where it is."""
    routed = ("Ready for Dev", "Ready for DevOps", "In Progress", "Ready for Review", "In Review")
    if args.back_to:
        if item.status not in routed or not item.meta.get("tdd"):
            raise Refused(f"{item.id} is {item.status}; only a task with tests by TDD goes back")
        return "Ready for TDD"
    if _decides(args) and item.status in routed:
        if item.meta.get("locked"):
            raise Refused(f"the tests of {item.id} say the old thing: add --back-to tdd")
        if item.status.endswith("Review"):
            return item.meta["lane"]  # the code says the old thing
    return item.status


def approve(items, args):
    """The user has agreed. An epic is approved with its breakdown (design section 3)."""
    item = find(items, args.id)
    if args.parent:
        if find(items, args.parent).kind != "epic" or item.parent:
            raise Refused("--parent gives an epic to a proposal that has none")
        store.move(item, args.parent)
        items = store.load()
        item = items[item.id]
    if item.kind == "epic":
        chosen = [i for i in items.values() if i.status == "Draft" and epic_of(items, i) == item]
    elif item.status != "Draft":
        raise Refused(f"{item.id} is {item.status}, not a Draft")
    elif not epic_of(items, item):
        raise Refused(f"{item.id} belongs to no epic; name one: --parent EPIC")
    else:
        chosen = [item]
    for draft in chosen:
        store.change(draft, "TODO")
    return f"approved: {', '.join(draft.id for draft in chosen) or 'nothing was waiting'}"


def answer(items, args):
    item = find(items, args.id)
    if item.status != "User Refinement Needed":
        raise Refused(f"{item.id} is {item.status}; it has no open question")
    records = store.record(item, args.role, "answered", note=args.note)
    store.change(item, "TODO", records=records, level=min(1, item.meta.get("level", 0)))
    return f"{item.id} goes back to analysis"


def cancel(items, args):
    item = find(items, args.id)
    if item.status in CLOSED:
        raise Refused(f"{item.id} is already {item.status}")
    if item.status in ("Ready for QA", "In QA") and not qa.kind(item):
        raise Refused(f"{item.id} has joined its group; plan a task that removes it instead")
    records = store.record(item, args.role, "cancelled", note=args.note)
    store.change(item, "Cancelled", records=records)
    qa.settle(item)
    return f"{item.id} cancelled"


def route(items, args):
    """Finish the analysis. Everything the later roles rely on must be there."""
    item = _in_analysis(items, args)
    missing = [
        name for name in ("criteria", "examples", "scope", "group") if not item.meta.get(name)
    ]
    if missing:
        raise Refused(f"{item.id} still needs: {', '.join(missing)}")
    if stage_of(items, item) == "layout":
        raise Refused(
            f"{item.id} is at the stage layout: the user approves the layout before anything is "
            "built; then the Main Agent sets --stage mvp"
        )
    _check_requirements(item)
    _check_circle(items, item.meta["group"])
    meta = {}
    if args.to == "tdd":
        names = [f"AC-{n}" for n in range(1, len(item.meta["criteria"]) + 1)]
        for name in args.only:
            _criterion(item, name)
        meta["tdd"] = args.only or names
    else:
        _check_guarded(item, item.meta["scope"])
    lane = "Ready for DevOps" if author_of(item) == "devops" else "Ready for Dev"
    qa.check_group_is_open(items, item.meta["group"])
    store.change(
        item, "Ready for TDD" if args.to == "tdd" else lane, lane=lane,
        records=store.record(item, args.role, f"routed to {args.to}", note=args.note),
        **limits.start_anew(item), **meta,
    )  # fmt: skip
    epic = epic_of(items, item)
    qa.fill_queue(item.meta["group"], epic.id if epic else None)
    return f"{item.id} is ready for {args.to}; QA has entries for group {item.meta['group']}"


def _in_analysis(items, args):
    item = find(items, args.id)
    if item.status != "In Analysis":
        raise Refused(f"{item.id} is {item.status}, not In Analysis")
    _is_led_by(item, args.role)
    return item


def _is_led_by(item, role):
    if role != "main" and author_of(item) != role:
        raise Refused(f"{item.id} is with: {author_of(item)}")


def _check_guarded(item, scope):
    """Where a mistake loses or falsifies data, somebody else writes the tests (section 8)."""
    places = settings.load()["paths"]["guarded"]
    touched = [
        path for path in scope
        if checks.under(path, places) or any(checks.under(place, [path]) for place in places)
    ]  # fmt: skip
    if touched:
        raise Refused(
            f"{', '.join(touched)} is or holds a guarded place ({', '.join(places)}), where "
            f"another agent writes the tests: route {item.id} tdd, or narrow the scope"
        )


def _check_requirements(item):
    wanted = item.meta.get("requirements", [])
    path = repo.root() / settings.load()["paths"]["requirements"]
    known = path.read_text() if path.exists() else ""
    unknown = [name for name in wanted if not re.search(rf"\b{re.escape(name)}\b", known)]
    if unknown:
        raise Refused(f"{', '.join(unknown)}: not in the requirements document {path.name}")


def _check_circle(items, start):
    """Groups are merged as a whole, so groups that wait for each other would wait forever."""
    waits = {}
    for item in items.values():
        for other in item.depends:
            pair = item.meta.get("group"), items[other].meta.get("group")
            if all(pair) and pair[0] != pair[1] and items[other].status not in CLOSED:
                waits.setdefault(pair[0], set()).add(pair[1])
    reached, todo = set(), [start]
    while todo:
        for group in waits.get(todo.pop(), set()) - reached:
            reached.add(group)
            todo.append(group)
    if start in reached:
        raise Refused(f"group {start} would wait for itself in a circle; regroup the tasks")


def split(items, args):
    item = _in_analysis(items, args)
    children = [child for child in items.values() if child.parent == item.id]
    covered = {name for child in children for name in child.meta.get("covers", ())}
    names = [f"AC-{n}" for n in range(1, len(item.meta.get("criteria", [])) + 1)]
    lost = [name for name in names if name not in covered]
    if lost or not children:
        raise Refused(f"no subtask covers {', '.join(lost) or 'anything'}")
    store.change(item, "Split", records=store.record(item, args.role, "split"))
    return f"{item.id} split into {', '.join(child.id for child in children)}"
