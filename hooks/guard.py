"""Keeps each agent to its role, its worktree and the `task` command.

Claude Code calls this before a tool runs. It stops mistakes and shortcuts. It is no protection
against an agent that means to get around it. Implements: design section 16, the hard limits.
"""

import json
import re
import shlex
import sys
from itertools import pairwise
from pathlib import Path

ASSIGNMENT = re.compile(r"[A-Za-z_]\w*=")
SEPARATORS = set(";&|()\n")


def project(folder):
    """The project's main folder, if this is a project run by the factory."""
    for place in (folder, *folder.parents):
        # A worktree carries its own copy of the settings; the project is the folder above it.
        if (place / "factory.toml").exists() and place.parent.name != ".worktrees":
            return place
    return None


def commands(text):
    """The simple commands in a shell text, each as a list of words."""
    reader = shlex.shlex(text, posix=True, punctuation_chars=";&|()\n")
    reader.whitespace = " \t\r"
    reader.commenters = ""
    found, words = [], []
    try:
        for word in reader:
            if set(word) <= SEPARATORS:
                found.append(words)
                words = []
            else:
                words.append(word)
    except ValueError:  # an open quote: judge by what could be read
        pass
    return [words for words in [*found, words] if words]


def objection(words, role):
    """Why a command is refused: (decision, reason), or None."""
    settings = []
    while words and ASSIGNMENT.match(words[0]):
        settings.append(words[0])
        words = words[1:]
    if not words:
        return None
    program, rest = Path(words[0]).name, words[1:]
    if program == "bd":
        return "deny", "use `task`; calling Beads directly skips the rules of the process"
    if program == "git":
        return _git(rest, role)
    if program == "task":
        named = [word.removeprefix("--as=") for word in rest if word.startswith("--as=")]
        named += [after for word, after in pairwise(rest) if word == "--as"]
        named += [s.partition("=")[2] for s in settings if s.startswith("TASK_ROLE=")]
        if any(name != role for name in named):
            return "deny", f"you are {role}; say `task --as {role}` and leave the rest to others"
    return None


def _git(words, role):
    while words and words[0].startswith("-"):  # options before the subcommand
        words = words[2:] if words[0] in ("-C", "-c") else words[1:]
    if not words:
        return None
    if words[0] == "push":
        if role == "main":
            return "ask", "a push needs the user's word each time"
        return "deny", "only the Main Agent pushes, after the user has agreed"
    shared = words[0] == "checkout" and {"main", "develop"} & set(words[1:])
    if role != "main" and (shared or words[0] in ("switch", "update-ref", "worktree")):
        return "deny", "stay on your task's branch; `task` moves the shared branches"
    return None


def judge(event):
    root = project(Path(event["cwd"]))
    if root is None:
        return None
    role = event.get("agent_type", "main").rpartition(":")[2] if "agent_id" in event else "main"
    given = event["tool_input"]
    if event["tool_name"] == "Bash":
        found = (objection(words, role) for words in commands(given["command"]))
        return next((each for each in found if each), None)
    path = (Path(event["cwd"]) / (given.get("file_path") or given["notebook_path"])).resolve()
    outside = path.is_relative_to(root.resolve()) and ".worktrees" not in path.parts
    if role != "main" and outside:
        return "deny", "work in the worktree that `task claim` printed, not in the main folder"
    return None


def main():
    if answer := judge(json.load(sys.stdin)):
        decision, reason = answer
        said = {
            "hookEventName": "PreToolUse",
            "permissionDecision": decision,
            "permissionDecisionReason": reason,
        }
        print(json.dumps({"hookSpecificOutput": said}))


if __name__ == "__main__":
    main()
