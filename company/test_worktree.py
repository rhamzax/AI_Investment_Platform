"""python -m pytest company"""

import subprocess

import pytest

from company import worktree


@pytest.fixture
def repo(tmp_path, monkeypatch):
    main = tmp_path / "main"
    main.mkdir()

    def run(*args):
        subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@t", *args], cwd=main, check=True, capture_output=True)

    run("init")
    (main / ".gitignore").write_text(".company/\n")
    (main / "a.txt").write_text("one\ntwo\n")
    (main / "gone.txt").write_text("x\n")
    run("add", "-A")
    run("commit", "-m", "start")
    monkeypatch.setattr(worktree, "ROOT", main)
    monkeypatch.setattr(worktree, "STATE_DIR", main / ".company")
    return main


def test_uncommitted_state_goes_in_and_only_the_roles_work_comes_out(repo):
    (repo / "a.txt").write_text("one\ntwo\nmine\n")
    (repo / "new.txt").write_text("untracked\n")
    (repo / "gone.txt").unlink()
    worktree.sync("qa")
    tree = worktree.path_for("qa")
    assert (tree / "a.txt").read_text() == "one\ntwo\nmine\n"
    assert (tree / "new.txt").exists() and not (tree / "gone.txt").exists()
    assert worktree.changed(tree) == set()

    (tree / "a.txt").write_text("ONE\ntwo\nmine\n")
    (tree / "made.txt").write_text("by role\n")
    with pytest.raises(SystemExit, match="not taken"):
        worktree.sync("qa")
    worktree.take("qa")
    assert (repo / "a.txt").read_text() == "ONE\ntwo\nmine\n"
    assert (repo / "made.txt").read_text() == "by role\n"
    worktree.sync("qa")


def test_conflicting_work_changes_nothing(repo):
    worktree.sync("qa")
    tree = worktree.path_for("qa")
    (tree / "a.txt").write_text("role\ntwo\n")
    (tree / "made.txt").write_text("by role\n")
    (repo / "a.txt").write_text("hamza\ntwo\n")
    with pytest.raises(SystemExit, match="apply failed"):
        worktree.take("qa")
    assert (repo / "a.txt").read_text() == "hamza\ntwo\n"
    assert not (repo / "made.txt").exists()
    assert worktree.changed(tree) == {"a.txt", "made.txt"}


def test_nothing_moves_while_the_role_is_working(repo):
    worktree.sync("qa")
    (repo / ".company" / "now").mkdir()
    (repo / ".company" / "now" / "qa.json").write_text("{}")
    for move in (lambda: worktree.sync("qa", discard=True), lambda: worktree.take("qa")):
        with pytest.raises(SystemExit, match="still working"):
            move()
