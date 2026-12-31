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

# Queue: (role that takes from it, status while that role works)
QUEUES = {
    "Ready for QA": ("qa", "In QA"),
    "Ready for Review": ("reviewer", "In Review"),
    "Ready for Dev": ("developer", "In Progress"),
    "Ready for DevOps": ("devops", "In Progress"),
    "Ready for TDD": ("tdd", "In TDD"),
    "TODO": ("architect", "In Analysis"),
}
DEVELOPMENT = ("Ready for TDD", "Ready for Dev", "Ready for DevOps")

WORKERS = ("architect", "tdd", "developer", "devops", "reviewer", "qa")
ROLES = ("main", *WORKERS)
COMMANDS = {
    "init": ("main",),
    "add": ("main", "architect", "qa"),
    "edit": ("main", "architect"),
    "correct": ("main", "architect", "tdd", "developer", "devops"),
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
    "wait": ("main", "developer", "devops", "reviewer", "qa"),
    "claim": WORKERS,
    "unclaim": ROLES,
    "route": ("architect",),
    "split": ("architect",),
    "submit": ("tdd", "developer", "devops", "qa"),
    "pass": ("reviewer", "qa"),
    "return": WORKERS,
    "hold": WORKERS,
    "resume": ROLES,
    "sprint": ("main",),
    "bring": ("main",),
    "run": ROLES,
    "env": ("qa", "developer", "devops", "main"),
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
