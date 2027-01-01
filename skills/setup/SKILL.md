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

## 3. Ask what is left

Ask a few questions at a time, each with your proposal. You need to know:

| What | Why it matters |
|---|---|
| The goal, the users and what is out of scope | without this nobody can judge whether a task serves the project |
| Which commands check the code: format, lint, types, build, test | they run on every submission; a missing one is reported as absent |
| In which files a mistake loses or falsifies data or opens a door (`guarded`) | there another agent than the author writes the tests first; name few |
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

Run every command that you put into `factory.toml` once, in a fresh clone. Settings that were never tried
cost each agent time.

## 5. Start

Commit the files on `main`, then run `task init --prefix SHORT`. The prefix begins every task id and stays for
good; without it, the folder's name is used. The command creates the task store and the `develop` branch, and
leaves the main folder on `develop`. Later documents and settings are committed there.
Show the user a short summary: what the settings say, what is absent, and what you propose as the first
epic. Then continue with the `lead` skill.
