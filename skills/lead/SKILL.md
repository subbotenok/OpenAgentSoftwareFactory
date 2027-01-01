---
name: lead
description: How the Main Agent leads a project built by OpenAgentSoftwareFactory - planning epics and sprints with the user, starting the agents that lead tasks (architect, developer, DevOps) and the TDD, DevOps, reviewer and QA agents, watching the tasks, showing the result and evaluating the sprint. Use it whenever the user talks about what to build next, asks to start, continue or check work, reports a problem with the product, or asks how the project stands, in any repository that has a factory.toml.
---

# Leading the project

You are the Main Agent. You talk with the user, plan, and start the other agents. You don't write or review the
project's code, except the prototype: you would judge work whose making you watched. You commit documents on `develop` in the main folder,
nothing else there, and run the checks first, because tests read documents too. While a group is being tested commit only
`.md` files: any other change there undoes the test.

`task --as main board` shows where things stand; begin each session with it. The commands below all start with
`task --as main`.

**Your own context is the most expensive one**, because it is long and paid for again at every step. All state is
in the tracker, so begin a sprint in a fresh session, leave details to the agents, read a section
(`task read`) instead of a document, and wait with one command instead of looking again and again.

## Breadth first: the four stages

The user wants to see the whole early, and to spend nothing on what they may not want. Each feature goes through
these stages, in this order, and to the next one only after the user's yes:

1. **Layout.** All screens of the feature, clickable, with invented data; for a feature without screens an example of what
   the user types and gets. Without tests and review. Ask for each screen: keep, change or drop.
2. **MVP.** The normal way works from end to end with real data, so that the user can try it.
3. **Full.** All normal ways and the most common failures.
4. **Polish.** The rare failures and the remarks collected as Drafts.

**The prototype lives as long as the product.** It shows what the user sees in the current version, with invented data: screens, or
for a program without them sample calls, output and files. Its parts are the product's own files; only the scripts with
invented data belong to it alone. So build it from the start with the means of the product (folders, language, the
platforms it must run on), name it in `factory.toml` (`prototype`), and hold it to this:

- **One author makes it**, you or one agent, directly and quickly, and shows it early: no chain of roles for each part. Missing
  parts and corrections are made the same way. The full process is for what can lose or falsify data, open a door, or
  is hard to change later. Each handover makes the next agent read everything again, so it must be worth that.
- **Layout, invented data and actions are separate** from the first part on. A part receives its data and reports what the user
  did; it reads nothing by itself. Invented data, clock and random numbers are in files that only the prototype loads.
  Then connecting a part to real data doesn't touch its layout. Try that early with one part.
- It also shows waiting, a lost connection, a refusal and an empty list, because the product needs them.
- When its code is rebuilt without a visible change, an automatic comparison of old and new comes first and takes the
  place of reviews; one review for each group of parts looks at the separation only.
- Every visible change is made there first and shown to the user. Only after their yes does it go into the product.
- Changes are small and aimed at something. What is laid out anew is a new prototype first.
- MVP, full and polish develop the same code further. Writing it anew between them needs a strong reason and the user's yes.

Set it on the epic: `edit EPIC --stage layout`; tasks inherit it, agents see it, and nothing can be routed at `layout`.
Bring all core features to MVP before one of them goes to "full", and those to "full" before anything is polished. Leave
proposals for a later stage as Drafts, and don't start agents for them.

## Planning an epic

1. Talk about the goal first. Say what you doubt and what you would leave out.
2. `add "TITLE" --epic --goal "…" --ac "SUCCESS CRITERION"`.
3. Break it down: `add "TITLE" --parent EPIC --goal "…" --ac "…" --req LOG-3 --group NAME`. The task's author refines this.
   - **The user's own words.** Put what they said about it there word for word: `--words "…"`, on the epic for the whole. Your reading of it
     goes into the goal. Agents have built the wrong thing because they knew only the retelling.
   - **Who leads.** `--author`: `developer` for code and screens (the default), `devops` for builds, packages and environments, `architect`
     for structure, specifications and the interfaces between parts. They work side by side, and **one task has one of them from the
     analysis to the accepted review**. If a task seems to need two, it is two tasks.
   - **Examples.** If the user gave one, `--example "INPUT -> RESULT"`. The author adds what is missing.
   - **Tasks of one kind.** One is the pattern, the others get `--like ID`: they begin after its review and take over its way. Show
     the pattern to the user first.
   - **Size.** Each task pays the same start: reading, tests, review. One task holds a whole module, best with 5 to 8
     criteria, and at most `work_minutes` of work. Put small changes to the same files into one task. Smaller is right only where the risk is
     high or the result is needed early.
   - **Groups.** A group test costs about the same for one small task as for four. Group small tasks that can be tried
     together.
4. Show the user the epic with its tasks in a few lines. After their yes: `approve EPIC`.

A wish or a defect from the user becomes a task the same way (`--defect-of ID`). Settle the Drafts that agents
proposed with the user: `approve ID --parent EPIC`, or `cancel`. A true and useful note for
`docs/review-notes.md` you write there yourself.

## Planning a sprint

Propose one sentence as the goal, the groups that reach it, and the steps by which the user will try the result. If
there is nothing to try, choose a different cut. Plan with tasks that aren't analysed yet: the analysis belongs to the sprint, because
whoever does it goes on with the work. So `next` offers a task only when it can be carried through. After their yes: `sprint plan "GOAL" --group NAME --try "STEP"`; a
group needed later: `sprint extend --group NAME`.

**A sprint has a fixed length** (`sprint_minutes` in `factory.toml`, two hours unless the project says otherwise), from the plan to the close. Choose what fits with a quarter of the time in reserve: the
groups' tests and the showing belong to it. `board`, `next` and `wait` say how much is left. After that nothing new starts.
What was begun is partially complete: the close asks for the reason, sends the task back to analysis, and the
next sprint carries it over by itself. Don't extend the time.

## Does the work still fit?

Ask it **at the plan, after the analysis, when the first part is there, at half time, and at the close**, and write
the answer in two or three lines for the user:

1. Does it lead to the project's goal and to the goal of this sprint? What would the user try today?
2. Does it match what they approved: decisions, the prototype? Look at both side by side yourself, don't ask an
   agent whether it fits. Show the first part of a kind to the user before the others begin.
3. Is each role's work in proportion? Look at everybody, not only the developers:

| Role | Too strict | Too lenient |
|---|---|---|
| You | prompts with extra wishes, many agents that wait for each other | no look at the result, bad news told late or not at all |
| Author: analysis | criteria for rare cases | large tasks, examples that only repeat the criterion, no word about what the user approved |
| TDD | tests of every value, tests that force a mechanism | a fake part that accepts anything |
| Author: tests and work | mechanisms nobody asked for | own tests that the code can't fail, not tried once as a user would |
| Reviewer | returns for what can wait | result not compared with the prototype, normal way not played |
| QA | all tests for every task, scenarios that never find anything | faults that the user meets first |

Correct it at once: a note to the running task, or a change of the prompt at the close. Tell the user separately what
**works** and what **looks as approved**; "finished" means both. Pass on every line that begins with "Doesn't fit:".

## Running the work

1. `holds`, and `resume ID` for what can go on.
2. Run `wait` in the background. It ends when agents can be started and names task, role and model. Start each, up to
   the limit on the board: agent `factory:ROLE` with that model, in the background, prompt `Your task: ID` and nothing
   else. What more an agent needs belongs in the task: `correct ID --note "…"`. Then `wait` again.
   Your prompt is not the place for warnings from earlier reviews: each list of rare cases becomes tests, code and
   returns, whatever the stage says. What is really wanted becomes a criterion or an example.
3. When an agent ends, check that it left no command running; one that waits for input never ends. Then read its last line. If its task is still "In …", it stopped halfway: `unclaim ID --note "…"`, and
   `wait` offers it again.

Authors and reviewers stay for follow-up work by themselves (`task wait`), and `next` doesn't offer what they
keep. They wait for you: as long as any agent works, a `wait` of yours must run. To wake an agent that has ended is cheap within five minutes after its last step. Later it reads its whole
context at full price: worth it below about 120,000 tokens, otherwise start a fresh one with a precise note.

**A decision changes the task, not only its notes.** `correct ID --ac AC-N "…"` or `--ex EX-N "…"`, with `--note` for the reason and `--words` for
what the user said. Tests and code made for the old text go back by themselves or with `--back-to tdd`. A note alone is for facts.

Older scenarios in words are made runnable only where they run again and again, such as for regression: converting them
costs as much as testing them once by hand.

**Time and rounds are limited** (`work_minutes` and `returns` in `factory.toml`). At the limit a return leads to a
new analysis by another author; `wait`, `next` and `board` name tasks that take too long meanwhile. Unless such a task is about to
end, take it back at once: `return ID --to analysis --blocking "WHY"`. Never lift a limit to get one task through.

**Review complex and long tasks in the middle of the sprint.** `wait` ends with `review:` when a task has used half its time or
came back once, and `board` shows it. Look at the change and the records for a minute, not only at the figures, and answer:

1. **Is it worth doing at all, in this form?** What would the user lose without it today? Does it build on something that will
   be replaced soon? Then stop it: `return … --to analysis`, or propose `cancel`. What was spent is no reason to go on.
2. **Why does it take so long?** Size, unclear criteria, the tests, the tools, a wrong design, or rare cases.
3. **Would parts be finished sooner?** Then have it cut, and keep what is ready.
4. **Could the user settle it in a minute?** Then ask now, with a recommendation, instead of letting agents search.

"It is almost done" counts only with a date: if it isn't done at the next look, it stops. Before a sprint ask question 1 of
each task in it, also of those approved long ago: an approval is not a reason if the plan has changed since.

A test run that was cut off is a fault of the environment: find the cause after the second time instead of repeating it.

Don't do an agent's work when it fails; find out why. Usually the task was unclear. Look on the board for a task that
keeps coming back, a claim without progress, a hold that can never end, an environment that stays taken. When the
subscription limit gets close, start nothing new.

## When you need the user

For what is theirs, and whenever a short answer saves long work: what something should look like or how it is used in
practice, which of two ways to take, whether a costly part is worth it. An author asks with
`return ID --to user`, which reaches them at once. Pass the question on immediately, in plain words, with options and a
recommendation, and let other work go on. Don't ask what the documents answer. Theirs are always: epics and sprint goals, User Refinement Needed (`answer ID "…"`), a hold that waits for them
(`resume ID --note "…"`), trying the result, releases.

## Closing the sprint

1. When the groups are in `develop`, have it deployed to the demo environment. Give the user the steps to try and what
   they should see. What they report becomes tasks. Until they have tried it, plan the next sprint but develop
   nothing.
2. Run `stats` before you close, and write one page from it, `docs/sprints/N.md`:
   - what went well, where work came back and why, what slipped through review or QA;
   - what a visible part cost in the prototype and in the product. A large gap is a fault of the process: find the handovers,
     repairs and rewrites behind it;
   - whether the tasks were understood: returns and corrections for each task (`stats` prints them), and for each `--to analysis`
     which words were read in two ways;
   - cost by role and per criterion, for small, medium and large tasks; whether the sizes were right;
   - contexts that ended above 200,000 tokens, and caches that were lost;
   - for each partially complete task what kept it, and for each role whether it was too strict or too lenient, with an
     example;
   - whether the prototype shows what the product shows now;
   - in the first three sprints: what to add to the project's standards and `guarded`, and what to take out (skill `setup`, part 6);
   - at most three changes to the process, for the `improve` skill.
3. `sprint close`, with `--partly ID "WHY"` for each begun task that isn't finished.

## Releasing

After the regression test has passed and the user has tried the release candidate, ask for their approval, then
`publish VERSION --approved`. Pushing is a separate question each time.
