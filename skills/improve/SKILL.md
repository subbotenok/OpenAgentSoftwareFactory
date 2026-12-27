---
name: improve
description: Improves the factory's own agents and skills by comparing versions, and decides whether a skill from another project may be taken over. Use it between epics when a sprint evaluation proposes a change, when an agent keeps making the same mistake, or when the user wants to adopt, port or compare a skill or agent.
---

# Improving agents and skills

Change them only between epics. During a sprint you couldn't tell what made the result better or worse.

## One change at a time

1. Write down the problem with its evidence from the evaluations, and one change that should cure it. Say
   what you expect to see. Often the best change removes text.
2. Use Anthropic's **skill-creator** skill to write the change and run the comparison. If it is missing,
   the user can install it with `/plugin install skill-creator@claude-plugins-official`.
3. Compare the current version (A) with the changed one (B): the same tasks, the same model, at least three
   runs each. Finished tasks with a known outcome and changes with planted faults make good material.
   Keep a few back that you never look at while writing, so that B isn't fitted to its own test.
4. Have the results graded by an agent that doesn't know which version is which.
5. Compare faults found and missed, false alarms, returns and tokens. B wins only by more than two runs of A
   differ from each other. The same quality for fewer tokens is also a win.
6. Show the user a short summary. They decide. Raise the plugin's version when you adopt it, and note
   rejected ideas too, so that nobody tries them again.

Agree on a token limit before you start, because comparisons use the same subscription as the work.

Cases for `claude plugin eval` are in `${CLAUDE_PLUGIN_ROOT}/evals/`.

## Taking a skill from elsewhere

All of these must hold:

- It was written for Anthropic's models. Skills for other models have worked badly here after porting, so
  use them for ideas only.
- Its licence is compatible with the AGPL and allows changes, for example MIT or Apache-2.0. Keep its
  notice and write its origin into `THIRD_PARTY.md`. Without a licence you may not copy it.
- You have read all of it, scripts included. A skill can tell an agent to do anything.
- It beats working without it in a comparison.
