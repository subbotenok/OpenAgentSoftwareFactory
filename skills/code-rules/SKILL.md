---
name: code-rules
description: The rules for all code in a project run by OpenAgentSoftwareFactory - simplicity, reworking instead of patching, one way to do each thing, code that can be found with grep, and comments that name requirements. Use it whenever you write, change or review code or tests in such a project, even for a small fix.
---

# Rules for all code

`docs/standards.md` adds the project's own. Breaking a rule is a blocking finding in review.

1. **Simple first.** Less code is better, because all of it is read, tested and changed later. Build nothing
   for a need that nobody wrote down: no unused parameter, setting, layer or extension point. Prefer the
   standard library, then what the project uses, then a new dependency. Clear, not compressed.
2. **Rework, don't layer.** When code no longer fits, change its core and remove what became useless. A flag, a
   wrapper or a special case around a faulty core hides the fault. The test: would someone writing this
   today, knowing everything, write it this way?
3. **One way to do each thing.** Search before you write, and use what is there. If you know something better,
   propose a task that replaces the old way everywhere.
4. **Everything can be found with grep.** One concept has one name in requirements, code and tests (see the
   project's glossary). Names are specific: `append_event`, not `handle`. Names, messages and settings keys
   are written out, not assembled at run time. A file's place follows from what it holds.
5. **Code names its requirement.** Above the class, function or module that implements it, and above each test:

   ```python
   # Implements: LOG-3, only one writer may append at a time
   # Verifies: LOG-3 (log-a3f8.2 AC-3), only one writer may append at a time
   ```

   Code names the requirement, not the task, which goes into the commit message. A test names each criterion
   in full. Other comments say why, where the code can't.
