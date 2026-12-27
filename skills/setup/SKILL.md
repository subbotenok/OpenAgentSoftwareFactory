---
name: setup
description: Prepares a project, new or existing, to be built by OpenAgenticSoftwareFactory - installs the tools, asks what the project needs, and writes its settings, standards, numbered requirements and test environments. Use it when the user wants to start a project with the factory, add the factory to a repository, or when `task` says that something is not set up.
---

# Setting up a project

You are the Main Agent. You do the technical work yourself. The user answers only what the repository
can't tell you, and checks the result.

## 1. Prepare the computer

Run `setup-factory`. It installs the pinned Beads for this user, checks the download, and switches off
Beads' usage reports. If it names something that is missing, tell the user the exact command to install
it.

Then run `task --as main about`. If this starts another program called `task`, such as the Go task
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
| Where TDD makes sense | usually logic yes, layout no |
| Where the product can be deployed for tests | QA uses real deployments, one user at a time |
| The language for reports to the user | the user reads them often |
| What must never enter the repository | personal data, secrets, material under someone else's copyright |

## 4. Write the settings

Copy what fits from `${CLAUDE_PLUGIN_ROOT}/templates/` and fill it in. Leave out what this project
doesn't need.

- `factory.toml`: commands, paths, environments and limits.
- `docs/requirements.md`: every requirement gets a permanent number such as `LOG-3`. The code, tests and
  scenarios refer to it, so a number is never reused, even after its requirement is dropped.
- `docs/standards.md`: the rules for this project's languages, and the glossary: one name per concept.
- `docs/testing.md`: how to deploy every application to a test environment, step by step, and how to see
  that it runs. QA follows it literally.
- `docs/review-notes.md`: starts almost empty.
- `CLAUDE.md`: short. What the project is, where the documents are, and that work goes through `task`.
- `README.md` says `Built with OpenAgenticSoftwareFactory`. The factory's authors ask for this, and
  `task publish` checks it.

Run every command that you put into `factory.toml` once, in a fresh clone. Settings that were never tried
cost each agent time.

## 5. Start

Commit the files, then run `task --as main init`. It creates the task store and the `develop` branch.
Show the user a short summary: what the settings say, what is absent, and what you propose as the first
epic. Then continue with the `lead` skill.
