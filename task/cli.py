"""The command line. Implements: design section 16."""

import argparse
import os
import sys
from pathlib import Path

from task import (
    bring,
    documents,
    holds,
    planning,
    release,
    repo,
    running,
    sprint,
    store,
    views,
    waiting,
    work,
)
from task.rules import AUTHORS, COMMANDS, READING, ROLES, STAGES, WORKERS, Refused

WITHOUT_TASKS = ("init", "read", "run")  # they work without the tracker


def init(_items, args):
    store.init(args.prefix)  # commits its settings, which `develop` should start with
    repo.init()
    return "ready"


def _fields(command):
    command.add_argument("--goal")
    command.add_argument(
        "--words", action="append", metavar="QUOTE", help="what the user said, word for word"
    )
    command.add_argument(
        "--example", dest="examples", action="append", metavar='"INPUT -> RESULT"',
        help="repeatable; tests, review and scenarios start from them",
    )  # fmt: skip
    command.add_argument(
        "--author", choices=AUTHORS, help="who leads it from analysis to the end; else developer"
    )
    command.add_argument("--like", metavar="ID", help="the task whose result is the pattern")
    command.add_argument(
        "--ac", dest="criteria", action="append", metavar="CRITERION", help="repeatable"
    )
    command.add_argument(
        "--req", dest="requirements", action="append", metavar="NUMBER", help="repeatable"
    )
    command.add_argument("--scope", action="append", metavar="PATH", help="file or folder")
    command.add_argument("--out", action="append", help="what must not be attempted")
    command.add_argument(
        "--link",
        dest="links",
        action="append",
        metavar='"DOCUMENT SECTION"',
        help="what to read, in the words of `task read`, such as 'architecture 6.1'",
    )
    command.add_argument("--group")
    command.add_argument("--stage", choices=STAGES, help="what counts now; tasks inherit it")
    command.add_argument("--complex", action="store_true")
    command.add_argument("--depends", action="append", default=[], metavar="ID")


def _findings(command):
    command.add_argument("--blocking", action="append", default=[], metavar="FINDING")
    command.add_argument("--repeat", action="append", default=[], metavar="FINDING")
    command.add_argument("--minor", action="append", default=[], metavar="FINDING")


def _parser():  # noqa: PLR0915  # a flat list of all commands is the easiest to read
    parser = argparse.ArgumentParser(prog="task")
    parser.add_argument("--as", dest="role", choices=ROLES, default=os.environ.get("TASK_ROLE"))
    commands = parser.add_subparsers(dest="command", required=True)

    def command(name, purpose, action=None, *positional):
        added = commands.add_parser(name, help=purpose, description=purpose)
        added.set_defaults(action=action)
        for argument in positional:
            added.add_argument(argument)
        return added

    command("init", "set up the tracker and `develop` in this project", init).add_argument(
        "--prefix", help="start of every task id, for good; the folder's name if left out"
    )
    add = command("add", "add an epic, a task, a subtask or a scenario", planning.add, "title")
    add.add_argument("--epic", action="store_true")
    add.add_argument("--parent")
    add.add_argument("--covers", action="append", default=[], metavar="AC-N")
    add.add_argument("--defect-of")
    add.add_argument("--about", help="QA: the criterion or defect a scenario is for")
    _fields(add)
    edit = command(
        "edit",
        "change a task; an option replaces what was there, --depends adds",
        planning.edit,
        "id",
    )
    edit.add_argument("--title")
    _fields(edit)
    correct = command(
        "correct",
        "tell the next agents what changed after a task was routed",
        planning.correct,
        "id",
    )
    correct.add_argument("--note", required=True)
    correct.add_argument("--depends", action="append", default=[], metavar="ID")
    correct.add_argument(
        "--scope", action="append", default=[], metavar="PATH", help="one more file or folder"
    )
    correct.add_argument(
        "--ac", action="append", default=[], nargs=2, metavar=("AC-N", "TEXT"), help="replace AC-N"
    )
    correct.add_argument(
        "--ex", action="append", default=[], nargs=2, metavar=("EX-N", "TEXT"), help="replace EX-N"
    )
    correct.add_argument("--words", action="append", default=[], metavar="QUOTE")
    correct.add_argument(
        "--back-to", choices=("tdd",), help="the tests are wrong now and have to change first"
    )
    propose = command(
        "propose", "note something outside your task as a Draft", planning.propose, "title"
    )
    propose.add_argument("--goal")
    propose.add_argument("--parent")
    approve = command(
        "approve",
        "the user agreed to a Draft, or to an epic with its Drafts",
        planning.approve,
        "id",
    )
    approve.add_argument("--parent", metavar="EPIC", help="the epic that a proposal joins")
    command(
        "answer", "pass on the user's answer to an open question", planning.answer, "id", "note"
    )
    command("cancel", "close a task that won't be done", planning.cancel, "id").add_argument(
        "--note", required=True
    )
    route = command("route", "finish the analysis and go on with the task", work.route, "id")
    route.add_argument(
        "to",
        choices=("dev", "tdd"),
        help="dev: you go on to the finished work; tdd: another agent writes the tests first",
    )  # fmt: skip
    route.add_argument("--only", action="append", default=[], metavar="AC-N")
    route.add_argument("--note")
    command("split", "finish the analysis; the subtasks take over", work.split, "id")

    command("show", "one task with what its next worker needs", views.show, "id").add_argument(
        "--all", action="store_true", help="with every record in full"
    )
    read = command(
        "read",
        "documents by section: `read`, `read DOCUMENT`, `read DOCUMENT SECTION...`, "
        "`read LOG-3`, `read --find WORDS [DOCUMENT...]`",
        documents.read,
    )
    read.add_argument("what", nargs="*")
    read.add_argument("--find", metavar="WORDS", help="which sections contain it (a pattern)")
    read.add_argument("--all", action="store_true", help="a long section with all its parts")
    command(
        "wait",
        "keep your context until your task comes back or is finished; "
        "main: until an agent can be started",
        waiting.wait,
    ).add_argument("id", nargs="?")
    scenarios = command(
        "run",
        "run scenarios whose blocks ```sh are followed by ```expect; prints only failures "
        "and what is left to do by hand",
        running.run,
    )
    scenarios.add_argument("paths", nargs="*", metavar="FILE")
    scenarios.add_argument(
        "--for",
        dest="entry",
        metavar="ID",
        help="all of this QA entry; keeps what they print as proof",
    )
    scenarios.add_argument("--jobs", type=int, default=2)
    scenarios.add_argument("--seconds", type=int, default=300, help="limit for each scenario")
    command("next", "what can be taken now, for all roles, the most urgent first", work.ready)
    command("holds", "tasks on hold, and what they wait for", holds.listing)
    command("board", "all open tasks by status", views.board)
    into = command("bring", "join another group's reviewed work into a group", bring.bring, "into")
    into.add_argument("other")
    into.add_argument("--commit", help="holds both branches, with their conflicts settled")
    command("stats", "figures for the evaluation of the sprint", views.stats)
    command(
        "instructions",
        "what the plugin tells an agent of this role, for a session without the plugin",
    ).add_argument("of", choices=(*WORKERS, "author", "code-rules"))
    command("about", "licence and origin of this program", views.about)

    command("claim", "take a task that is ready for your role", work.claim, "id")
    command("unclaim", "give a task back unfinished", work.unclaim, "id").add_argument(
        "--note", required=True
    )
    give_back = command("return", "send a task back with findings", work.give_back, "id")
    give_back.add_argument(
        "--to",
        choices=("dev", "tdd", "analysis", "user"),
        help="scenarios go back to QA without it",
    )
    _findings(give_back)

    command("submit", "hand in work; runs the checks", work.submit, "id").add_argument("--note")
    give_pass = command("pass", "accept a task or a test", work.give_pass, "id")
    give_pass.add_argument("--note")
    give_pass.add_argument("--minor", action="append", default=[], metavar="FINDING")
    give_pass.set_defaults(blocking=[], repeat=[])
    hold = command("hold", "wait for a condition that can be checked", work.hold, "id")
    hold.add_argument("--reason", required=True)
    hold.add_argument("--until", required=True, help=holds.CONDITIONS)
    hold.add_argument("--why", required=True, help="why the condition can be met")
    resume = command("resume", "go on after a hold", holds.resume, "id")
    resume.add_argument("--note", help="what the user decided or did, after user:...")

    steps = commands.add_parser("sprint", help="plan, extend or close a sprint").add_subparsers(
        required=True
    )
    plan = steps.add_parser("plan")
    plan.set_defaults(action=sprint.plan)
    plan.add_argument("goal")
    plan.add_argument("--group", action="append", required=True)
    plan.add_argument("--try", dest="steps", action="append", required=True)
    extend = steps.add_parser("extend")
    extend.set_defaults(action=sprint.extend)
    extend.add_argument("--group", action="append", required=True)
    close = steps.add_parser("close")
    close.set_defaults(action=sprint.close)
    close.add_argument(
        "--partly", nargs=2, action="append", default=[], metavar=("ID", "WHY"),
        help="a begun task that isn't finished, and what kept it",
    )  # fmt: skip

    uses = commands.add_parser("env", help="take and free test environments").add_subparsers(
        required=True
    )
    uses.add_parser("list").set_defaults(action=release.listing)
    for name, action in (("take", release.take), ("free", release.free)):
        use = uses.add_parser(name)
        use.set_defaults(action=action)
        use.add_argument("name")
    uses.choices["take"].add_argument("--for", dest="purpose", required=True, metavar="ID")
    publish = command("publish", "release `develop` to `main`", release.publish, "version")
    publish.add_argument("--approved", action="store_true", help="the user has said yes")
    return parser


def main(argv):
    args = _parser().parse_args(argv)
    if args.command in ("about", "instructions"):  # they work anywhere
        print(views.about() if args.command == "about" else views.instructions(args.of))
        return 0
    try:
        args.folder = Path.cwd()
        os.chdir(repo.root())  # the caller may stand in a worktree that this command removes
        if args.role is None and args.command not in ("init", *READING):
            raise Refused("say who you are: --as ROLE")  # noqa: TRY301
        role = args.role or "main"
        if role not in COMMANDS[args.command]:
            raise Refused(f"{role} may not use `task {args.command}`")  # noqa: TRY301
        print(args.action({} if args.command in WITHOUT_TASKS else store.load(), args))
    except Refused as refusal:
        print(refusal, file=sys.stderr)
        return 1
    return 0
