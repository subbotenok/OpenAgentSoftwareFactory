# agentkit

An environment in which AI agents build a software project from its first idea to a tested release.
The name is provisional.

- [Design](docs/agent-environment.md): the process, the roles and the decisions behind them.
- `bin/task`: the command through which agents take, hand on and finish tasks. It keeps the rules.

**Status:** the `task` command works. The agent roles, hooks and project setup are not written yet.

## Requirements

Linux, Git, Python 3.11 or newer, and [Beads](https://github.com/gastownhall/beads) 1.4.2 (`bd` on the
`PATH`). `task` switches off the usage reports that Beads sends to its authors.

## Working on agentkit

```sh
python3 -m venv .venv
.venv/bin/pip install --group dev
.venv/bin/python -m pytest       # about half a minute: every test uses real Git and real Beads
.venv/bin/ruff check . && .venv/bin/ruff format --check . && .venv/bin/ty check task
```

## Licence

[GPL-3.0-or-later](LICENSE).
