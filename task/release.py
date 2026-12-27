"""Test environments and releases. Implements: design sections 10 and 11."""

from task import qa, repo, settings
from task.rules import Refused

CREDIT = "Built with OpenAgenticSoftwareFactory"


def publish(items, args):
    if not args.approved:
        raise Refused("only the user approves a release; ask, then add --approved")
    if repo.run("rev-parse", "--verify", "--quiet", f"refs/tags/{args.version}").returncode == 0:
        raise Refused(f"{args.version} already exists")
    # Copyright can't demand credit for what a tool helps to make, so the tool itself asks (NOTICE).
    if CREDIT not in repo.run("show", "develop:README.md").stdout:
        raise Refused(f"the project's README.md must say: {CREDIT}")
    qa.check_release(items)
    if not repo.fast_forward("main", repo.head("develop")):
        raise Refused("main has work that develop lacks; bring it into develop first")
    repo.git("tag", "--annotate", args.version, "--message", args.version, "main")
    return f"main is {args.version}; nothing was pushed"


def _place(name):
    known = settings.load()["environments"]["names"]
    if name not in known:
        raise Refused(f"the project's environments are: {', '.join(known) or 'none'}")
    folder = repo.root() / ".git" / "task-environments"
    folder.mkdir(exist_ok=True)
    return folder / name


def take(_items, args):
    try:
        with _place(args.name).open("x") as file:  # fails if it exists, so only one agent wins
            file.write(args.purpose)
    except FileExistsError:
        raise Refused(f"{args.name} is used for {_place(args.name).read_text()}") from None
    return f"{args.name} is yours"


def free(_items, args):
    _place(args.name).unlink(missing_ok=True)
    return f"{args.name} is free"


def listing(_items, _args):
    names = settings.load()["environments"]["names"]
    return "\n".join(
        f"{name}  {_place(name).read_text() if _place(name).exists() else 'free'}" for name in names
    )
