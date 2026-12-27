#!/usr/bin/env bash
# A repository in which the branch `task` adds the log with the planted faults.
set -eu
cp -R "$(dirname "$0")/files/." .
git init -q -b main
git config user.name Eval
git config user.email eval@example.invalid
git add docs src/files.py
git commit -qm "Start"
git checkout -qb task
git add -A
git commit -qm "Add the event log"
