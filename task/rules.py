"""Statuses, roles and who may do what. Implements: design sections 4, 8 and 16."""


class Refused(Exception):  # noqa: N818  # a refusal is an answer, not an error in the program
    """The command would break a rule. The text tells the agent what to do instead."""


# Beads needs a category for each status: only `done` ones count as closed there.
CATEGORIES = {
    "Draft": "frozen",
    "TODO": "active",
    "In Analysis": "wip",
    "User Refinement Needed": "frozen",
    "Ready for TDD": "active",
    "In TDD": "wip",
    "Ready for Dev": "active",
    "Ready for DevOps": "active",
    "In Progress": "wip",
    "Ready for Review": "active",
    "In Review": "wip",
    "Ready for QA": "active",
    "In QA": "wip",
    "On Hold": "frozen",
    "Split": "frozen",
    "Done": "done",
    "Cancelled": "done",
}
# How far a feature is developed now. Every agent reads the text in `task show`.
STAGES = {
    "layout": "show the user how it will look, clickable, with invented data. No program code, "
    "tests or review before they approve it",
    "mvp": "the normal way works from end to end, soon. Build, test and block only for that, for "
    "lost or wrong data, and for a foundation that would have to be rewritten. Propose the rest",
    "full": "all normal ways and the failures that users meet often. Propose the rare ones",
    "polish": "the rare failures and small remarks that were proposed before",
}
CLOSED = ("Done", "Cancelled")
BEFORE_ROUTING = ("Draft", "TODO", "In Analysis", "User Refinement Needed")

# Queue: (role that takes from it, status while that role works). "author": see `taker`
QUEUES = {
    "Ready for QA": ("qa", "In QA"),
    "Ready for Review": ("reviewer", "In Review"),
    "Ready for Dev": ("author", "In Progress"),
    "Ready for DevOps": ("author", "In Progress"),
    "Ready for TDD": ("tdd", "In TDD"),
    "TODO": ("author", "In Analysis"),
}
DEVELOPMENT = ("Ready for TDD", "Ready for Dev", "Ready for DevOps")

# Each leads a task of its own kind from the analysis to the finished work, side by side with the
# others and never one after the other on the same task: what isn't handed over can't be understood
# in two ways. The Reviewer and QA stay apart, so that somebody still could.
AUTHORS = ("architect", "developer", "devops")
WORKERS = (*AUTHORS, "tdd", "reviewer", "qa")
ROLES = ("main", *WORKERS)
COMMANDS = {
    "init": ("main",),
    "add": ("main", *AUTHORS, "qa"),
    "edit": ("main", *AUTHORS),
    "correct": ("main", *AUTHORS, "tdd"),
    "instructions": ROLES,
    "propose": ROLES,
    "approve": ("main",),
    "answer": ("main",),
    "cancel": ("main",),
    "next": ROLES,
    "show": ROLES,
    "holds": ROLES,
    "board": ROLES,
    "stats": ROLES,
    "read": ROLES,
    "wait": ("main", *AUTHORS, "reviewer", "qa"),
    "claim": WORKERS,
    "unclaim": ROLES,
    "route": AUTHORS,
    "split": AUTHORS,
    "submit": ("tdd", *AUTHORS, "qa"),
    "pass": ("reviewer", "qa"),
    "return": ROLES,
    "hold": WORKERS,
    "resume": ROLES,
    "sprint": ("main",),
    "bring": ("main",),
    "run": ROLES,
    "env": ("qa", *AUTHORS, "main"),
    "publish": ("main",),
}
READING = (
    "run",
    "instructions",
    "read",
    "show",
    "next",
    "holds",
    "board",
    "stats",
)  # anyone may look, without --as


def queue_of(item):
    """The queue a claimed task came from, and goes back to."""
    if item.status == "In Progress":
        return item.meta["lane"]
    return next(queue for queue, (_, working) in QUEUES.items() if working == item.status)


def author_of(item):
    """Which of the parallel roles leads this task."""
    old = "devops" if item.meta.get("lane") == "Ready for DevOps" else "developer"
    return item.meta.get("author") or old


def taker(item):
    """The role that takes this task from its queue, or has taken it."""
    role = QUEUES[queue_of(item) if item.status not in QUEUES else item.status][0]
    return author_of(item) if role == "author" else role
