---
name: code-rules
description: The rules for all code in a project run by OpenAgenticSoftwareFactory - simplicity, reworking instead of patching, one way to do each thing, code that can be found with grep, and comments that name requirements. Use it whenever you write, change or review code or tests in such a project, even for a small fix.
---

# Rules for all code

The project's own standards (`docs/standards.md`) add the details for its languages. Breaking one of these
rules is a blocking finding in review.

## 1. Simple first

Choose the simplest solution that meets the goal and respects the architecture. Less code is better than
more code, because all of it has to be read, tested and changed later. A simple solution can be extended
when a later task needs it. A flexible one costs something in every task, whether or not the need comes.

- Build nothing for a need that nobody has written down: no unused parameter, setting, layer or
  extension point.
- Use classes, patterns and SOLID where they make the code simpler, not for their own sake.
- Prefer the standard library, then what the project already uses, then a new dependency.
- Short is not the aim, clear is. Don't compress code to save lines.

## 2. Rework, don't layer

When existing code is wrong or no longer fits, change its core and remove what became useless. A flag, a
wrapper or a special case around a faulty core hides the fault, and the next fix has to go around both.

The test: would someone writing this today, knowing everything, write it this way?

## 3. One way to do each thing

Search before you write. If the project already solves the problem, use that solution. If you know a better
one, propose a task that replaces the old one everywhere. Two ways side by side are worse than either.

## 4. Everything can be found with grep

- One concept has one name, the same in the requirements, tasks, code and tests. The project's glossary
  has the names.
- Names are specific: `append_event`, not `do` or `handle`.
- Names, messages and settings keys are written out in full, not assembled from pieces at run time. Someone
  who sees a message must be able to search for it.
- Files are placed by one rule, so that the name of a thing tells where it is.

## 5. Code says which requirement it implements

Requirements have permanent numbers. The class, function or module that implements one says so, and so does
each test:

```python
# Implements: LOG-3, only one writer may append at a time
class WriterLock:
    ...

# Verifies: LOG-3 (log-a3f8.2 AC-3), only one writer may append at a time
def test_second_writer_is_refused():
    ...
```

- Put it where the requirement is implemented, not on each small helper below.
- Code names the requirement, not the task, because it outlives the task. The task goes into the commit
  message.
- Purely technical code names the architecture section it follows.
- Any other comment explains why, where the code can't. A comment that repeats the code is noise.
