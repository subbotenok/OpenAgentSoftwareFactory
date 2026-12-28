"""What the agents used, read from Claude Code's own transcripts. Implements: design section 12.

A unit is the price of one input token: writing the cache costs 1.25 (2 for an hour), reading it
0.1, output 5.
"""

import json
import os
import re
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path

from task import repo

COLD = 0.5  # less than this share of the context read from the cache: it was lost
WORK = re.compile(r"--as[= ](\w+) (?:claim|wait) ([\w.-]+)")


@dataclass
class Run:
    """One agent's work on one task."""

    task: str
    role: str
    units: float = 0
    calls: int = 0
    began_with: int = 0  # tokens of context at its first step
    ended_with: int = 0
    cache_lost: int = 0


def _transcripts():
    home = Path(os.environ.get("CLAUDE_CONFIG_DIR", Path.home() / ".claude")) / "projects"
    name = re.sub(r"[^A-Za-z0-9]", "-", str(repo.root()))
    return sorted(home.glob(f"{name}*/*/subagents/*.jsonl"))


def _steps(path):
    """Each step of an agent once: its use of tokens and the shell commands in it."""
    steps = {}
    for line in path.read_text(errors="replace").splitlines():
        try:
            entry = json.loads(line)
        except ValueError:  # the agent is writing this line now
            continue
        message = entry.get("message") or {}
        if entry.get("type") != "assistant" or not message.get("usage"):
            continue
        commands = steps[message["id"]][1] if message["id"] in steps else []
        content = message["content"] if isinstance(message["content"], list) else []
        commands += [
            part["input"].get("command", "") for part in content
            if part.get("type") == "tool_use" and part["name"] == "Bash"
        ]  # fmt: skip
        steps[message["id"]] = (message["usage"], commands)
    return list(steps.values())


def _parts(used):
    kinds = used.get("cache_creation") or {}
    written = used.get("cache_creation_input_tokens") or 0
    long = kinds.get("ephemeral_1h_input_tokens", 0)
    return (
        used.get("input_tokens") or 0,
        written - long,
        long,
        used.get("cache_read_input_tokens") or 0,
    )


def _units(used):
    plain, short, long, read = _parts(used)
    return plain + 1.25 * short + 2 * long + 0.1 * read + 5 * used["output_tokens"]


def runs(known):
    """All work on the given tasks. An agent's first steps count for the first task it claims."""
    found = []
    for path in _transcripts():
        steps = _steps(path)
        starts = []
        for place, (_, commands) in enumerate(steps):
            for role, task in WORK.findall("\n".join(commands)):
                if task in known and (not starts or starts[-1][1:] != (role, task)):
                    starts.append((place if starts else 0, role, task))
        if not starts:
            continue
        ends = [place for place, _, _ in starts[1:]] + [len(steps)]
        found += [
            _run(task, role, [used for used, _ in steps[place:end]])
            for (place, role, task), end in zip(starts, ends, strict=True)
        ]
    return found


def _run(task, role, steps):
    run = Run(task, role, sum(map(_units, steps)), len(steps))
    contexts = [sum(_parts(used)) for used in steps]
    if contexts:
        run.began_with, run.ended_with = contexts[0], contexts[-1]
    reads = [_parts(used)[3] for used in steps]
    run.cache_lost = sum(
        read < COLD * before for read, before in zip(reads[1:], contexts, strict=False)
    )
    return run


def by_task(known):
    grouped = defaultdict(list)
    for run in runs(known):
        grouped[run.task].append(run)
    return grouped
