"""Reading a document by its sections instead of as a whole. Implements: design section 9."""

import re
from dataclasses import dataclass
from pathlib import Path

from task import repo, settings
from task.rules import Refused

HEADING = re.compile(r"(#{1,6}) +(.+?)\s*$")
NUMBER = re.compile(r"[A-Z]+-\d+")
LINK = re.compile(r"\]\(([^)#\s]*)(?:#[^)\s]*)?\)")
WHOLE = 900  # words; a longer section with parts of its own prints its beginning and their names
SHOWN = 160  # characters of a line that was found


@dataclass
class Section:
    """A heading with the text up to the next heading."""

    level: int
    title: str
    line: int
    text: str = ""
    words: int = 0  # with all sections below it


def files(folder=None):
    """The documents that Git keeps, by their path."""
    folder = folder or repo.root()
    places = settings.load()["paths"]["documents"]
    listed = repo.git("ls-files", "--", *places, cwd=folder).splitlines()
    return [path for path in listed if path.endswith(".md")]


def sections(text):
    found, fenced = [Section(0, "", 1)], False
    for number, line in enumerate(text.splitlines(), 1):
        if line.lstrip().startswith("```"):
            fenced = not fenced
        match = None if fenced else HEADING.match(line)
        if match:
            found.append(Section(len(match[1]), match[2], number))
        found[-1].text += line + "\n"
    for place, section in enumerate(found):
        section.words = sum(len(one.text.split()) for one in [section, *_below(found, place)])
    return found if found[0].text.strip() else found[1:]


def _below(found, place):
    below = []
    for section in found[place + 1 :]:
        if section.level <= found[place].level:
            break
        below.append(section)
    return below


def _outline(found):
    top = min((section.level for section in found), default=0)
    return [
        f"{'  ' * (section.level - top)}{section.title or '(beginning)'}  "
        f"[line {section.line}, {section.words} words]"
        for section in found
    ]


def read(_items, args):
    """Print an outline, a section, a requirement, or the places where words occur."""
    folder = _here(args.folder)
    if args.find:
        return _find(folder, args.find, args.what)
    if not args.what:
        rows = [f"{path}  {len(_text(folder, path).split())} words" for path in files(folder)]
        return "\n".join(rows) or "no documents"
    name, *wanted = args.what
    if NUMBER.fullmatch(name) and not wanted:
        return _requirement(folder, name)
    path = _file(folder, name)
    found = sections(_text(folder, path))
    if not wanted:
        return "\n".join([path, *_outline(found)])
    return "\n".join(_section(path, found, title, whole=args.all) for title in wanted)


def _here(caller):
    """The worktree the caller stands in: there a document may already be changed."""
    return Path(repo.git("rev-parse", "--show-toplevel", cwd=caller))


def _text(folder, path):
    return (folder / path).read_text(errors="replace")


def _file(folder, name):
    known = files(folder)
    wanted = name.removesuffix(".md")
    exact = [path for path in known if path.removesuffix(".md") == wanted]
    ends = [path for path in known if f"/{path}".removesuffix(".md").endswith(f"/{wanted}")]
    match exact or ends:
        case [path]:
            return path
        case []:
            raise Refused(f"no document {name}; `task read` lists them")
        case several:
            raise Refused(f"{name} could be: {', '.join(several)}")


def _matches(found, title):
    wanted = title.lstrip("§").rstrip(".").casefold()
    numbered = [s for s in found if s.title.split(" ")[0].rstrip(".") == wanted]
    same = [s for s in found if s.title.casefold() == wanted]
    return numbered or same or [s for s in found if wanted in s.title.casefold()]


def _section(path, found, title, *, whole=False):
    match _matches(found, title):
        case []:
            raise Refused("\n".join([f"{path} has no section {title}; it has:", *_outline(found)]))
        case [section]:
            below = _below(found, found.index(section))
        case several:
            raise Refused("\n".join([f"{title} could be:", *_outline(several)]))
    head = f"{path}:{section.line}"
    if whole or section.words <= WHOLE or not below:
        return "\n".join([head, *(one.text.rstrip("\n") + "\n" for one in [section, *below])])
    return "\n".join([head, section.text, "Parts, to be read by name:", *_outline(below)])


def requirement(folder, number):
    """The paragraph or list entry that defines a requirement, or None."""
    path = folder / settings.load()["paths"]["requirements"]
    lines = path.read_text().splitlines() if path.exists() else []
    named = re.compile(rf"\W*{re.escape(number)}\b")
    for place, line in enumerate(lines):
        if named.match(line):
            rest = lines[place + 1 :]
            end = next(
                (n for n, more in enumerate(rest) if not re.match(r"\s+\S", more)), len(rest)
            )
            return " ".join(part.strip() for part in [line, *rest[:end]])
    return None


def _requirement(folder, number):
    text = requirement(folder, number)
    if not text:
        raise Refused(f"no requirement {number}")
    return "\n".join([text, "", "Named in:", _find(folder, rf"\b{number}\b", [])])


def _find(folder, words, names):
    pattern = re.compile(words, re.IGNORECASE)
    rows = []
    for path in [_file(folder, name) for name in names] or files(folder):
        for section in sections(_text(folder, path)):
            hits = [line.strip() for line in section.text.splitlines() if pattern.search(line)]
            if hits:
                more = f"  (+{len(hits) - 1} lines)" if len(hits) > 1 else ""
                rows.append(f"{path} § {section.title}: {hits[0][:SHOWN]}{more}")
    return "\n".join(rows) or "nowhere"


def faults(folder, changed):
    """Links to files that don't exist, and requirement numbers that nobody defined."""
    book = settings.load()["paths"]["requirements"]
    known = set(NUMBER.findall((folder / book).read_text())) if (folder / book).exists() else set()
    areas = {number.partition("-")[0] for number in known}
    found = []
    for path in set(files(folder)) & set(changed):
        for number, line in enumerate(_text(folder, path).splitlines(), 1):
            for target in LINK.findall(line):
                if target and "://" not in target and not target.startswith("mailto:"):
                    place = folder / path
                    if not (place.parent / target).exists():
                        found.append(f"{path}:{number}: no file {target}")
            found += [
                f"{path}:{number}: no requirement {name}"
                for name in NUMBER.findall(line)
                if name.partition("-")[0] in areas and name not in known
            ]
    return found


def check_link(link):
    """A task names a section so that the next agent can print it: `architecture 6.1`."""
    name, _, title = link.partition(" ")
    path = _file(repo.root(), name)
    if title:
        _section(path, sections(_text(repo.root(), path)), title)
