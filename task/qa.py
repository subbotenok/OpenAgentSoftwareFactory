"""The QA queue: one queue for all of QA's work. Implements: design section 10."""

from task import checks, repo, settings, store
from task.rules import BEFORE_ROUTING, CLOSED, Refused

# What is closest to `develop` comes first.
KINDS = ("test", "scenarios", "regression", "upkeep")
TEXT_ONLY = ".md"


def kind(item):
    """Which QA entry an item is, or None for an ordinary task."""
    return item.meta.get("qa")


def _entries(items, wanted, group):
    return [i for i in items.values() if kind(i) == wanted and i.meta.get("group") == group]


def group_members(items, group):
    """The tasks a group consists of."""
    return [
        item
        for item in items.values()
        if item.meta.get("group") == group
        and not kind(item)
        and item.status not in ("Cancelled", "Split")
    ]


def _uncovered(members, ref):
    """Criteria that no scenario names."""
    folder = settings.load()["paths"]["scenarios"]
    text = repo.run("grep", "-h", "-e", "", ref, "--", folder).stdout
    return [
        f"{item.id} AC-{n}"
        for item in members
        for n in range(1, len(item.meta["criteria"]) + 1)
        if not checks.names(text, item.id, f"AC-{n}")
    ]


# --- Filling the queue ---


def check_group_is_open(items, group):
    if any(entry.status == "Done" for entry in _entries(items, "test", group)):
        raise Refused(f"group {group} is already in develop; choose another group")


def fill_queue(group, epic):
    """Once a task is routed, its group needs scenarios and a test."""
    with repo.lock("qa-queue"):  # two Architects may finish at the same moment
        items = store.load()
        scenarios = _entries(items, "scenarios", group)
        routed = [item for item in group_members(items, group) if item.status not in BEFORE_ROUTING]
        missing = _uncovered(routed, repo.group_branch(group))
        if missing and all(entry.status in CLOSED for entry in scenarios):
            _create(f"Write scenarios for group {group}", "scenarios", epic, group=group)
        if all(entry.status == "Cancelled" for entry in _entries(items, "test", group)):
            _create(f"Test group {group}", "test", epic, group=group)


def _create(title, wanted, epic=None, **meta):
    return store.create(title, "Ready for QA", parent=epic, qa=wanted, **meta)


def add_upkeep(args):
    if not args.about:
        raise Refused("name the criterion or defect the scenario is for: --about")
    return _create(args.title, "upkeep", about=args.about)


def settle(item):
    """After something closed: close what only waited for it, and start the regression test."""
    with repo.lock("qa-queue"):
        items = store.load()
        group = item.meta.get("group")
        if group and not group_members(items, group):
            for entry in (*_entries(items, "scenarios", group), *_entries(items, "test", group)):
                if entry.status not in CLOSED:
                    store.change(entry, "Cancelled")
        while item.parent:
            items = store.load()
            item = items[item.parent]
            if not _close_parent(item, [i for i in items.values() if i.parent == item.id]):
                return


def _close_parent(parent, children):
    """A split task closes with its last subtask, an epic after its regression test."""
    if any(child.status not in CLOSED for child in children):
        return False
    finished = [child for child in children if child.status == "Done"]
    if parent.kind != "epic" or any(kind(child) == "regression" for child in finished):
        store.change(parent, "Done")
        return True
    if finished:
        _create(f"Regression test after epic {parent.title}", "regression", parent.id)
    return False


# --- Working on an entry ---


def obstacles(items, entry):
    if not kind(entry):
        tests = _entries(items, "test", entry.meta["group"])
        return [f"is tested with its group, in {', '.join(test.id for test in tests)}"]
    if kind(entry) == "regression":
        return _waits(items[other] for other in entry.meta.get("defects", []))
    if kind(entry) == "upkeep":
        return []
    group = entry.meta["group"]
    members = group_members(items, group)
    if kind(entry) == "scenarios":
        return [f"waits for the analysis of {i.id}" for i in members if i.status in BEFORE_ROUTING]
    found = _waits(_entries(items, "scenarios", group), "scenarios")
    found += [
        f"waits for {i.id} ({i.status})"
        for i in members
        if i.status not in ("Ready for QA", "In QA")
    ]
    # What was brought here early reaches `develop` only after its own group has been tested.
    found += [
        f"waits for {i.id} ({i.status}), brought from its group" for i in _brought(items, group)
    ]
    if not found and (missing := _uncovered(members, repo.group_branch(group))):
        found.append(f"has no scenarios for {', '.join(missing)}")
    return found


def _brought(items, group):
    """Reviewed but untested work of other groups that is in this group's branch."""
    branch = repo.group_branch(group)
    return [
        item
        for item in items.values()
        if item.meta.get("group") not in (None, group)
        and item.status not in CLOSED
        and item.meta.get("submitted")
        and repo.contains(branch, item.meta["submitted"])
    ]


def _waits(others, what=""):
    return [
        f"waits for {what} {i.id} ({i.status})".replace("  ", " ")
        for i in others
        if i.status not in CLOSED
    ]


def start(items, entry_id):
    """Prepare what is tested, after the entry has been claimed."""
    entry = items[entry_id]
    if kind(entry) == "regression":
        place = repo.detached(entry.id, "develop")
        store.change(entry, commit=repo.head(cwd=place))
        return f"{entry.id} is yours; deploy from {place}"
    for member in group_members(items, entry.meta["group"]):
        store.change(member, "In QA")
    place = repo.worktree(entry.id, repo.group_branch(entry.meta["group"]), "develop")
    before = repo.head(cwd=place)
    if files := repo.merge(place, "develop"):
        # Nobody's fault, so no task is returned.
        _test_later(entry, merged_by_hand=True)
        raise Refused(
            f"{entry.id} can't be tested yet: conflict with develop in {', '.join(files)}\n"
            f"Settle it in {place}: `git merge develop`, keep what both sides meant, commit, and "
            "claim again. If code must be rewritten for that, return the task it belongs to."
        )
    # Tasks may have passed with a short selection, so the whole suite runs here in any case.
    fresh = (
        entry.meta.get("merged_by_hand")
        or repo.head(cwd=place) != before
        or settings.load()["commands"].get("full_test")
    )
    problem = checks.together(place, "develop") if fresh else None
    store.change(entry, commit=None if problem else repo.head(cwd=place), merged_by_hand=False)
    if problem:
        return f"{entry.id} can't be tested: {problem}\nReturn the task at fault."
    return f"{entry.id} is yours; deploy from {place}"


def free_members(items, entry, besides=None):
    """The other tasks of a group wait again when its test stops."""
    if kind(entry) == "test":
        for member in group_members(items, entry.meta["group"]):
            if member.status == "In QA" and member is not besides:
                store.change(member, "Ready for QA")


def _test_later(entry, **meta):
    free_members(store.load(), entry)  # its tasks may have changed since the command began
    store.change(entry, "Ready for QA", **meta)


def stop_test(items, member):
    """One task goes back, so the whole group is tested again later."""
    for entry in _entries(items, "test", member.meta["group"]):
        free_members(items, entry, besides=member)
        store.change(entry, "Ready for QA")


def submit(entry, args):
    """Scenarios join at once; scripts among them are code, so they are reviewed first."""
    folder, target = repo.folder(entry.id), repo.target(entry)
    files = checks.committed(folder, target)
    checks.moved_since_return(entry, folder, args.note)
    place = settings.load()["paths"]["scenarios"]
    if outside := [path for path in files if not checks.under(path, [place])]:
        raise Refused(f"QA changes only {place}: {', '.join(outside)}")
    if kind(entry) == "scenarios":
        members = group_members(store.load(), entry.meta["group"])
        if missing := _uncovered(members, repo.head(cwd=folder)):
            raise Refused(f"no scenario names: {', '.join(missing)}")
    commit = repo.head(cwd=folder)
    only_text = all(path.endswith(TEXT_ONLY) for path in files)
    found = (
        checks.commands(folder, settings.load(), steps=("format", "lint")) if not only_text else {}
    )
    records = store.record(
        entry, args.role, "submitted", commit=commit, note=args.note, checks=found
    )
    if only_text:
        if problem := checks.join(folder, target):
            raise Refused(problem)
        return finish(entry, records)
    facts = {"proved": checks.passed_steps(found, settings.load()), "tests": [], "report": ""}
    store.change(entry, "Ready for Review", submitted=commit, facts=facts, records=records)
    return f"{entry.id} has scripts, so it is ready for review"


def finish(entry, records):
    store.change(entry, "Done", records=records)
    repo.remove(entry.id)
    settle(entry)
    return f"{entry.id} is Done; its folder is gone, so go back to {repo.root()}"


def give_pass(items, entry, args):
    commit = entry.meta.get("commit")
    if not commit:
        raise Refused(f"{entry.id} was not tested: it could not be joined with develop")
    records = store.record(entry, args.role, "passed", commit=commit, note=args.note)
    if kind(entry) == "regression":
        return finish(entry, records)
    if repo.head(repo.group_branch(entry.meta["group"])) != commit:
        raise Refused(f"the group has moved since {commit[:10]}, which is what was tested")
    if not repo.fast_forward("develop", commit) and not _join_documents(entry):
        _test_later(entry)
        raise Refused(
            f"not passed: develop has got other code since the test started. {entry.id} waits in "
            "the queue again: claim it and repeat the test"
        )
    for member in group_members(items, entry.meta["group"]):
        store.change(member, "Done")
        repo.remove(member.id)
    for member in group_members(items, entry.meta["group"]):
        settle(member)
    return finish(entry, records)


def _join_documents(entry):
    """Documents that changed in `develop` during a test don't make it worthless."""
    commit, place = entry.meta["commit"], repo.folder(entry.id)
    files = repo.git("diff", "--name-only", f"{commit}...develop").splitlines()
    if not all(path.endswith(TEXT_ONLY) for path in files) or checks.bring_in(place, "develop"):
        return False
    return repo.fast_forward("develop", repo.head(cwd=place))


def report_defects(items, entry, args):
    """A failed regression test: each finding becomes a task for the Main Agent to plan."""
    defects = [
        store.create(text, "Draft", parent=entry.parent, found_in=entry.id)
        for text in args.blocking + args.repeat
    ]
    records = store.record(entry, args.role, "failed", commit=entry.meta["commit"])
    waiting = [i for i in entry.meta.get("defects", []) if items[i].status not in CLOSED]
    store.change(entry, "Ready for QA", defects=waiting + defects, records=records)
    return f"{entry.id} waits for {', '.join(defects)}"


# --- Releasing ---


def check_release(items):
    """What is released must be what the last regression test passed."""
    entries = [item for item in items.values() if kind(item) == "regression"]
    if waiting := [entry.id for entry in entries if entry.status not in CLOSED]:
        raise Refused(f"a regression test is still open: {', '.join(waiting)}")
    place = settings.load()["paths"]["scenarios"]
    if not any(
        entry.status == "Done" and repo.same(entry.meta["commit"], "develop", besides=place)
        for entry in entries
    ):
        new = _create("Regression test before the release", "regression")
        raise Refused(f"develop has not passed a regression test; {new} is now in the queue")


def rank(item):
    return KINDS.index(kind(item)) if kind(item) else 0


def is_scenario_work(item):
    return kind(item) in ("scenarios", "upkeep")
