# OpenAgentSoftwareFactory: the design

Status: **fourth draft**, 2026-12-28. The `task` command, the roles, the skills, the hook and the project setup
exist. Section 17 lists what is decided, and section 18 what has been tried and what has not.

## 1. Purpose

The factory is a reusable environment in which AI agents build a software project from its first idea to
tested, released software. You and the Main Agent decide what to build. The other agents specify, test,
implement, review and verify it, one task at a time.

It is not tied to a language, a technology or a kind of task. A project tells the environment what it
needs in its own settings (section 15).

Six principles shape everything below:

1. **The tracker is the memory.** Agents start with a fresh context and learn everything they need
   from the task. Nothing important lives only in a conversation.
2. **Rules that code can enforce are enforced by code.** Instructions are for judgement.
3. **Nobody certifies their own work.** Whoever writes code or tests hands them to a check that is
   independent of them.
4. **One task, one concern.** An agent does what its task says. Anything else it notices becomes a
   proposal for a new task.
5. **The process is measured and improved.** Each sprint ends with an evaluation, and changes to the
   agents are adopted only when a comparison shows that they help.
6. **The simplest solution wins.** Among the solutions that meet the goals and respect the
   architecture, the simplest is chosen. Less code is better than more code. This applies to the factory
   itself too.

## 2. The parts

```
                              +--------------------+
                              |        User        |
                              +---------+----------+
                                        | goals, answers, release approval
                                        v
   +-------------------------------------------------------------------------+
   |  Main Agent (a Claude Code session)                                     |
   |  plans with the user, starts the other agents, reports back             |
   +---+-------------+-------------+-------------+-------------+-------------+
       | starts      | starts      | starts      | starts      | starts
       v             v             v             v             v
   +---------+   +---------+   +---------+   +---------+   +---------+
   |Architect|   |Developer|   | DevOps  |   |   TDD   |   |Reviewer,|
   | (leads) |   | (leads) |   | (leads) |   |Developer|   |   QA    |
   +----+----+   +----+----+   +----+----+   +----+----+   +----+----+
        |             |             |             |             |
        +-------------+-------------+-------------+-------------+
                                    | every status change
                                    v
   +-------------------------------------------------------------------------+
   |  task  (Python command)                                                 |
   |  allowed transitions, claims, static analysis, evidence, branches       |
   +------------------+---------------------------------+--------------------+
                      |                                 |
                      v                                 v
          +-----------------------+         +-----------------------+
          |  Beads (task store)   |         |  Git                  |
          |  epics, tasks, links, |         |  main, develop, group |
          |  comments, history    |         |  and task branches    |
          +-----------------------+         +-----------------------+
```

| Part | Origin | Why |
|---|---|---|
| Beads, version 1.4.2 | existing, pinned version | Tasks, dependencies and history. It runs without a server: in our test it kept eight simultaneous agents apart |
| Claude Code subagents | existing | One file per role, with its own model, tools and fresh context |
| Anthropic's Skill Creator | existing | Writing skills and comparing their versions (section 14) |
| `task` command | **we write it** | Our statuses and rules. I found no transition rules in the Beads documentation |
| Role instructions, skills and one hook | **we write them** | The process itself, and the hard limits |

Agents never call Beads directly. If Beads is replaced one day, only `task` changes.

Beads can run with a database server, Dolt. We don't use one: without it there is less to install and
nothing to keep running, and eight simultaneous claims were just as safe.

### Anthropic's tools

| Tool | Decision | Why |
|---|---|---|
| Plugins, subagents, skills, hooks | used | they carry the roles, the methods and the limits |
| `skill-creator` | used, installed separately | writes and compares skills (section 14) |
| `claude plugin validate`, `claude plugin eval` | used | check the plugin; repeat the test cases in `evals/` |
| `webapp-testing`, `frontend-design` | for projects with a web interface | QA drives a browser; design of screens |
| `/security-review`, language servers, sandboxing | the project decides | useful, but not in every project |
| Agent teams | not used | experimental, and a second way to hand over work beside the tracker |
| Dynamic workflows | not used | a second orchestrator beside `task next` |
| `code-review` plugin | not used | several reviewers, where we decided on one |
| `hookify`, `claude-code-setup` | not used | one hook written by hand is enough, and `setup` knows this process |
| `claude-security` | not used | proprietary, so it can't be part of a free plugin |

## 3. Epics, tasks, groups and sprints

```
   Epic: "Tournament log"                         status: Open | Done
     |
     +-- Task A   "Append an event"        ----+
     |                                         +--- QA group 1 (tested and merged together)
     +-- Task B   "Verify the hash chain"  ----+
     |
     +-- Task C   "Replication"            (split: not worked on directly)
           |
           +-- Subtask C.1  "Send events"      ----+
           |                                       +--- QA group 2
           +-- Subtask C.2  "Receive events"   ----+
```

- An **epic** describes a major component or concept and has success criteria. It is Open or Done.
  You approve it, with its breakdown into tasks, before development starts. It becomes Done when all
  its tasks are closed, regression testing has passed and its success criteria are met.
- A **task** is one change that one author can finish and one Reviewer can check in one sitting.
- A task that is too large is **split**. Each acceptance criterion of the parent must be given to a
  subtask, and `task` refuses the split otherwise. The parent closes with its last subtask.
- A **QA group** is a set of tasks that only make sense when tested together. The author of a task assigns
  it. Every task belongs to exactly one group, and a group may hold a single task.
- A **sprint** is a chosen set of groups that together give you something you can try by hand
  (section 12). An epic may take several sprints.

### Stages

Decided by the owner on 2026-12-29, after sprints in which rare failures were worked out in features that they had not seen
yet: "First the layout, then the MVP, followed by full-scale development, covering both positive scenarios and the most
common negative ones, and only then the refinement of those negative scenarios."

| Stage | Result | Tests, review and QA look at |
|---|---|---|
| `layout` | All screens, clickable, with invented data | nothing; the user looks |
| `mvp` | The normal way works from end to end | the normal way, lost or wrong data, access, foundations that would need a rewrite |
| `full` | All normal ways and the most common failures | these |
| `polish` | Rare failures and collected remarks | everything |

The stage stands on the epic, and a task can have its own. `task show` prints it with its meaning to every agent, and
`task route` refuses work at `layout`. The user's yes leads to the next stage. Without a stage everything is as before.

**The approved prototype is the base of the product.** Decided by the owner on 2027-01-01, after a first version whose screens
had been written from scratch and looked much poorer than the prototype they had approved.

- The prototype shows what the user sees in the current version, with invented data: screens, or for a program without them
  sample calls, output and files. Its parts are the same files as the product's; only the scripts with invented data
  are its own.
- One author makes and changes it directly, without a chain of roles (owner, 2027-01-01: the gap between the cost of the
  prototype and of the product was too large). The full process is for what can lose or falsify data.
- Layout, invented data and actions are separate files, so that a part is connected to real data without touching its
  layout. A rebuild without a visible change is checked by an automatic comparison of old and new.
- A visible change is made there first, as a small and aimed one, and goes into the product after the owner's yes. What
  is laid out anew is a new prototype first.
- Alpha, beta and what follows develop the same code. Writing it anew between them needs a very strong reason.

`factory.toml` names the prototype, and `task show` tells every agent; a project without one leaves the line out. That the result looks as approved is judged by the
Reviewer with pictures side by side, and by the owner; no tool checks it.

**Every role asks whether its work still fits** the goal of the project, the goal of the sprint and what the owner approved, at its
start and before it hands on. The Main Agent asks it for all roles at fixed points of the sprint, also whether tests, reviews
and scenarios are too strict or too lenient.

### What a task contains

| Field | Written by |
|---|---|
| Goal, the epic it serves and the numbers of the requirements it implements | Main Agent and user |
| What the user said about it, word for word (`--words`) | Main Agent only |
| Who leads it: architect, developer or DevOps (`--author`) | Main Agent, corrected in the analysis |
| Acceptance criteria, numbered AC-1, AC-2, … | drafted by the Main Agent, made testable by the author |
| Examples, numbered EX-1, EX-2, …: input and result with concrete values | author; at least one, or the task can't be routed |
| The task it is built like (`--like`) | Main Agent or author |
| Scope, what is out of scope, dependencies, QA group, links to read | author |
| Handoff records (section 7) | every agent, through `task` |

## 4. Life of a task

```
                 +-----------+
                 |   Draft   |  Main Agent and user
                 +-----+-----+
                       |
                       v
                 +-----------+    the user answers     +------------------------+
                 |   TODO    |<------------------------| User Refinement Needed |
                 +-----+-----+                         +------------------------+
                       | its author claims                         ^
                       v                                           |
                 +-----------+    critical question                |
                 |In Analysis|-------------------------------------+
                 +-----+-----+
                       |
       +---------------+------------------+
       | guarded       | its author goes  | the same for
       | place         | on at once       | DevOps
       v               |                  |
 +-----------+         |                  |
 | Ready for |         |                  |
 |    TDD    |         |                  |
 +-----+-----+         |                  |
       | claim         |                  |
       v               |                  |
 +-----------+         v                  v
 |  In TDD   |   +-----------+      +-----------+
 |           |-->| Ready for |      | Ready for |
 +-----------+   |    Dev    |      |  DevOps   |
   failing tests +-----+-----+      +-----+-----+
                       | claim            | claim
                       +--------+---------+
                                v
                         +-------------+
                         | In Progress |<---+
                         +------+------+    | static analysis failed:
                                | submit    | the same agent fixes it
                                v           |
                         [static analysis]--+
                                | passed
                                v
                         +-------------+
                         |  Ready for  |
                         |   Review    |
                         +------+------+
                                | claim
                                v
                         +-------------+
                         |  In Review  |----> returned (section 6)
                         +------+------+
                                | passed; merged into the group branch
                                v
                         +-------------+
                         | Ready for QA|  waits for the whole group
                         +------+------+
                                | claim the group
                                v
                         +-------------+
                         |    In QA    |----> task at fault returned (section 6)
                         +------+------+
                                | passed; merged into develop automatically
                                v
                         +-------------+
                         |    Done     |
                         +-------------+
```

Three more statuses are outside the main line:

- **On Hold** can be entered from any working status (section 5).
- **Split** marks a parent whose subtasks carry the work.
- **Cancelled** is set only by you, or by the Main Agent on your word.

A "Ready" status is a queue. An "In" status means that one named agent has claimed the task. Claiming
checks the status and changes it in a single step, so two agents cannot take the same task. Done means
that the task is in `develop`, tested.

Static analysis is not a status. It runs inside `task submit` and takes seconds to
minutes. If it fails, the task simply does not leave its author, who still has the context to fix
it.

## 5. On Hold

A task is put on hold only with all three of these, and `task` refuses it otherwise:

| Required | Example |
|---|---|
| Reason | "The storage format is not decided" |
| Resume condition that can be checked | task X is Done / a date / a command succeeds / the user decides Y |
| Why the condition can actually be met | "X is in the current sprint" |

The task later returns to the queue it came from. If the condition can't be met, the task belongs in User
Refinement Needed instead. The Main Agent runs `task holds` regularly, which lists the tasks whose
condition is now met. Committed work stays on the task branch meanwhile.

## 6. When work is returned

The place a task returns to depends on what is wrong, not on who found it:

| What is wrong | Returns to | Found by |
|---|---|---|
| Static analysis fails | stays In Progress | `task submit` |
| Code does not meet a criterion or a standard | Ready for Dev or Ready for DevOps | Reviewer, QA |
| Conflict or failing tests after joining the group branch | Ready for Dev or Ready for DevOps | `task` |
| A test is wrong, or a criterion has no real test | Ready for TDD, if it went through TDD | author, Reviewer, QA |
| The proper fix lies outside the task's scope | its author adds files (`correct --scope`), or TODO for a new analysis | author, Reviewer |
| The task contradicts itself or the architecture | TODO. Its own author answers questions of TDD; after a doubt of the Reviewer, QA or the Main Agent another author looks at it | anyone |
| Only the user can decide | User Refinement Needed, at once | its author |

A task that did not go through TDD has its tests corrected by its author.

If a criterion or an example changes after the analysis (`task correct`), what was made for the old one goes back with it: the tests
to TDD, the code to its author. A note alone changes nothing, and `task` says so.

A defect found later, in regression or by you, becomes a new task that names the original one.

Two rules keep the loop honest:

- **Only blocking findings return a task.** The question is: "Would I hold this change back for this
  finding alone?" Minor remarks are recorded and looked at in the sprint evaluation.
- **A task that is stuck gets more help each time**, as below.

- **A long or complex task is reviewed in the middle of the sprint** (owner, 2027-01-01). After half of `work_minutes`, or after
  one return, `wait` and `board` name it, and the Main Agent asks: is it worth doing in this form, why does it take so
  long, should it be split, can the owner settle it in a minute?
- **A task that comes back too often or takes too long is analysed anew by another author** (`returns`, 2, and `work_minutes`, 60,
  in `factory.toml`; both count from its last analysis). Then the way is wrong, not the last
  repair: the new author cuts, splits or simplifies it. Conflicts with other tasks at the join don't count, nor does
  the time in a queue. `next`, `board` and the Main Agent's `wait` name what takes too long while it is in work. Reason: in
  two sprints 15 of 41 developed tasks came back twice or more and used 54 % of all tokens, each repair opening a new gap.

```
   the author of the task
        |  the same finding comes back once, or the task is returned twice
        v
   another author on Opus, fresh context, with a new analysis
        |  the same finding comes back again
        v
   a further analysis: is the task itself wrong?
        |  cannot resolve it
        v
   User Refinement Needed
```

A new finding is not a repeat. Fixing one problem often uncovers another, and that is progress.

## 7. Handoffs and evidence

Each stage ends with a short record in the task. The next agent reads it instead of a conversation:

```
stage:    review
agent:    reviewer
commit:   4f3a1c9
checked:  yes              yes | no (reason)
result:   returned         passed | passed with remarks | returned
findings: F1 blocking  AC-3  src/log.py:88  a second writer is not refused
          F2 minor     -     src/log.py:12  the name "do" says nothing
next:     fix F1; AC-1 and AC-2 are met
```

- **Evidence belongs to a commit.** If the branch has moved since, the evidence no longer counts and
  the check is repeated.
- **`task` runs the static analysis and tests itself** and records the outcome. An agent's statement
  that "tests pass" is never accepted.
- **"Checked: no" is not a pass.** A check that could not run is reported with its reason, and the
  task does not advance.

### Keeping what an agent knows

In the first sprints a second round by the same agent cost 19,000 to 124,000 units (a unit is the price of one
new input token), a complete new review 225,000 to 445,000. But an agent's cached context lasts only five
minutes after its last step.

- After `submit` or `return` an agent runs `task wait`. One wait lasts almost three minutes, costs a tenth of the
  context's price and keeps the cache. When the task comes back, `wait` claims it and prints only what is new.
- Fifty minutes of waiting cost as much as writing the context into the cache once more, so the limit is a
  little below that (`wait_minutes`). After it, or as soon as nothing more can come back, the agent is released.
- Meanwhile `task next` doesn't offer the task to anyone else.
- A cache that lasts an hour would save the waiting, but makes everything written to it 60% dearer. In sprint 4
  that would have been 20% more in total.

## 8. Roles

| Role | Does | Must not | Model |
|---|---|---|---|
| Main Agent | Plans epics and sprints with you, starts agents, watches the tasks, brings you questions and results | Write project code, review | your session's model |
| Architect | Leads tasks about structure, specifications and interfaces, from analysis to the accepted review | Prepare the tasks of others | Opus |
| Developer | Leads tasks about code and screens, the same way | Change locked tests, leave the scope | Opus; Sonnet where it takes up an analysed task |
| DevOps | Leads tasks about builds, packages, environments and tools, the same way | Act outside the repository and test environments without your approval | as the Developer |
| TDD Developer | Writes interfaces and failing tests for guarded places | Implement the behaviour | Sonnet, Opus if complex |
| Reviewer | One review of the whole change (section 9) | Edit anything | Opus |
| QA | Writes scenarios, deploys, tests groups, runs regression (section 10) | Fix what it finds | Sonnet, Opus on difficulties |

"Complex" is a mark set in the plan or the analysis. Difficulties during development, review or testing
also move a task to Opus (section 6).

### One author from the analysis to the end

*New in version 0.2 (owner, 2027-01-01).* Architect, developer and DevOps are three kinds of work side by side, not three steps of
one task. Each task has one of them as its **author**, who analyses it, writes its tests, does the work and keeps it until its review
has passed.

**Why.** Before, an Architect analysed each task, a second agent wrote its tests and a third one the code. Each read everything again and
understood it a little differently, and the understanding of the second was locked. In the tracker of our first project there are 218
returns and 361 corrections after the analysis for about 200 routed tasks. Not all come from this, but each handover was a chance for it.

What keeps one author's misunderstanding from getting through:

1. **The user's own words** stand in the task, apart from everybody's reading of them, and every role sees them first.
2. **Examples** with concrete values come before tests and code. Tests, review and scenarios all start from them.
3. **The Reviewer is a fresh reader.** `task show` leaves the author's reasons out of the first review. What can't be understood without them is a
   finding: the task is unclear.
4. **In guarded places somebody else writes the tests** (`guarded` in `factory.toml`): where a mistake loses or falsifies data or opens a door. `task`
   refuses to go on there without TDD. The author waits meanwhile and gets the task back.
5. **Nothing is analysed that can't go on.** `next` offers a task when its group is in the sprint and what it depends on is there; otherwise its
   author would stop after the analysis and another one read everything again.
6. **A pattern first.** Tasks of one kind name one of them (`--like`) and begin only after its review. Its author may go on with them.
7. **A decision changes the task**: criterion or example, and with it the tests and the code made for the old one.

The price: for most tasks one agent writes both tests and code. TDD by two agents proved more; the examples and the fresh Reviewer
make up for a part of that. And the author runs on Opus from the start. We expect that reading everything once instead of three times outweighs
it, but this is **not measured yet**: compare returns and corrections for each task (`task stats`), cost for each criterion and defects found
by QA with the figures before 0.2.

**What we didn't take.** Agents that talk to each other directly and mailboxes between agents would be one more place where a decision can differ from
the task. A copy of an agent with its whole conversation (a fork) is dear when the conversation is long, and as a reviewer it
would share the author's mistakes.

An author finishes the analysis only if the task serves the epic, fits the architecture, can be checked by somebody who hasn't talked to
us, and can be done by one agent in the time. If your short answer saves long work, the question comes to you at once.

### TDD Developer: tests that say what they prove

Each test names the requirement, the task and the criterion it checks. In Python, for example:

```python
def test_second_writer_is_refused():
    # Verifies: LOG-3 (log-a3f8.2 AC-3), only one writer may append at a time
    ...
```

When these tests are submitted, `task` runs the format, lint and type checks, because nobody else may
correct locked tests, and checks that every criterion marked for TDD has at least one test and that the
new tests run and **fail**. It runs the new test files alone if `factory.toml` says how (`[new_tests]`),
otherwise all tests. The TDD Developer explains each failure, because a test
that fails on a broken import proves nothing. From then on, the test files are locked.

### Doing the work: what is known in advance

The instructions include the review criteria, so nothing in the review comes as a surprise. If a locked test or an interface looks
wrong, the author returns the task to TDD with a reason rather than working around it.

**A fix is not a patch on top.** When a task comes back, its author first asks: "Knowing this, how
would I have written it from the start?" If the answer differs from what is there, the old code is
removed and rewritten.

## 9. Static analysis and the one reviewer

```
   Author: task submit
          |
          v
   +--------------------------------------------------------------+
   |  STATIC ANALYSIS AND CHECKS      script, no model            |
   |                                                              |
   |  1. work is committed, nothing left over                     |
   |  2. only files in the task's scope were changed              |
   |  3. locked TDD tests are untouched                           |
   |  4. formatting and lint                                      |
   |  5. types                                                    |
   |  6. build                                                    |
   |  7. all tests                                                |
   |  8. no secrets in the change                                 |
   |  9. the task's requirement numbers appear in code and tests  |
   | 10. links and requirement numbers in documents exist         |
   | 11. the project's report: what a tool notices, can't judge   |
   +-----------+--------------------------------------+-----------+
               | all passed                           | any failed
               v                                      v
   +--------------------------------------+   back to its author
   |  REVIEWER   Opus, one agent          |   with the exact output
   |                                      |
   |  gets: what the checks have proved   |
   |  (not checked again) and the report  |
   |  reads: the task, the project's own  |
   |  rules, the change, the code around  |
   |  it and the review notes             |
   |                                      |
   |  A. requirements, one by one         |
   |  B. security                         |
   |  C. correctness, and effects on the  |
   |     existing code                    |
   |  D. design: simple, consistent, easy |
   |     to find; KISS, YAGNI, SOLID, OOP |
   |  E. efficiency                       |
   |  F. tests: would each one fail if    |
   |     the behaviour broke?             |
   +-----------+--------------------------+
               |
               v
     passed | passed with remarks | returned
```

- **Optimisation.** Waste inside the change is a finding. An opportunity elsewhere becomes a proposal
  for a new task and does not hold this one back.
- **What a tool checks, the Reviewer doesn't.** `task submit` stores a list of what it proved for the
  submitted commit; the project says in `[proves]` what each command stands for. `task show` puts it
  before the Reviewer. So each fault that a lint rule can find makes every later review cheaper.
- **The report** (`report` in `factory.toml`) never refuses a change. For Python the factory brings
  `break-tests`: it breaks the changed lines one at a time and lists the breaks that no test notices.
- **Short tests for a task, all tests for the group.** If a project names `full_test`, `test` is a short selection that
  may use `{base}`, the commit to compare with; it runs at each submission and join. `full_test` runs when a group is
  tested and when one group is brought into another, so nothing reaches `develop` without it. The whole suite at every
  step had become the bottleneck: up to 20 minutes, several times for each task.
- **Whole test runs take turns** (`test_places`): ten agents may work side by side, but ten test suites fill the
  memory of the computer. A run that waits doesn't use up its time limit.
- **Repeated test runs** are the script's work too (`test_runs`), because a test that fails by chance costs
  whole rounds later.
- **Checks 4 to 7 are commands named by the project.** For Python they might be ruff, ty and pytest.
  Another language needs no change in the factory.
- **Coding standards live in the project**, not in the reviewer's instructions. A rule added there
  applies to the authors and the Reviewer from the next task on.

### Rules for all code

These rules come with the factory and apply in every project. The project's own standards add the details
for its languages. Breaking one of them is a blocking finding.

**1. Simple first.** Simplicity comes before extensibility and adaptability. A simple solution can be
changed when a later task needs it, while a complex one costs something in every task. SOLID and OOP
are used where they make the code simpler, not for their own sake. Extension points exist only where
the requirements or the architecture ask for them.

**2. Rework, don't layer.** The Reviewer reads the finished code as a whole, not only the last fix, and
asks whether someone writing it today would write it this way. Special cases, flags and wrappers added
around a faulty core are returned, even if every test passes. At each new submission `task` shows the
Reviewer how many lines all rounds together have added and removed. That is a hint, not a limit: a
limit would only invite unreadable, compressed code.

**3. One way to do each thing.** The same problem is solved in the same way everywhere. Before adding a
helper or a pattern, the author searches for an existing one. If a better way is found, it replaces
the old one everywhere, in a task of its own, so that two ways do not live side by side.

**4. Everything can be found with `grep`.**

- One concept has one name, the same in the requirements, tasks, code and tests. The project keeps a
  short glossary.
- Names are specific. `append_event` can be found, `do` or `handle` can't.
- Names, message texts and settings keys are written out in full, not assembled from pieces while the
  program runs.
- Files are placed by one rule, so the name of a thing tells where it is.

**5. Code says which requirement it implements.** Each requirement has a permanent number in the
project's requirements document. The class, function or module that implements it carries a short
comment:

```python
# Implements: LOG-3, only one writer may append at a time
class WriterLock:
    ...
```

`grep -r LOG-3` then shows the requirement, its code, its tests and its QA scenarios. When a requirement
changes or is dropped, the same search shows what to change or delete.

- The comment sits where the requirement is implemented, not on every small helper below it.
- It uses the requirement's number, not the task's, because the code outlives the task. The task's
  number goes into the commit message.
- Purely technical code names the section of the architecture it follows.
- Other comments explain **why**, where the code can't. A comment that repeats the code is a finding.

A script can check that the numbers exist and are used. Whether a comment is true, and whether code is
simple, is for the Reviewer to judge.

### Should the Reviewer remember earlier reviews?

A Reviewer may gain from a long context across several reviews. It could notice
duplication and drift that a newcomer would miss. The risks are cost, since a long context is re-read
at every step, and habit: a reviewer may stop questioning what it accepted before. So we compare:

| Variant | How it works |
|---|---|
| A. Fresh, with notes | Each review starts clean and reads **review notes**: a short file of decisions, patterns and known weak spots, which the Reviewer proposes updates to |
| B. Continuous | One Reviewer stays through a whole sprint, and starts clean in the next one |

We start with A, because the notes survive a lost session and B needs them at each new sprint anyway.
The comparison is the first experiment of section 14.

## 10. QA: one queue

QA does not only wait at the end of the line. It also writes and maintains scenarios while development
is running. All its work, wherever it comes from, goes into **one queue**: the entries with the status
Ready for QA.

```
  An author has       all tasks of      epics complete,    a requirement       QA finds a gap
  analysed the        the group         before a           changed, or a       in the
  whole group         passed review     release            defect was found    scenarios
       |                   |                 |                  |                  |
       v                   v                 v                  v                  v
  +-----------+      +-----------+     +------------+     +-----------+      +-----------+
  |   write   |      |   test    |     | regression |     |  update   |      |  add or   |
  | scenarios |      | the group |     |            |     | scenarios |      |  correct  |
  +-----+-----+      +-----+-----+     +-----+------+     +-----+-----+      +-----+-----+
        |                  |                 |                  |                  |
        |   entered by task, automatically   |                  |                  | entered by QA
        +------------------+--------+--------+------------------+------------------+
                                    v
                    +-------------------------------+
                    |  QA QUEUE       Ready for QA  |
                    +---------------+---------------+
                                    | a QA agent claims the first entry
                                    v
                    +-------------------------------+
                    |            In QA              |
                    +-------+---------------+-------+
                            | passed        | failed
                            v               v
                          Done      task at fault returned, or a new
                                    defect task; the entry waits for
                                    the fix and comes back
```

A group is one entry, however many tasks it holds. The order in the queue:

1. testing a group whose scenarios are ready;
2. writing the scenarios a group is waiting for;
3. regression for a release;
4. everything else.

### Who assigns the work?

Nobody has to. `task` creates the entries when the events above happen, and QA agents take them from
the top. What needs judgement is divided between roles we already have:

| Question | Answered by |
|---|---|
| What is tested together, and by which criteria? | the author, while analysing the task |
| When does an entry appear, and which one is next? | `task` |
| How is it tested, and what is missing from the scenarios? | QA |
| QA and the author read a criterion differently: who is right? | the user's words and the examples; if they don't say, the user |
| Does the queue grow, or does an entry get stuck? | Main Agent, watching the board |

QA adds entries of its own only for scenarios, and each must name the criterion or defect it is for.
Anything that would change the product or its requirements goes through `task propose` instead, like
every other idea.

**Nothing falls through the cracks**, because `task` refuses to go on while something is missing:

- a group can't be tested before its scenarios exist, or while a criterion has no scenario;
- a group can't join `develop` without a passed test for that exact commit;
- a defect task can't be closed before a scenario covers the defect;
- an epic can't become Done, and nothing can be released, while a QA entry that belongs to it is open.

So there is no **QA architect** now. It would be one more handoff, and the examples
already say what each criterion means. The sign that we were wrong would be defects that reach you although
QA passed them, because the scenarios were weak. Even then, an Opus agent for writing scenarios would be
the simpler first step.

**A run, step by step:**

1. Reserve one of the project's **test environments**. An environment has one user at a time, and
   `task` keeps the reservations.
2. Deploy all applications of the project there, at the exact commit under test.
3. Check that the deployment is healthy. A broken environment is not a failed test: it becomes a DevOps
   task.
4. Go through the scenarios as a user would, including wrong input, interruptions and several users at
   once, where they apply.
5. Record what was expected, what happened, and proof such as logs or screenshots.
6. Release the environment.

Scenarios live in the project, name the requirements they cover, and are written from the requirements,
not from the code, so they do not repeat the code's mistakes. What a shell can do and compare is written as
commands with their expected output. `task run` carries these out, each in a copy of its own, and prints only the
failures and what is left to do by hand, so that no agent translates the same scenario into commands again. Longer
scripts are code, so they pass static analysis and the Reviewer like any other.

## 11. Branches and releases

```
   main     o-------------------------------------------------------------o---->
             \                                                           /
              \                                    release: you approve  /
   develop     o------------------------------------o-----[regression]--o------>
                \                                  /
                 \             QA passed: merged  /
                  \            automatically     /
   group/1         o-----------o-----------o---[QA]
                    \         /           /
   task/A            o---o---o           /
                              \         /
   task/B                      o---o---o      B depends on A, so it starts
                                              after A has joined the group
```

| Merge | Condition | Who decides |
|---|---|---|
| task into group | static analysis and review passed | automatic |
| group into `develop` | QA passed for this exact commit | automatic |
| `develop` into `main` | regression passed, and you have tried the release candidate | **you** |

- Each task has one branch and one worktree, created when the task is first claimed. The TDD
  Developer and the Developer both work there, so tests and code arrive together.
- A task that starts gets the latest `develop` through its group branch, so what it depends on is there.
- The project's main folder shows `develop`. `task` and the agents read the settings and documents there.
- After each merge into a group branch, `task` repeats the checks.
- A dependency inside a group is met when the other task has joined the group branch. A dependency on
  another group is met when that group is in `develop`. Without this difference, a group could wait
  for itself forever. `task` also refuses groups that depend on each other in a circle.
- The Main Agent need not wait for the whole other group: `task bring GROUP OTHER` joins its reviewed
  work into the group's branch, with all checks. A dependency then counts as soon as its commit is there.
  The group itself is tested, and so reaches `develop`, only after the other one.
- If one task on hold blocks a finished group, its author may move it to another group, provided
  that nothing in the group depends on it.
- If `develop` has moved, `task` brings it into the group branch and repeats the checks. A conflict
  returns to a Developer, and the group passes QA again.
- A defect found in regression is fixed through a normal task. The regression then runs on the new
  release candidate.
- A release is tagged in Git. Publishing it, for example to GitHub, needs your word each time.

## 12. Sprints

A sprint is a chosen set of tasks, carried through to the end and then evaluated. It lasts
at most `sprint_minutes` of `factory.toml` (two hours by default, 0 for no limit; owner, 2027-01-01), counted from `sprint plan`; there are no estimates and no
meetings. It ends when its goal is reached or the time is over. After that no development can be claimed; work in hand is
handed in or given back.

```
   +-----------+     +-----------+     +-----------+     +-----------+
   |   PLAN    |---->|   WORK    |---->|   SHOW    |---->| EVALUATE  |
   | goal and  |     | analysis  |     | increment |     | what went |
   | tasks     |     | to QA     |     | for you   |     | well, what|
   |           |     |           |     | to try    |     | did not   |
   +-----------+     +-----------+     +-----------+     +-----+-----+
         ^                                                     |
         +---- tasks added, changed or removed; new limits ----+
```

1. **Plan.** The Main Agent proposes a goal in one sentence, the groups that reach it, and what you
   will be able to do by hand at the end. A sprint without something to try is not accepted. Pure
   infrastructure is attached to a small visible result.
2. **Work.** The set of tasks is fixed. New ideas go to Draft. Only a defect that blocks the goal, or
   your request, changes the set.
3. **Show.** The increment is deployed from `develop` to a **demo environment**. You get a short list
   of steps to try and what you should see. What you report becomes tasks.
4. **Evaluate.** The Main Agent writes one page from the tracker's figures, not from impressions.

| The evaluation asks | Figures it uses |
|---|---|
| What went well, and what didn't? | tasks finished, moved out and put on hold |
| Where did work come back, and why? | returns by stage and cause, repeated findings |
| What slipped through? | defects found by QA after review, and by you after QA |
| Is the code staying simple and uniform? | lines added and removed, findings under the rules for all code |
| What did it cost? | tokens for each role and task, moves from Sonnet to Opus |
| Was the number of agents right? | waiting time, conflicts, how fast the subscription limit was used |
| What changes in the backlog? | tasks to add, change or remove |
| What should change in the process? | at most three proposals, tested as in section 14 |

An unfinished task moves to the next sprint by itself. If it was begun, it is **partially complete**: `sprint close` asks what
kept it (`--partly ID "WHY"`), and the task goes back to analysis before anybody goes on.

## 13. How the Main Agent runs the work

```
        +--> task holds       resume what can be resumed
        |        |
        |        v
        |    task next        ready work, in this order:
        |        |              1. QA queue                  4. TDD
        |        |              2. reviews                   5. analysis
        |        |              3. development
        |        v
        |    fewer agents than the limit? ---- no ----> wait for one to finish
        |        | yes                                          |
        |        v                                              |
        |    start one fresh agent with a task id               |
        |        |                                              |
        +--------+----------------------------------------------+

    Comes to you when: a task needs your refinement, an epic needs approval, the sprint
    is ready to show, a release is ready, or nothing can move.
```

Finishing started work comes before starting new work, so branches stay short-lived. The Main Agent
passes only the task id and reads only the short handoff record. This keeps its own context small
enough for a long project. If an agent ends without submitting, `task unclaim` puts the task back in
its queue with a note, and the next agent continues from the branch.

**Watching the tasks.** The Main Agent looks at the whole board each time an agent finishes, and at
regular intervals in between, because a stuck agent reports nothing. It looks for:

- a claimed task with no sign of progress;
- a task that keeps coming back;
- a hold whose condition is met, or can no longer be met;
- a queue that grows in front of one role;
- a test environment that stays reserved;
- the sprint goal at risk.

**How many agents.** The first sprint starts with five working agents, not counting the Main Agent.
Each evaluation raises or lowers the number, depending on conflicts, waiting and how fast the
subscription limit is used up. When the limit is near, no new agents are started and the running ones
finish their step. Nothing is lost if the limit is hit anyway: the state is in the tracker and the
commits, and work resumes from there.

### Does the Main Agent also orchestrate?

Yes, to begin with. One agent plans with you and runs the loop above. This is the simple solution, and
the loop is light because `task next` decides the order, not the agent.

We try a **separate orchestrator** as the second experiment (section 14) if an evaluation shows one of
these signs:

- you wait for an answer because the Main Agent is busy with agents;
- its context fills up with orchestration, and it loses track of your plans;
- stuck tasks, holds or free places for agents are noticed late.

The orchestrator would then be a session of its own that runs only this loop, while the Main Agent
plans and talks with you. Since both would work through the tracker, nothing else has to change.

### One task from start to finish

```
 User    Main      Author      TDD Dev    Reviewer    QA       task
  |--idea-->|         |           |           |         |         |
  |<-draft--|         |           |           |         |         |
  |---ok--->|---- TODO, with the user's words ------------------->|
  |         |--start->|-- analysis, examples, route ------------->|
  |         |         |           |           |         |  guarded? then first:
  |         |--start------------->|-- failing tests, locked ----->|
  |         |         |<----------- the same author goes on ------|
  |         |         |-- tests, code, submit ------------------->|
  |         |         |           |           |         |  static analysis
  |         |--start------------------------->|-- passed -------->|
  |         |                                 |         |  joins group branch
  |         |--start----------------------------------->|-passed->|
  |         |                                           |         |  joins develop: Done
  |<-show---|  end of the sprint: the increment to try  |         |
```


## 14. Improving the agents between epics

The agents and their skills are changed only between epics, never during a sprint. Otherwise we
couldn't tell what caused a better or worse result.

```
   evaluations of the sprints
            |  "the reviewer misses X"
            v
   one change, one expected effect
            |
            v
   +------------------+          +------------------+
   | A: current       |          | B: changed       |     same tasks, same model,
   | version          |          | version          |     several runs each
   +--------+---------+          +--------+---------+
            |                             |
            +--------------+--------------+
                           v
            graded without knowing which is which
                           |
             +-------------+-------------+
             v                           v
       clearly better:              no clear gain:
       adopt, new version           drop, note why
```

- **Material.** Finished tasks with a known outcome, and changes with defects planted on purpose. Some
  are kept back and never used while writing a change, so that a skill isn't tuned to its own test.
- **Measures.** Defects found and missed, false alarms, returns, tokens. A gain must be larger than the
  difference between two runs of the same version. Equal quality at a lower cost also counts.
- **Tools.** Anthropic's Skill Creator writes skills, runs such comparisons and tunes when a skill is
  triggered. Other skills from Anthropic are considered first when we need a new ability.
- **Budget.** Comparisons use the same subscription as the work, so each has a token limit set in
  advance.

**Figures.** `task stats` reads them from Claude Code's transcripts: cost by role, by task and by criterion, the
size of the context at the start, lost caches and returns. In the first four sprints small tasks (up to 4 criteria)
cost 258,000 units per criterion, medium ones 192,000 and large ones (9 or more) 154,000, but large ones came back
more often: 1.1 times against 0.6 and 0.1. So tasks are cut large, and the returns are watched.

**Experiments already planned:**

| # | Question | Starts with | Compared with | When |
|---|---|---|---|---|
| 1 | Reviewer's memory (section 9) | fresh, with notes | one Reviewer for a whole sprint | after the first epic |
| 2 | Orchestration (section 13) | Main Agent does it | separate orchestrator | only if problems appear |

**Taking a skill from another project.** All of these must hold:

1. It was written for Anthropic models. Skills made for other models have worked poorly for you after
   porting, so they serve as ideas at most.
2. Its licence allows it, and its origin is recorded.
3. It has been read in full, scripts included, because a skill can tell an agent to do anything.
4. It beats working without it in a comparison.

## 15. Setting up a project

The factory knows the process. The project supplies everything specific. The setup is a conversation: the
Main Agent looks at what exists, asks about the rest and writes the settings for you to check.

| The project defines | Example | If left out |
|---|---|---|
| Languages and components | Python server, Android client | nothing is assumed |
| Commands: format, lint, types, build, test | `ruff check`, `./gradlew build` | that check is reported as absent, never as passed |
| Requirements, each with a permanent number | `docs/requirements.md` | setup proposes the numbers |
| Coding standards, glossary and architecture documents | `docs/standards.md` | setup proposes a first version |
| Guarded places, where somebody else writes the tests (`guarded`) | payments, accounts | none; the author decides for each task |
| Test environments, and how to deploy to them | `qa-1`, `qa-2`, `demo` | QA tests on this machine |
| Limits | number of agents, time for the checks | defaults |
| Language for reports to the user | Russian | English |

The guide covers three cases: a new project, an existing codebase, and work that isn't code, such as
documentation. A project whose settings are incomplete can still start; a missing check is reported as absent
at every submission.

**The factory holds no rules for a language or a kind of product** (owner, 2027-01-01). Agents take an example for a rule, such rules grow old
here, and every line is read in every task. So `setup` says how to work them out: from the build files and the code of an existing project, from
present documentation for a new one, each line tried before it is kept and looked at again after the first sprints. Examples come from an
invented shop and are marked as such. What we learned from our own project stands in `docs/lessons-*` and `docs/comparisons/`, which no
agent reads at work.

## 16. The `task` command, limits and files

| Command | Used by | Effect |
|---|---|---|
| `task add`, `task edit` | Main Agent, authors | Create or change an epic or task |
| `task approve`, `task answer`, `task cancel` | Main Agent, on your word | Approve a Draft or an epic, pass on your answer, drop a task |
| `task propose` | everyone | Record something noticed, as a Draft for you and the Main Agent |
| `task next`, `task show`, `task holds` | everyone | Read the queue, one task, or the holds |
| `task read` | everyone | Print the outline of a document, one section, a requirement, or the sections that contain some words |
| `task run` | everyone | Run scenarios and print the failures and what is left for a person or an agent |
| `task wait` | authors, Reviewer, QA; Main Agent | Stay until the own task comes back (section 7); the Main Agent waits until an agent can be started |
| `task correct` | Main Agent | Replace a criterion or an example of a routed task, add what the user said, a note or a dependency; tests and code for the old text go back |
| `task correct --scope` | working roles too | Add a file that the work turned out to need; the Reviewer sees it |
| `task claim`, `task unclaim` | working roles | Take a task, or give it back |
| `task route`, `task split` | authors | Finish the analysis, and go on with the task or one of its parts |
| `task submit` | TDD Developer, authors | Run the checks and move on |
| `task pass`, `task return` | Reviewer, QA | Finish a review or a QA run. A passed group joins `develop` |
| `task hold`, `task resume` | working roles, Main Agent | Section 5 |
| `task sprint` | Main Agent | Plan, extend or close a sprint |
| `task board`, `task stats` | everyone | Watch the work, and the figures for the evaluation |
| `task env` | QA, authors | Reserve or free a test environment |
| `task publish` | Main Agent, after your approval | Bring `develop` into `main` and tag the release |
| `task init` | Main Agent | Set up the task store and `develop`, once |
| `task instructions` | everyone | Print what the plugin tells a role, for a session without the plugin |
| `task about` | everyone | The licence and origin of the program |

Each call names its role, as in `task --as reviewer pass ID`. Commands that only read work without it.

**Hard limits:**

| Limit | Enforced by |
|---|---|
| No push by an agent, and none by the Main Agent without your approval | hook |
| No direct call to Beads | hook |
| An agent uses only its own role in `task` | hook |
| Agents don't switch to `develop` or `main`, and change files only in a worktree | hook |
| The Reviewer has no tools for editing files | its definition |
| No analysis ends without an example; guarded places get their tests from somebody else | `task route` |
| Only the Main Agent writes what the user said | `task` |
| The Reviewer's first look doesn't show the author's reasons | `task show` |
| A command is accepted only from a role that may use it | `task` |
| An author doesn't change locked tests or leave the scope; QA changes only scenarios | `task submit` |
| `main` changes only at a release you approved, with the README naming the factory | `task publish` |

These limits stop mistakes and shortcuts. They are not a security barrier: an agent with a shell could
get around them on purpose.

**Files.** The factory is a versioned Claude Code plugin. A project gets only its own settings:

```
   factory/                           a project using it/
   +-- .claude-plugin/  version       +-- factory.toml     settings (section 15)
   +-- agents/          one per role  +-- docs/standards.md the project's own rules
   +-- skills/          methods       +-- docs/testing.md   how to deploy for tests
   +-- hooks/           hard limits   +-- docs/review-notes.md
   +-- task/, bin/      the command   +-- docs/sprints/     evaluations
   +-- templates/       new project   +-- qa/scenarios/
   +-- tests/           task, hook    +-- .beads/           the task store
   +-- evals/           test cases    +-- the project's own code
   +-- docs/            this document
```

## 17. Decisions

**Decided by the owner, 2026-12-27:**

| Question | Decision |
|---|---|
| Review | Static analysis inside `task submit`, then one Opus Reviewer |
| Merging | Into `develop` automatically after QA. Into `main` only with your approval, at a release |
| Models | Sonnet in general, Opus for complex tasks and difficulties |
| Approving the analysis | Epics always. Single tasks only when an author asks |
| Number of agents | Five in the first sprint, then adjusted from experience |
| Sprints and improvement | Sections 12 and 14 |
| Orchestration | By the Main Agent. A separate orchestrator is the second experiment, if problems appear |
| Simplicity | Comes before extensibility. Patches layered on faulty code are returned |
| Code | Uniform, easy to find with `grep`, and it names the requirement it implements |
| QA work | One queue for everything, whoever it comes from. No QA architect (section 10) |
| Name | OpenAgentSoftwareFactory, short OASF |
| Licence | Free, also for commercial use. Changed versions stay open. Products name the factory. Paid copies name the free version |
| Sprints | You confirm each goal. Development waits until you have tried the increment, planning goes on |
| Stages | Layout, MVP, full, polish; broad before deep (section 3) |
| Changes to the agents | You adopt them, from a short summary of the comparison |
| Publication | On GitHub, under a GPL-like licence, independent of any technology |

**Name.** Replacing "Free" with "Open" in the earlier proposal would have given "OpenAISoftwareFactory", which
reads as a product of OpenAI. The first choice was "OpenAgenticSoftwareFactory"; on 2026-12-28 you preferred
"OpenAgentSoftwareFactory", short OASF, because it sounds better. Whether others use this name, a trademark or a
domain like it was not checked.

**Licence: AGPL-3.0-or-later, with a notice under its section 7(b).** This is how it meets each wish:

| Wish | How |
|---|---|
| Free, also for commercial use | the AGPL allows every use |
| Changed versions stay open | the AGPL requires the source, also from those who only offer the program over a network |
| Paid copies name the free version | the notice in `NOTICE` must be kept, and it names this project and says that it is free |
| Products name the factory | **not possible as a condition.** The AGPL doesn't extend to a program's output. We ask for it, `setup` writes the line, and `task publish` refuses a release without it |

Someone could remove that check from their own copy, and the licence would allow it. A licence that made the
line a condition would no longer count as a free one. The files in `templates/` are under the MIT License, since they become part of other projects. The
dependencies are listed in `THIRD_PARTY.md`; none of them conflicts.

This is my reading, not legal advice.

## 18. First steps and what they must prove

```
   1. build            2. sprint 0              3. FreeBallroomComp
   task, roles,  --->  throwaway project,  ---> the real test: first epic,
   hooks, setup        faults on purpose        first real sprint
```

Sprint 0 is small: about four tasks, including one with TDD, one for DevOps, a forced return, a hold
and planted defects. It checks the machinery, which can't be done honestly in a project we care about.
FreeBallroomComp is then the in-depth test of the environment, and valuable in its own right. What it
teaches us about the process goes into the factory. Its private reference material never does.

**Tried on 2026-12-28.** One small task in a throwaway project went through the whole process, each step by a
fresh agent with the instructions of its role: Architect, TDD, QA scenarios, Developer, Reviewer, QA test. It
reached `develop` without a return and without help. The six runs used about 250,000 tokens. The agents
reported what hindered them, and that led to a dozen corrections. One was a real defect that the automatic
tests had missed: `task submit` failed after removing the folder it was started from.

**The reviewer compared with no instructions.** Two runs each of Opus, on a change with planted faults:

| | With our instructions | Asked only to review |
|---|---|---|
| Faults in behaviour found | all 4, in both runs | all 4, in both runs |
| Needless code, duplicated helper | found, **blocking** | found, minor |
| Tests that prove too little | found, **blocking** | found, minor |
| Tokens for each run | about 39,700 | about 36,100 |

So the instructions don't make Opus find more in a change this small. They make it hold back what we decided
not to accept. Two runs are too few for more than that. The case is kept in `evals/`.

Also proven: Beads prevents two simultaneous claims. Eight agents claimed one task three times over, and
exactly one won each time.

**A separate reviewer read all documents** of the factory and of FreeBallroomComp and reported 30 points. Two were
serious faults in `task`: the main folder stayed on `main`, so new settings would not have been seen before
the first release, and a task did not get the code of another group it depended on. Both are corrected and
covered by tests.

**Improved instructions compared with the original ones** after the first sprint of FreeBallroomComp: 42 runs, and no
role where the improved ones are proven better. See `comparisons/2026-12-28-sprint-1.md`.

**Not yet tried:**

1. The plugin loaded into Claude Code. In the trial, general agents read the instructions from the files. So it is
   open whether `task` is on the PATH of the subagents, whether the hook sees the right role, and whether
   preloaded skills arrive. The hook has only been tested with input built after the documentation.
2. The `lead`, `setup` and `improve` skills, and the DevOps role.
3. A return, a hold, a split, a regression and a release with real agents. The automatic tests cover them.
4. Several agents at once on one project, up to the five we want to start with.
5. How the Main Agent sees what is left of the subscription limit. Otherwise it goes by `task stats`.

Sprint 0 has to answer these.
