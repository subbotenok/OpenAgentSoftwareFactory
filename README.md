# OpenAgentSoftwareFactory (OASF)

An open environment in which AI agents build software, from the first idea to a tested release. You decide
what is built and released. Agents analyse, write tests, implement, review and test it task by task.

```
  you + Main Agent --> one author per task --> Reviewer --> QA --> develop --> you --> main
      goals, your      architect, developer    one fresh    real    automatic   approve
      own words        or DevOps: examples,    reader       use                 releases
                       tests and the work
```

- **Rules are enforced by a program, not by hope.** The `task` command checks every step: who may do it,
  whether the tests really fail first and pass later, and whether the change stays in its scope.
- **Nothing is lost in handovers.** One agent takes a task from its analysis to the finished work, and your own words and concrete
  examples stand in it. Where a mistake would lose or falsify data, another agent writes the tests first.
- **What a tool can check, no agent checks.** The reviewer sees what the tools have proved, and a report of changed lines
  that no test protects.
- **Every requirement can be found** in the code, tests and scenarios by its number.
- **For any language or technology.** A project names its own commands and rules.
- **It improves by measurement.** Changes to the agents are adopted only if a comparison shows a gain.

**Status: early.** Eleven sprints of a real project, FreeBallroomComp, were built with versions before 0.2.
That one author leads a task is new in 0.2 and hasn't been measured yet. The plugin as
a whole, with its hook, hasn't been run in Claude Code yet: there the agents got their instructions from files.

## Requirements

Linux or macOS (tested only on Linux), Git, Python 3.11 or newer, and
[Claude Code](https://code.claude.com). [Beads](https://github.com/gastownhall/beads), which stores the
tasks, is installed by the setup.

## Installation

```sh
git clone https://github.com/subbotenok/OpenAgentSoftwareFactory.git
cd YOUR_PROJECT
claude --plugin-dir PATH/TO/OpenAgentSoftwareFactory
```

Start every session in the project this way; without `--plugin-dir` there are no agents, no `task` and no
limits. Then say "Set up this project with the factory". The Main Agent installs what is missing, switches off the
usage reports of Beads (those of Claude Code follow your Claude Code settings), asks you what it can't find out itself, and writes the project's settings.

## What is here

| Folder | Contents |
|---|---|
| `task/`, `bin/` | the `task` command and the setup script |
| `agents/` | one file for each role |
| `skills/` | how to set up, lead and improve, how agents work on a task, and the rules for all code |
| `hooks/` | stops an agent that leaves its role |
| `templates/` | the files a project starts with |
| `evals/` | test cases for the agents |
| `docs/` | the [design](docs/agent-environment.md): the process and the reasons for it |

## Working on the factory

```sh
python3 -m venv .venv && .venv/bin/pip install --group dev   # pip 25.1 or newer
.venv/bin/python -m pytest       # about half a minute: every test uses real Git and real Beads
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/ty check task hooks
claude plugin validate .
```

Contributions are welcome, see [CONTRIBUTING.md](CONTRIBUTING.md).

## Licence

[AGPL-3.0-or-later](LICENSE), with the attribution terms in [NOTICE](NOTICE). In short:

- Use it for anything, also commercially, free of charge.
- If you pass on a changed version, or let others use one over a network, its source code must be available
  under the same licence.
- You may sell copies. The notice that names this project, and says that it is free of charge, must stay.
- **What you build with it is yours**, under any licence. We ask you to write "Built with
  OpenAgentSoftwareFactory" in its README, and `task publish` checks this. It is a request and a check, not a
  condition of the licence: the AGPL doesn't extend to a program's output.
- The files in `templates/` are under the [MIT License](templates/LICENSE), because they become part of your
  project.

What it depends on: [THIRD_PARTY.md](THIRD_PARTY.md).
