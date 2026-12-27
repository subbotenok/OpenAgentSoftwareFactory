# Contributing

Everyone is welcome: with a bug report, a better instruction for an agent, a skill, code or a question.

## What to know first

- The [design](docs/agent-environment.md) explains the process and the reasons behind it. If your change
  alters the process, change the design in the same commit.
- **Simple first.** Less code is better than more. The rules in
  [`skills/code-rules`](skills/code-rules/SKILL.md) apply here too.
- A rule that code can enforce belongs in `task/`. Instructions in `agents/` and `skills/` are for judgement.
- `task` uses only Python's standard library.

## Changing code

Write a failing test first. The tests drive the real command with real Git and real Beads; nothing is
mocked. The README has the commands.

## Changing agents and skills

Say which mistake the change should prevent, and show a comparison with the current version, as the
[`improve`](skills/improve/SKILL.md) skill describes. A shorter text with the same result is an improvement.

Skills from elsewhere: see [THIRD_PARTY.md](THIRD_PARTY.md) and the `improve` skill. Never submit text or
code that belongs to an employer, or that has no licence.

## Terms

Contributions are under the project's licence, the AGPL-3.0-or-later with the terms in [NOTICE](NOTICE), and
under the MIT License in `templates/`. You keep your copyright. Sign off each commit (`git commit -s`) to
confirm the [Developer Certificate of Origin](https://developercertificate.org/).
