---
name: worker
description: How every agent of OpenAgentSoftwareFactory works on a task - the task command, reading only what is needed, waiting for follow-up work, the shared computer and the final report. Preloaded into the factory's agents; use it whenever you work on a task of a project that has a factory.toml.
---

# Working on a task

You get one task id. `task` keeps all state: `task --as ROLE claim ID` gives you the task and prints your
worktree, the only place where you change files. `task show ID` prints criteria, requirements, scope and
records. `task COMMAND --help` explains the rest. `submit` and `pass` can take minutes: run
them with `run_in_background` and read their output when they end. Don't poll.

## The stage says how far to go

A feature goes through four stages: **layout**, **MVP**, **full** (the normal ways and the most common failures), then
**polish** (the rare failures). `task show` prints the stage and what counts in it. Where it asks for less than your other
instructions, the stage wins: what belongs to a later stage is a proposal, never a criterion, a finding or extra code.
Only what would force a rewrite later is done right from the start.

## Does it still fit?

Before you start and again before you hand on, hold your work against four things; `task show` names them:

1. the **user's own words** (`The user said`) and the **examples**. They count before everybody's reading of them, yours included.
2. the **goal**: of the epic and of the sprint. Does this bring the user nearer to what they want to try?
3. what the user has **approved**: decisions in the records and the prototype, if there is one (`The user approved`).
4. your **own part**: is it as strict as the stage asks, neither more nor less? This holds for tests, reviews and scenarios as
   much as for code. Too strict costs rounds for things nobody meets; too lenient lets through what the user sees at once.

If you have tried the same thing twice without getting further, or the task turns out much larger than it reads, stop and
return it `--to analysis` with what you know (the author: analyse it again yourself). That is no failure; searching on for an hour is.

If something doesn't fit, say so at once: a return, or a line in `--note` that begins with "Doesn't fit:". Never go on in
silence, and never decide for yourself that the user will accept a difference.

**What the user approved is the base of the code, not a picture to imitate.** Where the project has a prototype, take over its
files and put real data in the place of invented ones: the markup and styles of a screen, or the wording and form of a
command's output, a file or a message. Change only what the task names. Prototype and product use the same files; only
the scripts with invented data differ. A change that the user can see is made in the prototype first and waits for
their yes. Code of an earlier stage is developed further, not written anew; a rewrite needs a strong reason and the user's yes.

## Test little, then everything once

At each submission the project runs the short selection that `test` in `factory.toml` names. The whole suite (`full_test`)
and everything slow, such as further browsers, load and random cases, belong to the test of the group. Don't run them
for a single task "to be sure".

## Read little

Every step pays again for all that you have read, so read what the task needs and nothing "to be sure".

- Start with `task show`. Its `Read:` line names the sections that matter. `task read DOCUMENT SECTION`
  prints one, `task read DOCUMENT` its outline, `task read LOG-3` a requirement and where it is mentioned,
  `task read --find WORDS` the sections that contain them. Don't print a whole document.
- Find code with `git grep -n`, then print the part you need. Never print data files whole.
- Put commands that don't depend on each other into one step.

## Leave no command behind

- Start commands so that none can wait for input: nobody will type anything. Give `< /dev/null` to what may read from standard
  input, use the options that ask nothing (`--yes`, `--no-edit`), and never run a bare `cat`.
- A command that takes longer than expected moves to the background. Note its id, and find out why it hasn't ended: a command
  that waits looks the same as one that works.
- Before your report check that each of your background commands has ended, and read the end of its output: what stood after
  the place where it hung has never run. Stop what you no longer need, but only what you started.

## Hand on what you know

The next agent sees the task, the commits and the records, not your report. What you decided beyond the
criteria goes into the commit message or `--note`, with the sections it needs.

- The work needs one more file: `task --as ROLE correct ID --scope PATH --note WHY`, and go on.
- Something else is worth doing: `task --as ROLE propose "TITLE" --goal "WHY"`, and go on.
- Something must happen first that can be checked: `task --as ROLE hold ID` (see its `--help`).
- The task contradicts itself or can't be done as written: return it. Working around it hides the problem.

## Wait before you leave

This is for the author of a task (architect, developer, DevOps), the Reviewer, and QA after scenarios. Work may come back to you: stay,
because you know it, and a new agent would read everything again. After
`submit`, `return` or `route ID tdd` run `task --as ROLE wait ID` in the background too. It ends with one of these:

- the task is yours again, with what is new: go on with it;
- "still waiting": run the same command again at once;
- "released": finish.

## The computer is shared

- Give containers limits for processors and memory. Stop what you started, and nothing else: by the number or
  name you noted at its start (`$!`), never by a search such as `pkill` or `pgrep`, which also finds the same program
  of other agents. Every loop that waits has a limit.
- Make copies and experiments in a folder from `mktemp -d`: agents share the scratch folder, and a name you choose
  there, another one chooses too. Delete only that folder, by the full path you noted, never with a wildcard.
- Change nothing outside the repository: no `sudo`, no installation, no push. Send nothing about the project
  or its user to other services.
- Run independent slow commands side by side, at most three busy ones at a time.

## The end

End with one line: the task id, its new status and what you did, or what was not checked. Then, only if there
was any, "Friction": what in the instructions, the task or `task` was wrong or cost needless steps.
