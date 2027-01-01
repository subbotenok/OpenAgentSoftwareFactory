"""Looking at the work: one task, the board, and the figures for the evaluation (section 12)."""

import re
from collections import Counter, defaultdict
from dataclasses import replace
from pathlib import Path
from statistics import median

from task import documents, limits, qa, repo, settings, sprint, usage, waiting, work
from task.planning import find, stage_of
from task.rules import AUTHORS, CATEGORIES, QUEUES, STAGES, taker

SIZES = (("small (up to 4 criteria)", 4), ("medium (5 to 8 criteria)", 8))
ALWAYS = ("corrected", "answered", "resumed")  # records that change what is wanted


def show(items, args):
    """A task as its next worker needs it; --all prints every record in full."""
    item = find(items, args.id)
    meta = item.meta
    lines = [f"{item.id}  {item.title}", f"Status: {item.status}"]
    lines += _said(items, item)
    lines += _fits(items, meta)
    if meta.get("minutes") or meta.get("returns"):
        lines.append(f"So far: {limits.line(item)}")
    if stage := stage_of(items, item):
        lines.append(f"Stage: {stage} - {STAGES[stage]}.")
    if item.parent:
        lines.append(f"Parent: {item.parent}  {items[item.parent].title}")
    lines += [f"Depends on: {other} ({items[other].status})" for other in item.depends]
    lines += _criteria(item)
    lines += [f"Requirement {_requirement(number)}" for number in meta.get("requirements", [])]
    lines += _fields(meta)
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
    if meta.get("facts") and item.status in ("Ready for Review", "In Review"):
        lines += ["", *_facts(meta["facts"])]
    if pattern := items.get(meta.get("like")):
        lines.append(f"Build it like: {pattern.id}  {pattern.title}; its files: "
                     f"{', '.join(pattern.meta.get('scope', []))}")  # fmt: skip
    if args.role == "reviewer" and not args.all:
        item = _without_reasons(item)
    return "\n".join([*lines, *_records(item, whole=args.all)])


def _said(items, item):
    """The user's own words, with those about the whole first: nobody works from a retelling."""
    quotes = []
    while item:
        quotes = [*item.meta.get("words", []), *quotes]
        item = items.get(item.parent)
    return [f'The user said: "{quote}"' for quote in quotes]


def _without_reasons(item):
    """For the first review: who has read the author's reasons tends to share their mistakes."""
    entries = item.meta.get("records", [])
    if any(entry["role"] == "reviewer" for entry in entries):
        return item
    kept = []
    for entry in entries:
        if entry["role"] in AUTHORS and entry["result"] != "corrected" and "note" in entry:
            doubts = [row for row in entry["note"].splitlines() if row.startswith("Doesn't fit:")]
            hidden = (
                "left out, so that you judge for yourself; "
                "if the task isn't clear without it, that is a finding"
            )
            entry = entry | {"note": "\n".join([*doubts, hidden])}  # noqa: PLW2901
        kept.append(entry)
    return replace(item, meta=item.meta | {"records": kept})


def _fields(meta):
    lines = []
    hidden = {
        "criteria",
        "examples",
        "words",
        "like",
        "fresh",
        "requirements",
        "records",
        "lane",
        "facts",
        "stage",
    }
    hidden |= {
        "partly",
        "carried",
        "returns",
        "returns_before",
        "minutes",
        "minutes_before",
        "since",
    }
    for name in sorted(meta.keys() - hidden):
        value = meta[name]
        if value:
            if name == "locked":
                value = value["files"]
            text = ", ".join(map(str, value)) if isinstance(value, list) else value
            label = "Read" if name == "links" else name.replace("_", " ").capitalize()
            lines.append(f"{label}: {text}")
    return lines


def _records(item, *, whole):
    entries = item.meta.get("records", [])
    old = [] if whole else _outdated(entries)
    lines = []
    for entry in entries:
        lines += [_head(entry)] if entry in old else ["", *_record(entry)]
    if old:
        lines += ["", f"Older records are shortened; all of them: task show {item.id} --all"]
    return lines


def _requirement(number):
    return documents.requirement(repo.root(), number) or number


def _facts(facts):
    lines = ["Proved by tools for the submitted commit; don't check it again:"]
    lines += [f"  {fact}" for fact in facts["proved"]]
    if facts["tests"]:
        lines += ["Tests that name each criterion (what they prove is for you to judge):"]
        lines += [f"  {row}" for row in facts["tests"]]
    if facts["report"]:
        lines += ["Report of the project's tools, to be judged by you:"]
        lines += [f"  {row}" for row in facts["report"].splitlines()]
    return lines


def _outdated(entries):
    """Records of rounds that later ones have replaced: all but the last of each kind."""
    last = {(entry["role"], entry["result"]): entry for entry in entries}
    return [
        entry for entry in entries
        if entry["result"] not in ALWAYS and last[entry["role"], entry["result"]] is not entry
    ]  # fmt: skip


def news(item):
    """What an agent that waited doesn't know yet: the records since its own last one."""
    entries = item.meta.get("records", [])
    role = taker(item)
    mine = [place for place, entry in enumerate(entries) if entry["role"] == role]
    lines = []
    for entry in entries[mine[-1] + 1 if mine else 0 :]:
        lines += _record(entry)
    if item.status == "In Review":
        reviewed = [e["commit"] for e in entries if e["result"] == "submitted"][-2:]
        if len(reviewed) == 2:  # noqa: PLR2004
            lines.append(f"What changed since your review: git diff {reviewed[0][:10]}..HEAD")
        lines += _facts(item.meta["facts"]) if item.meta.get("facts") else []
    return "\n".join(lines)


def _criteria(item):
    return [
        f"{letters}-{n}: {text}"
        for kind, letters in (("criteria", "AC"), ("examples", "EX"))
        for n, text in enumerate(item.meta.get(kind, []), 1)
    ]


def _head(entry):
    return f"[{entry['at']}] {entry['stage']}, {entry['role']}: {entry['result']}"


def _record(entry):
    labels = {
        "commit": "commit",
        "lines": "lines, all rounds and roles",
        "note": "note",
        "failed": "the code does not pass yet",
    }
    rest = [f"  {label}: {entry[name]}" for name, label in labels.items() if name in entry]
    rest += [f"  {step}: {result}" for step, result in entry.get("checks", {}).items()]
    return [
        _head(entry),
        *rest,
        *(f"  {f['kind']}: {f['text']}" for f in entry.get("findings", [])),
    ]


def _line(items, item):
    waits = work.obstacles(items, item) if item.status in QUEUES else ()
    keeps = "; its agent waits for it" if waiting.kept(item) else ""
    spent = f"; {limits.line(item)}" if CATEGORIES.get(item.status) == "wip" else ""
    return f"{item.id}  {item.title}  since {item.updated}{spent}{keeps}" + "".join(
        f"; {why}" for why in (*waits, *work.too_early(items, item))
    )


def _fits(items, meta):
    """What the work is held against, before it starts and before it is handed on."""
    lines = []
    if (now := sprint.current(items)) and meta.get("group") in now.meta["groups"]:
        lines.append(f"Goal of the sprint: {now.title}")
    if prototype := settings.load()["paths"].get("prototype"):
        lines.append(f"The user approved: {prototype}")
    if meta.get("partly"):
        lines.append(f"Partially complete in an earlier sprint: {meta['partly']}")
    return lines


def board(items, _args):
    lines = []
    for status in CATEGORIES:
        here = [item for item in items.values() if item.status == status]
        if here and status not in ("Done", "Cancelled"):
            lines.append(f"{status} ({len(here)})")
            lines += [f"  {_line(items, item)}" for item in here]
    working = sum(CATEGORIES.get(item.status) == "wip" for item in items.values())
    lines += limits.too_long(items) + limits.halfway(items) + sprint.clock(items)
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
    routed = [i for i in chosen if i.meta.get("lane")]
    if routed:
        counts = Counter(e["result"] for i in routed for e in i.meta.get("records", []))
        lines.append(
            f"For each of {len(routed)} tasks: {counts['returned'] / len(routed):.1f} returns, "
            f"{counts['corrected'] / len(routed):.1f} corrections after the analysis"
        )
    helped = [item.id for item in chosen if item.meta.get("level")]
    lines.append(f"Needed more than Sonnet: {', '.join(helped) or 'none'}")
    return "\n".join([*lines, *_costs(chosen)])


def _costs(chosen):
    """Tokens by role, by task and by size, so that the next sprint can be cut better."""
    used = usage.by_task({item.id for item in chosen})
    if not used:
        return ["No transcripts of agents were found, so there are no figures of cost"]
    lines = ["", "Cost in thousand units (1 = one new input token):"]
    roles = defaultdict(list)
    for run in (run for runs in used.values() for run in runs):
        roles[run.role].append(run)
    lines += [
        f"{role}: {_thousand(runs)} in {len(runs)} runs, {sum(r.calls for r in runs)} steps, "
        f"starts with {median(r.began_with for r in runs):,.0f} tokens, "
        f"cache lost {sum(r.cache_lost for r in runs)} times"
        for role, runs in sorted(roles.items(), key=lambda pair: -_units(pair[1]))
    ]
    lines += ["", "task | criteria | lines | returns | minutes | units | per criterion"]
    sizes = defaultdict(list)
    for item in chosen:
        if qa.kind(item) or item.id not in used:
            continue
        count = len(item.meta.get("criteria", []))
        units = _units(used[item.id])
        returns = item.meta.get("returns", 0)
        sizes[_size(count)].append((count, units, returns))
        written = [e["lines"] for e in item.meta.get("records", []) if "lines" in e][-1:]
        lines.append(
            f"{item.id} | {count} | {written[0] if written else '-'} | {returns} | "
            f"{limits.total_minutes(item):.0f} | "
            f"{units:.0f} | {units / max(1, count):.0f}"
        )
    lines += [""] + [
        f"{size}: {len(rows)} tasks, "
        f"{sum(units for _, units, _ in rows) / max(1, sum(n for n, _, _ in rows)):.0f} units per "
        f"criterion, {sum(returns for _, _, returns in rows) / len(rows):.1f} returns per task"
        for size, rows in sorted(sizes.items())
    ]
    return lines


def _size(criteria):
    return next((name for name, most in SIZES if criteria <= most), "large (9 or more criteria)")


def _units(runs):
    return sum(run.units for run in runs) / 1000


def _thousand(runs):
    return f"{_units(runs):,.0f}"


def about():
    """The legal notice that every version has to show (NOTICE, AGPL section 7b)."""
    return (Path(__file__).parents[1] / "NOTICE").read_text().strip()


def instructions(role):
    """What the plugin gives an agent of a role, for sessions that run without the plugin."""
    home = Path(__file__).parents[1]
    if (skill := home / "skills" / role / "SKILL.md").exists():
        return skill.read_text().split("---\n", 2)[2].strip() + "\n"
    texts = [(home / "agents" / f"{role}.md").read_text()]
    head = texts[0].split("---")[1]
    skills = re.findall(r"^  - ([\w-]+)$", head, re.MULTILINE)
    texts += [(home / "skills" / name / "SKILL.md").read_text() for name in skills]
    return "\n".join(text.split("---\n", 2)[2].strip() + "\n" for text in texts)
