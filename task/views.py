"""Looking at the work: one task, the board, and the figures for the evaluation (section 12)."""

from collections import Counter
from pathlib import Path

from task import qa, settings, sprint, store, work
from task.planning import find
from task.rules import CATEGORIES, QUEUES


def show(items, args):
    item = find(items, args.id)
    meta = item.meta
    lines = [f"{item.id}  {item.title}", f"Status: {item.status}"]
    if item.parent:
        lines.append(f"Parent: {item.parent}  {items[item.parent].title}")
    lines += [f"Depends on: {other} ({items[other].status})" for other in item.depends]
    lines += _criteria(item)
    for name in sorted(meta.keys() - {"criteria", "records", "lane", "spent"}):
        value = meta[name]
        if value:
            if name == "locked":
                value = value["files"]
            text = ", ".join(map(str, value)) if isinstance(value, list) else value
            lines.append(f"{name.replace('_', ' ').capitalize()}: {text}")
    if meta.get("qa") and meta.get("group"):
        for member in qa.group_members(items, meta["group"]):
            lines += ["", f"{member.id}  {member.title}", *_criteria(member)]
    lines += [
        f"Part: {child.id}  {child.title} ({child.status})"
        for child in items.values()
        if child.parent == item.id
    ]
    if meta.get("qa") == "regression" and item.parent:
        epic = items[item.parent]
        lines += ["", f"Success criteria of {epic.id}", *_criteria(epic)]
    for entry in meta.get("records", []):
        lines += ["", *_record(entry)]
    return "\n".join(lines)


def _criteria(item):
    return [f"AC-{n}: {text}" for n, text in enumerate(item.meta.get("criteria", []), 1)]


def _record(entry):
    head = f"[{entry['at']}] {entry['stage']}, {entry['role']}: {entry['result']}"
    labels = {"commit": "commit", "lines": "lines, all rounds and roles", "note": "note"}
    rest = [f"  {label}: {entry[name]}" for name, label in labels.items() if name in entry]
    rest += [f"  {step}: {result}" for step, result in entry.get("checks", {}).items()]
    return [head, *rest, *(f"  {f['kind']}: {f['text']}" for f in entry.get("findings", []))]


def _line(items, item):
    waits = work.obstacles(items, item) if item.status in QUEUES else ()
    return f"{item.id}  {item.title}  since {item.updated}" + "".join(f"; {why}" for why in waits)


def board(items, _args):
    lines = []
    for status in CATEGORIES:
        here = [item for item in items.values() if item.status == status]
        if here and status not in ("Done", "Cancelled"):
            lines.append(f"{status} ({len(here)})")
            lines += [f"  {_line(items, item)}" for item in here]
    working = sum(CATEGORIES.get(item.status) == "wip" for item in items.values())
    lines.append(f"In work: {working}, agents allowed: {settings.load()['limits']['agents']}")
    return "\n".join(lines)


def stats(items, _args):
    """Figures for the evaluation: the current sprint, or everything if none is open."""
    groups = sprint.groups(items)
    chosen = [i for i in items.values() if not groups or i.meta.get("group") in groups]
    results = Counter(
        f"{entry['stage']}: {entry['result']}"
        for item in chosen
        for entry in item.meta.get("records", [])
    )
    statuses = Counter(item.status for item in chosen)
    lines = [f"{status}: {count} now" for status, count in sorted(statuses.items())]
    lines += [f"{result} {count}" for result, count in sorted(results.items())]
    helped = [item.id for item in chosen if item.meta.get("level")]
    spending = Counter()
    runs = Counter()
    for item in chosen:
        for run in item.meta.get("spent", []):
            who = f"{run['worker']} {run['model']}"
            spending[who] += run["tokens"]
            runs[who] += 1
    lines += [f"{who}: {spending[who]} tokens in {runs[who]} runs" for who in sorted(runs)]
    return "\n".join([*lines, f"Needed more than Sonnet: {', '.join(helped) or 'none'}"])


def about():
    """The legal notice that every version has to show (NOTICE, AGPL section 7b)."""
    return (Path(__file__).parents[1] / "NOTICE").read_text().strip()


def spent(items, args):
    """What one agent used. Only the session that started it knows, so the Main Agent tells us."""
    item = find(items, args.id)
    run = {"worker": args.worker, "model": args.model, "tokens": args.tokens}
    store.change(item, spent=[*item.meta.get("spent", []), run])
    return f"{item.id}: {args.tokens} tokens noted"
