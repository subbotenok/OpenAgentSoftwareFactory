"""A group gets the reviewed work of another group early. Implements: design section 6."""

from task import checks, repo, sprint
from task.rules import Refused


def bring(items, args):
    """Join the other group's branch into the group, with all checks. Its tasks can then start."""
    for group in (args.into, args.other):
        if group not in sprint.groups(items) or not repo.exists(f"group/{group}"):
            raise Refused(f"group {group} is not in the current sprint, or has no work yet")
    if repo.depends_back(items, args.other, args.into):
        raise Refused(f"group {args.other} waits for group {args.into}; that would be a circle")
    target, other = repo.group_branch(args.into), repo.group_branch(args.other)
    if repo.contains(target, other):
        return f"{target} has all of {other} already"
    place = repo.detached(f"bring-{args.into}", args.commit or target)
    try:
        return _join(place, target, other)
    finally:
        repo.git("worktree", "remove", "--force", str(place))


def _join(place, target, other):
    # A commit in which somebody has settled the conflicts must still hold both sides as they are.
    for branch in (target, other):
        if files := repo.merge(place, branch):
            raise Refused(
                f"conflict with {branch}: {', '.join(files)}; settle it on a branch of your own "
                "and name the commit: --commit"
            )
    if problem := checks.together(place, other):
        raise Refused(problem)
    with repo.lock(f"join-{target.replace('/', '-')}"):
        if not repo.fast_forward(target, repo.head(cwd=place)):
            raise Refused(f"{target} has moved in the meantime; bring it again")
    return f"{target} has the work of {other}; what depends on it can start"
