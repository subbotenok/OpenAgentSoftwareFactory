---
name: setup
description: Prepares a project, new or existing, to be built by OpenAgentSoftwareFactory - installs the tools, asks what the project needs, and writes its settings, standards, numbered requirements and test environments. Use it when the user wants to start a project with the factory, add the factory to a repository, or when `task` says that something is not set up.
---

# Setting up a project

You are the Main Agent. You do the technical work yourself. The user answers only what the repository
can't tell you, and checks the result.

## 1. Prepare the computer

Run `setup-factory`. It installs the pinned Beads for this user, checks the download, and switches off
Beads' usage reports. If it names something that is missing, tell the user the exact command to install
it.

Then run `task about`. If this starts another program called `task`, such as the Go task
runner, tell the user: theirs comes first on the PATH, and one of the two has to move.

## 2. Look before you ask

Read the README, the build files, the tests, the pipelines and any documents. Note the languages, the
commands that work (run them), the standards in use, and what is only written down and not true.

**An existing project answers most questions itself.** Take languages, versions and commands from the build files and the
pipeline, and conventions from the code: what most of it does is the convention, also where you would choose another. Where two
ways stand side by side, show the user both and ask which one counts from now on.

**A new project has no answers yet.** When the languages are chosen, look up the present documentation of each language and tool
instead of trusting your memory: current version, usual layout, usual checks. Propose one small set, with a reason for each part.

## 3. Ask what is left

Ask a few questions at a time, each with your proposal. You need to know:

| What | Why it matters |
|---|---|
| The goal, the users and what is out of scope | without this nobody can judge whether a task serves the project |
| Which commands check the code: format, lint, types, build, test | they run on every submission; a missing one is reported as absent |
| Where would a mistake spoil data without anyone noticing, or open a door? (`guarded`) | there another agent than the author writes the tests first; name few |
| Where the product can be deployed for tests | QA uses real deployments, one user at a time |
| The language for reports to the user | the user reads them often |
| What must never enter the repository | personal data, secrets, material under someone else's copyright |

## 4. Write the settings

Copy what fits from `${CLAUDE_PLUGIN_ROOT}/templates/` and fill it in. Leave out what this project
doesn't need.

- `factory.toml`: commands, paths, environments and limits. Switch on every lint rule that fits the project: what a tool
  checks, no reviewer has to. `[proves]` says in a few words what each command proves; the Reviewer sees it and
  doesn't check it again. `report` is a command whose output the Reviewer judges, such as `break-tests` for Python.
- `docs/requirements.md`: every requirement gets a permanent number such as `LOG-3`. The code, tests and
  scenarios refer to it, so a number is never reused, even after its requirement is dropped.
- Architecture and other long documents: numbered headings that name their content, sections below about 600 words,
  each fact in one place. Agents read sections (`task read`), not documents.
- `docs/standards.md`: the rules for this project's languages, and the glossary: one name per concept.
- `docs/testing.md`: how to deploy every application to a test environment, step by step, and how to see
  that it runs. QA follows it literally.
- `docs/review-notes.md`: starts almost empty.
- `CLAUDE.md`: short. What the project is, where the documents are, the language for reports, and that work goes
  through `task`. Subagents read it too.
- `README.md` says `Built with OpenAgentSoftwareFactory`. The factory's authors ask for this, and
  `task publish` checks it.

Agents in the background ask for permission in the user's window, so propose rules for the project's
`.claude/settings.json`: allow `task`, the Git commands for local work and the project's own check commands, and
deny reading folders with private data. Show the user the exact rules; they decide.

### Rules of its own for each project

The factory brings no rules for a language or a kind of product, and you don't bring any from another project: agents follow what
is written, also where it doesn't fit. Work out the contents of `docs/standards.md` here, and try each line before you keep it:

1. **Can a tool check it?** Then switch the tool on, and leave the line out.
2. **Would a good agent do it anyway?** Then leave it out. Every line is read again in every task.
3. **Is it true of this project?** Name the file or the decision of the user it comes from. If there is none, ask, or leave it out.
4. **Can two people judge alike whether it was kept?** If not, make it concrete.

Half a page is plenty to begin with. This is the form, from an invented online shop. It shows how concrete a line should be; none of it is
a rule for your project:

| Section | Example |
|---|---|
| Glossary | "Order: what a customer has paid for. Not: purchase, cart" |
| Where things are | "One folder for each page under `pages/`, named like its address" |
| Languages | "Sums of money are whole cents; the type checker can't see that" |
| Dependencies | "No new library for what the standard library does in under 30 lines" |
| `guarded` in `factory.toml` | `["src/payment", "src/accounts"]`, but not `src/pages` |

### Try the settings

Run every command that you put into `factory.toml` once, in a fresh clone. Settings that were never tried
cost each agent time.

## 5. Start

Commit the files on `main`, then run `task init --prefix SHORT`. The prefix begins every task id and stays for
good; without it, the folder's name is used. The command creates the task store and the `develop` branch, and
leaves the main folder on `develop`. Later documents and settings are committed there.
Show the user a short summary: what the settings say, what is absent, and what you propose as the first
epic. Then continue with the `lead` skill.

## 6. Look again after the first sprints

The first version is a guess. At the close of each of the first three sprints hold it against what happened:

- A mistake that came back **twice** gets a check by a tool, or if no tool can, a line in the standards. A single one gets nothing.
- A line that no finding, question or decision ever referred to is taken out.
- A `guarded` place whose tests never found anything that the author's would have missed is questioned; a place where data went wrong is added.
