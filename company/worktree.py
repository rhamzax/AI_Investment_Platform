"""Give each role its own git worktree and branch, and merge finished work into v2.

    python -m company.worktree start <role> <task>        # new branch <role>/<task> from the main folder's commit
    python -m company.worktree commit <role> <file>       # commit the role's work, message read from the file
    python -m company.worktree review <role>              # check out that branch for code-reviewer
    python -m company.worktree merge <role>               # merge the branch into the main folder's branch

Only the orchestrator runs these. Unfinished or unmerged work is never thrown away.
"""

import subprocess
import sys
from pathlib import Path

from company.roster import ROOT, STATE_DIR, employees

REVIEWER = "code-reviewer"
TRUNK = "v2"  # never main: a push there deploys


def path_for(role: str) -> Path:
    return STATE_DIR / "worktrees" / role


def git(folder: Path, *args: str) -> str:
    done = subprocess.run(["git", *args], cwd=folder, capture_output=True, encoding="utf-8", errors="replace")
    if done.returncode:
        sys.exit(f"git {args[0]} failed in {folder}: {(done.stderr or done.stdout).strip()}")
    return done.stdout.rstrip()


def changed(folder: Path) -> list[str]:
    """Files changed but not committed yet."""
    return [line[3:] for line in git(folder, "status", "--porcelain", "-uall").splitlines()]


def branch_of(role: str) -> str:
    return git(path_for(role), "branch", "--show-current")


def refuse_if_busy(role: str) -> None:
    if (STATE_DIR / "now" / f"{role}.json").exists():
        sys.exit(f"{role} is still working. Wait for the task to end.")


def refuse_if_dirty(role: str) -> None:
    if files := changed(path_for(role)):
        sys.exit(f"{role} has work that is not committed: {', '.join(files)}")


def refuse_if_main_folder_not_ready() -> None:
    if (current := git(ROOT, "branch", "--show-current")) != TRUNK:
        sys.exit(f"The main folder is on {current or 'no branch'}, not {TRUNK}.")
    if (ROOT / ".git" / "MERGE_HEAD").exists():
        sys.exit("A merge is already in progress in the main folder. Finish it first.")


def check_out(role: str, *target: str) -> None:
    tree = path_for(role)
    if (tree / ".git").exists():
        refuse_if_busy(role)
        refuse_if_dirty(role)
        git(tree, "checkout", *target)  # ignored files such as node_modules survive
    else:
        git(ROOT, "worktree", "add", str(tree), "--detach")
        git(tree, "checkout", *target)


def start(role: str, task: str) -> None:
    refuse_if_main_folder_not_ready()
    # -b refuses a branch name that exists, so an old branch is never reset.
    check_out(role, "-b", f"{role}/{task}", git(ROOT, "rev-parse", "HEAD"))


def commit(role: str, message_file: str) -> None:
    refuse_if_busy(role)
    if not branch_of(role).startswith(f"{role}/"):
        sys.exit(f"{role} is not on its own branch. Run start first.")
    message = str(Path(message_file).resolve())
    git(path_for(role), "add", "-A")
    git(path_for(role), "commit", "-F", message)


def review(role: str) -> None:
    refuse_if_busy(role)
    refuse_if_dirty(role)
    check_out(REVIEWER, "--detach", branch_of(role))


def merge(role: str) -> None:
    refuse_if_main_folder_not_ready()
    refuse_if_busy(role)
    refuse_if_dirty(role)
    branch = branch_of(role)
    done = subprocess.run(["git", "merge", "--no-ff", "--no-edit", branch], cwd=ROOT, capture_output=True, text=True)
    if done.returncode:
        subprocess.run(["git", "merge", "--abort"], cwd=ROOT, capture_output=True)
        sys.exit(f"Could not merge {branch}, nothing changed: {(done.stdout + done.stderr).strip()}")
    print(done.stdout.strip())


def main(args: list[str]) -> None:
    match args:
        case [_, role, *_] if role not in employees():
            sys.exit(f"No such role {role!r}")
        case ["start", role, task]:
            start(role, task)
        case ["commit", role, message_file]:
            commit(role, message_file)
        case ["review", role] if role != REVIEWER:
            review(role)
        case ["merge", role]:
            merge(role)
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
