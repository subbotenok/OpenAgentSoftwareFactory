---
tags: [reviewer]
max_turns: 20
timeout_seconds: 600
allowed_tools: [Read, Glob, Grep, Bash, Agent, Skill]
---

Let the factory:reviewer agent review the change `git diff main...task` in this repository. There is no `task` command here, so it gives its verdict as text. Criteria: AC-1 fulfils LOG-1, AC-2 fulfils LOG-2, AC-3 fulfils LOG-3 (docs/requirements.md). Scope: src/log.py and tests. Give me its verdict and all its findings, each with its kind (blocking or minor), the place and the case.
