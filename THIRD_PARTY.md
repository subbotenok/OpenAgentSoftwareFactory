# Third-party software

The repository contains no code from other projects. This is what it uses, checked on 2026-12-28.

| Software | Used how | Licence |
|---|---|---|
| [Beads](https://github.com/gastownhall/beads) 1.4.2 | separate program, installed by `bin/setup-factory` from its own release | MIT |
| Git | separate program, already on the computer | GPL-2.0-only |
| Python 3.11 or newer | runs `task`; only its standard library is imported | PSF-2.0 |
| Claude Code | runs the agents; needs its own account | proprietary, Anthropic's terms |

Beads contains the Dolt database (Apache-2.0) as a library. The separate Dolt program is not needed. The
other libraries inside Beads are listed in its `THIRD_PARTY_LICENSES`; they matter to whoever passes on the
Beads program, which this repository doesn't.

Only for working on the factory itself:

| Software | Licence |
|---|---|
| pytest, pytest-xdist, execnet, iniconfig, pluggy | MIT |
| Ruff, ty | MIT |
| Pygments | BSD-2-Clause |
| packaging | Apache-2.0 or BSD-2-Clause |

All of these may be used together with the AGPL-3.0-or-later. Programs that are only started, such as Git,
don't have to be compatible with it.

## Tools the agents may use, installed separately

| Tool | For | Licence |
|---|---|---|
| Anthropic's `skill-creator` | writing and comparing skills (`improve` skill) | Apache-2.0 |

## Before something is added

Its licence must be compatible with the AGPL-3.0-or-later. Copied text or code keeps its notice and gets a
line here with its origin and version. Without a licence, nothing may be copied.
