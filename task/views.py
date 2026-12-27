"""Reading the tracker. Nothing here changes it."""

from collections import Counter

from task import settings, sprint
from task.planning import find
from task.rules import CATEGORIES


def show(items, args):
    item = find(items, args.id)
    meta = item.meta
    lines = [f"{item.id}  {item.title}", f"Status: {item.status}"]
    if item.parent:
        lines.append(f"Parent: {item.parent}  {items[item.parent].title}")
    lines += [f"Depends on: {other} ({items[other].status})" for other in item.depends]
    lines += [f"AC-{n}: {text}" for n, text in enumerate(meta.get("criteria", []), 1)]
    for name in sorted(meta.keys() - {"criteria", "records"}):
        value = meta[name]
        if value:
            text = ", ".join(map(str, value)) if isinstance(value, list) else value
            lines.append(f"{name.replace('_', ' ').capitalize()}: {text}")
    for entry in meta.get("records", []):
        lines += ["", *_record(entry)]
    return "\n".join(lines)


def _record(entry):
    head = f"[{entry['at']}] {entry['stage']}, {entry['role']}: {entry['result']}"
    rest = [f"  {name}: {entry[name]}" for name in ("commit", "lines", "note") if name in entry]
    rest += [f"  {step}: {result}" for step, result in entry.get("checks", {}).items()]
    return [head, *rest, *(f"  {f['kind']}: {f['text']}" for f in entry.get("findings", []))]


def board(items, _args):
    lines = []
    for status in CATEGORIES:
        here = [item for item in items.values() if item.status == status]
        if here and status not in ("Done", "Cancelled"):
            lines.append(f"{status} ({len(here)})")
            lines += [f"  {item.id}  {item.title}  since {item.updated}" for item in here]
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
    return "\n".join([*lines, f"Needed more than Sonnet: {', '.join(helped) or 'none'}"])
