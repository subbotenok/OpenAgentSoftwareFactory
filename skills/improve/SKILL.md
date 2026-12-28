---
name: improve
description: Improves the factory's own agents and skills by comparing versions, and decides whether a skill from another project may be taken over. Use it between epics when a sprint evaluation proposes a change, when an agent keeps making the same mistake, or when the user wants to adopt, port or compare a skill or agent.
---

# Improving agents and skills

Change them only between epics: during a sprint you couldn't tell what made the result better or worse.

## Find what to change

`task stats` gives the figures; compare them with the last sprint's.

| Figure | Good sign | If not |
|---|---|---|
| Units per criterion | falls, or stays while tasks get harder | tasks too small, or agents read too much |
| Returns per task | below one, also for large tasks | criteria unclear, or tasks too large |
| Tokens at the start | about 12,000 | an agent has tools or skills it doesn't need |
| Caches lost | near zero | agents end or pause where they should `task wait` |
| Defects found after review | falls | what the review, the tests or a tool should have seen |

Ask in this order: can a **script** find or do it (a lint rule, a check in `task submit`, a line in the project's
report)? Can the **task** carry it? Only then change an **instruction**, best by removing text. In the first
comparison longer instructions found no more faults than short ones.

## Compare

1. Write down the problem, its evidence, one change, and what you expect to see. Agree on a token limit with the user.
2. Use Anthropic's **skill-creator** skill for the change and the comparison
   (`/plugin install skill-creator@claude-plugins-official`).
3. Compare the current version (A) with the changed one (B): the same finished tasks or planted faults, the same
   model, at least three runs each. Keep some cases that you don't look at while writing.
4. Let scripts grade what they can (hidden tests, deliberate breaks), and an agent that doesn't know the versions the
   rest.
5. B wins if it is better by more than two runs of A differ, or as good for fewer tokens.
6. Show the user a short summary; they decide. Raise the plugin's version, and note rejected ideas.

Cases for `claude plugin eval` are in `${CLAUDE_PLUGIN_ROOT}/evals/`.

## Taking a skill from elsewhere

All of these must hold: it was written for Anthropic's models (others serve as ideas only); its licence allows
changes and fits the AGPL, and its notice and origin go into `THIRD_PARTY.md`; you have read all of it, scripts
included; it beats working without it in a comparison.
