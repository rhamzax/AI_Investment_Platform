"""python -m pytest company"""

import subprocess

import pytest

from company import worktree


@pytest.fixture
def repo(tmp_path, monkeypatch):
    for name in ("GIT_AUTHOR_NAME", "GIT_COMMITTER_NAME", "GIT_AUTHOR_EMAIL", "GIT_COMMITTER_EMAIL"):
        monkeypatch.setenv(name, "test@test")
    main = tmp_path / "main"
    main.mkdir()
    (main / ".gitignore").write_text(".company/\n")
    (main / "a.txt").write_text("one\ntwo\n")
    for args in (["init", "-b", "v2"], ["add", "-A"], ["commit", "-m", "start"]):
        subprocess.run(["git", *args], cwd=main, check=True, capture_output=True)
    monkeypatch.setattr(worktree, "ROOT", main)
    monkeypatch.setattr(worktree, "STATE_DIR", main / ".company")
    (tmp_path / "message").write_text("feat\n\n+ Work\n")
    return main


def test_work_is_committed_on_the_roles_branch_reviewed_then_merged(repo):
    worktree.start("qa", "M0-6")
    tree = worktree.path_for("qa")
    (tree / "a.txt").write_text("ONE\ntwo\n")
    (tree / "made.txt").write_text("by role\n")
    assert sorted(worktree.changed(tree)) == ["a.txt", "made.txt"]
    for step in (lambda: worktree.start("qa", "M0-7"), lambda: worktree.merge("qa"), lambda: worktree.review("qa")):
        with pytest.raises(SystemExit, match="not committed"):
            step()

    worktree.commit("qa", str(repo.parent / "message"))
    assert not (repo / "made.txt").exists()
    worktree.review("qa")
    assert (worktree.path_for("code-reviewer") / "made.txt").exists()
    worktree.merge("qa")
    assert (repo / "made.txt").exists()
    assert "qa/M0-6" in worktree.git(repo, "log", "-1", "--format=%s")
    worktree.start("qa", "M0-7")
    assert worktree.branch_of("qa") == "qa/M0-7"


def test_conflicting_merge_changes_nothing(repo):
    worktree.start("qa", "M0-6")
    (worktree.path_for("qa") / "a.txt").write_text("role\ntwo\n")
    worktree.commit("qa", str(repo.parent / "message"))
    (repo / "a.txt").write_text("hamza\ntwo\n")
    with pytest.raises(SystemExit, match="nothing changed"):  # uncommitted edits by Hamza
        worktree.merge("qa")
    worktree.git(repo, "commit", "-am", "hamza")
    with pytest.raises(SystemExit, match="nothing changed"):  # a real conflict
        worktree.merge("qa")
    assert (repo / "a.txt").read_text() == "hamza\ntwo\n"
    assert worktree.changed(repo) == []


def test_nothing_moves_while_the_role_is_working(repo):
    worktree.start("qa", "M0-6")
    (repo / ".company" / "now").mkdir()
    (repo / ".company" / "now" / "qa.json").write_text("{}")
    for step in (lambda: worktree.start("qa", "x"), lambda: worktree.commit("qa", "x"), lambda: worktree.merge("qa")):
        with pytest.raises(SystemExit, match="still working"):
            step()


def test_never_merges_into_main_or_over_a_merge_in_progress(repo):
    worktree.start("qa", "M0-6")
    (worktree.path_for("qa") / "made.txt").write_text("by role\n")
    worktree.commit("qa", str(repo.parent / "message"))
    worktree.git(repo, "checkout", "-b", "main")
    for step in (lambda: worktree.merge("qa"), lambda: worktree.start("qa", "M0-7")):
        with pytest.raises(SystemExit, match="is on main, not v2"):
            step()
    worktree.git(repo, "checkout", "v2")
    worktree.git(repo, "merge", "--no-ff", "--no-commit", "qa/M0-6")
    with pytest.raises(SystemExit, match="already in progress"):
        worktree.merge("qa")
    assert (repo / ".git" / "MERGE_HEAD").exists()


def test_commit_needs_the_roles_own_branch(repo):
    worktree.start("qa", "M0-6")
    tree = worktree.path_for("qa")
    worktree.git(tree, "checkout", "--detach")
    (tree / "made.txt").write_text("by role\n")
    with pytest.raises(SystemExit, match="not on its own branch"):
        worktree.commit("qa", str(repo.parent / "message"))
