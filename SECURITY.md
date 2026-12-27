# Security

Report a vulnerability privately, through "Report a vulnerability" on the repository's Security page, not in a
public issue. Say what an attacker could do and how to reproduce it.

What to know when you use the factory:

- Agents run commands on your computer with your rights. The hook and the `task` command stop mistakes, not
  an agent that means to get around them. Use a container or a separate account for work you don't trust.
- `task` runs the commands in the project's `factory.toml`, and the conditions of holds. Read them before you
  use the factory on a repository from someone else.
- `bin/setup-factory` downloads one program, Beads, and compares it with a checksum kept in this repository.
