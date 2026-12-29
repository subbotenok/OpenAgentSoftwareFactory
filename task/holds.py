"""On Hold: paused work with a condition that can be checked. Implements: design section 5."""

from datetime import UTC, datetime

from task import checks, repo, store
from task.planning import find
from task.rules import Refused, queue_of

COMMAND_SECONDS = 60
CONDITIONS = "task:ID, date:YYYY-MM-DD, command:... or user:WHAT IS NEEDED"


def hold(items, args, item):
    _state(items, args.until)  # refuses a condition that can't be checked
    place = repo.folder(item.id)
    if place.exists() and (left := repo.git("status", "--porcelain", cwd=place)):
        raise Refused(f"commit your work first:\n{left}")
    paused = {"reason": args.reason, "until": args.until, "why": args.why, "back": queue_of(item)}
    records = store.record(item, args.role, "on hold", note=args.reason)
    store.change(item, "On Hold", hold=paused, records=records)
    return f"{item.id} is on hold until {args.until}"


def resume(items, args):
    item = find(items, args.id)
    if item.status != "On Hold":
        raise Refused(f"{item.id} is {item.status}, not On Hold")
    paused = item.meta["hold"]
    asks_user = paused["until"].startswith("user:")
    if asks_user and args.role != "main":
        raise Refused(f"{item.id} waits for the user: {paused['until']}")
    if asks_user and not args.note:
        raise Refused("say what the user decided or did: --note")
    by_word = args.role == "main" and args.note  # a condition may have become pointless
    if not asks_user and not by_word and _state(items, paused["until"]) != "met":
        raise Refused(f"{item.id} still waits: {paused['until']}; main ends it with --note")
    records = store.record(item, args.role, "resumed", note=args.note)
    store.change(item, paused["back"], hold=None, records=records)
    return f"{item.id} is {paused['back']} again"


def listing(items, _args):
    paused = [item for item in items.values() if item.status == "On Hold"]
    rows = [
        f"{item.id}  {_state(items, item.meta['hold']['until'])}  {item.meta['hold']['until']}"
        f"  ({item.meta['hold']['reason']})"
        for item in paused
    ]
    return "\n".join(rows) or "nothing is on hold"


def _state(items, until):
    """met, waiting, or never."""
    kind, _, value = until.partition(":")
    if value and kind == "user":
        return "waiting for the user"
    if value and kind == "command":
        met, _ = checks.run_command(value, repo.root(), COMMAND_SECONDS)
        return "met" if met else "waiting"
    if kind == "task" and value in items:
        return {"Done": "met", "Cancelled": "never"}.get(items[value].status, "waiting")
    if kind == "date":
        try:
            return "met" if datetime.now(UTC).date().isoformat() >= _date(value) else "waiting"
        except ValueError:
            pass
    raise Refused(f"--until must be {CONDITIONS}")


def _date(text):
    return datetime.strptime(text, "%Y-%m-%d").replace(tzinfo=UTC).date().isoformat()
