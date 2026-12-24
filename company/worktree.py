"""Give each role its own git worktree, and move finished work without committing.

    python -m company.worktree sync <role>            # copy the main folder's current state in
    python -m company.worktree sync <role> --discard  # same, throwing away work not taken yet
    python -m company.worktree take <role>            # apply the role's changes to the main folder
    python -m company.worktree take <role> <other>    # apply them to another role's worktree (review)

In a worktree the staged state is what the role was given. Unstaged changes are its work.
"""

import shutil
import subprocess
import sys
from pathlib import Path

from company.roster import ROOT, STATE_DIR, employees


def path_for(role: str) -> Path:
    return STATE_DIR / "worktrees" / role


def git(folder: Path, *args: str, stdin: bytes | None = None) -> bytes:
    done = subprocess.run(["git", *args], cwd=folder, input=stdin, capture_output=True)
    if done.returncode:
        sys.exit(f"git {args[0]} failed in {folder}: {done.stderr.decode(errors='replace').strip()}")
    return done.stdout


def names(folder: Path, *args: str) -> set[str]:
    return {name for name in git(folder, *args, "-z").decode().split("\0") if name}


def changed(folder: Path) -> set[str]:
    """Files the role has changed since its last sync."""
    return names(folder, "diff", "--name-only") | names(folder, "ls-files", "-o", "--exclude-standard")


def refuse_if_working(role: str) -> None:
    if (STATE_DIR / "now" / f"{role}.json").exists():
        sys.exit(f"{role} is still working. Wait for the task to end.")


def sync(role: str, discard: bool = False) -> None:
    refuse_if_working(role)
    tree, head = path_for(role), git(ROOT, "rev-parse", "HEAD").decode().strip()
    if not (tree / ".git").exists():
        git(ROOT, "worktree", "add", "--detach", str(tree), head)
    elif changed(tree) and not discard:
        sys.exit(f"{role} has work that was not taken: {', '.join(sorted(changed(tree)))}. Take it or use --discard.")
    # Ignored files such as node_modules survive both commands.
    git(tree, "checkout", "--detach", "--force", head)
    git(tree, "clean", "-fdq")
    for name in names(ROOT, "diff", "--name-only", "--no-renames", "HEAD") | names(ROOT, "ls-files", "-o", "--exclude-standard"):
        source, target = ROOT / name, tree / name
        if source.is_file():
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
        else:
            target.unlink(missing_ok=True)
    git(tree, "add", "-A")


def take(role: str, other: str | None = None) -> None:
    refuse_if_working(role)
    if other:
        refuse_if_working(other)
    tree = path_for(role)
    git(tree, "add", "-A", "-N")
    patch = git(tree, "diff", "--binary")
    if not patch:
        sys.exit(f"{role} has no changes to take.")
    # All or nothing: git apply changes no file if any part does not fit.
    git(path_for(other) if other else ROOT, "apply", "--whitespace=nowarn", stdin=patch)
    print("\n".join(sorted(changed(tree))))
    if other is None:
        git(tree, "add", "-A")


def main(args: list[str]) -> None:
    staff = employees()
    match args:
        case ["sync", role] if role in staff:
            sync(role)
        case ["sync", role, "--discard"] if role in staff:
            sync(role, discard=True)
        case ["take", role] if role in staff:
            take(role)
        case ["take", role, other] if role in staff and other in staff and role != other:
            take(role, other)
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
