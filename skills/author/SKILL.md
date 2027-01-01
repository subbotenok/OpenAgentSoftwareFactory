---
name: author
description: How one agent of OpenAgentSoftwareFactory leads a task from its analysis through tests and code to the accepted review. Preloaded into the architect, developer and DevOps agents; use it whenever you lead a task of a project that has a factory.toml.
---

# Leading a task from the analysis to the end

The task is yours until its review has passed. You analyse it, write its tests and do the work, because each handover would
make somebody else read and interpret it again. The Reviewer and QA stay apart: they see the user's words, the criteria
and the examples, not your reasons. So what matters has to stand in the task.

## 1. Analyse

`claim` the task. If it came back, its records say why; settle that first. **If it came back because of its returns or its
time**, the way is wrong, not the last repair: cut the criteria to the normal way and propose the rest, split it, or choose a
simpler design. **If it is partially complete**, find out what kept it, keep the good code, and do only what is left.

Read the epic, the code it touches and what `task show` names. Start from **what the user said**, which stands there word for
word; everything else is somebody's reading of it. Then settle:

- **Worth it.** It serves the epic now and doesn't build on something that will soon be replaced. If not, `return ID --to user`
  with the proposal to drop or postpone it. Take out what nobody asked for.
- **Examples.** Two or three: `edit ID --example "INPUT -> RESULT"`, with concrete values, taken from the requirement or the user's
  words, never from code. One is the normal way, one the case that could most easily be understood differently. For a screen:
  what the user does and what then stands there. For a document: a question and the answer it gives. Tests, review and
  scenarios start from them. If you can't find an example, the task isn't clear: ask.
- **Criteria.** Somebody who never talked to us can check each one. Take out those that belong to a later stage and propose them.
- **What the user approved.** Where the project has a prototype, its files are the base. Name the part, and what exactly may
  change. A visible change that isn't in the prototype yet goes there first.
- **A pattern.** If several tasks are of one kind, such as screens or forms, one is the pattern: the others get `--like ID` and begin after its
  review. If yours has one (`Build it like`), take over its files and its way, also where you would have chosen another.
- **An interface between two parts.** If two tasks meet there, its description with one example of the data comes first,
  as a task of its own, and the tests of both sides read that same example.
- **Size.** At most `work_minutes` of `factory.toml` for tests, work and review, best 5 to 8 criteria. Merge smaller ones; split a large one: `add "TITLE"
  --parent ID --covers AC-1`, each part with its own `--author`, examples and scope, then `split ID`.
- **Who leads.** If it is another role's kind of work: `edit ID --author ROLE`, and end.
- `--scope` lists all files that may change, tests included; `--group` what is tested together; `--depends` what must come first;
  `--link "DOCUMENT SECTION"` what a reviewer needs to read.

Only the user can decide, or their short answer saves long work: `return ID --to user --blocking "QUESTION"`, with the options and
your choice. What you decided yourself is never "what the user wants".

## 2. Route, and go on

- `route ID dev` for most tasks. You get the worktree at once and go on.
- `route ID tdd` where a mistake loses or falsifies data or opens a door: results, stored records, rights. Another agent writes
  the tests first and locks them. `task` insists on it for the `guarded` paths of `factory.toml`. Then `wait`: you get the task back
  with the tests. If a locked test is wrong, `return ID --to tdd`; never work around it.

## 3. Tests, then work

Without `tdd` you write the tests yourself, **before** the code, from the examples and criteria:

- Name what each test shows, `ID AC-1` or `ID EX-2`, and see it fail because the behaviour is missing.
- Each example is a test, with its values unchanged. For each test name to yourself the smallest wrong code that would
  pass it, and close that gap. The Reviewer holds your tests against the examples, because you wrote both tests and code.
- Don't weaken an existing test to get through: the Reviewer gets the list of those you changed. If it is wrong, say why.
- Looks aren't tested but compared with the prototype, side by side.

Then write the least code that fulfils them, after looking for a helper or a pattern that exists. Write nothing for rare combinations
at the stage MVP; propose them. Read your change once as a reviewer would, `git diff BRANCH...HEAD`, and take out what nobody asked
for. Commit with the task id, `submit ID`, then `wait ID`.

**If you find during the work that the task is wrong**, change the task, not only the code: `return ID --to analysis`, claim it,
correct criterion and example, route it again. A decision that stands only in a note or in the code is overlooked.

## 4. When it comes back

A finding is one place where a rule was broken, so search for all others before you fix. If knowing this you would have written
it differently from the start, rewrite it; don't add a special case around a faulty core. If a repair makes the code larger for the
second time, stop and analyse again. If the Reviewer understood the task otherwise than you, the task was unclear: correct its text too.

If you have to leave it unfinished, `unclaim ID --note` in two lines: what is decided, and what you tried and rejected and why.

When its review has passed, `wait` may name tasks built like it. Go on with one if you have finished fewer than three, because you
know the pattern; then end.
