"""The command line. Implements: design section 16."""

import argparse
import os
import sys

from task import holds, planning, release, repo, sprint, store, views, work
from task.rules import COMMANDS, ROLES, Refused


def init(_items, _args):
    store.init()  # commits its settings, which `develop` should start with
    repo.init()
    return "ready"


def _fields(command):
    command.add_argument("--goal")
    command.add_argument("--ac", dest="criteria", action="append", metavar="CRITERION")
    command.add_argument("--req", dest="requirements", action="append", metavar="NUMBER")
    command.add_argument("--scope", action="append", metavar="PATH")
    command.add_argument("--out", action="append", help="what must not be attempted")
    command.add_argument("--link", dest="links", action="append", help="architecture section")
    command.add_argument("--group")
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

    def command(name, action, *positional):
        added = commands.add_parser(name)
        added.set_defaults(action=action)
        for argument in positional:
            added.add_argument(argument)
        return added

    command("init", init)
    add = command("add", planning.add, "title")
    add.add_argument("--epic", action="store_true")
    add.add_argument("--parent")
    add.add_argument("--covers", action="append", default=[], metavar="AC-N")
    add.add_argument("--defect-of")
    add.add_argument("--about", help="QA: the criterion or defect a scenario is for")
    _fields(add)
    _fields(command("edit", planning.edit, "id"))
    propose = command("propose", planning.propose, "title")
    propose.add_argument("--goal")
    propose.add_argument("--parent")
    command("approve", planning.approve, "id")
    command("answer", planning.answer, "id", "note")
    command("cancel", planning.cancel, "id").add_argument("--note", required=True)
    route = command("route", planning.route, "id")
    route.add_argument("to", choices=("tdd", "dev", "devops"))
    route.add_argument("--only", action="append", default=[], metavar="AC-N")
    route.add_argument("--note")
    command("split", planning.split, "id")

    command("show", views.show, "id")
    command("next", work.ready)
    command("holds", holds.listing)
    command("board", views.board)
    command("stats", views.stats)

    command("claim", work.claim, "id")
    command("unclaim", work.unclaim, "id").add_argument("--note", required=True)
    give_back = command("return", work.give_back, "id")
    give_back.add_argument("--to", choices=("dev", "tdd", "architect", "user"))
    _findings(give_back)

    command("submit", work.submit, "id").add_argument("--note")
    give_pass = command("pass", work.give_pass, "id")
    give_pass.add_argument("--note")
    give_pass.add_argument("--minor", action="append", default=[], metavar="FINDING")
    give_pass.set_defaults(blocking=[], repeat=[])
    hold = command("hold", work.hold, "id")
    for name in ("--reason", "--until", "--why"):
        hold.add_argument(name, required=True)
    command("resume", holds.resume, "id")

    steps = commands.add_parser("sprint").add_subparsers(required=True)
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
    close.add_argument("--unfinished")

    uses = commands.add_parser("env").add_subparsers(required=True)
    uses.add_parser("list").set_defaults(action=release.listing)
    for name, action in (("take", release.take), ("free", release.free)):
        use = uses.add_parser(name)
        use.set_defaults(action=action)
        use.add_argument("name")
    uses.choices["take"].add_argument("--for", dest="purpose", required=True, metavar="ID")
    publish = command("publish", release.publish, "version")
    publish.add_argument("--approved", action="store_true", help="the user has said yes")
    return parser


def main(argv):
    args = _parser().parse_args(argv)
    try:
        if args.role is None and args.command != "init":
            raise Refused("say who you are: --as ROLE")  # noqa: TRY301
        role = args.role or "main"
        if role not in COMMANDS[args.command]:
            raise Refused(f"{role} may not use `task {args.command}`")  # noqa: TRY301
        print(args.action({} if args.command == "init" else store.load(), args))
    except Refused as refusal:
        print(refusal, file=sys.stderr)
        return 1
    return 0
