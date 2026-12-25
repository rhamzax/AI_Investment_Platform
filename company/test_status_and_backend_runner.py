import importlib.util
from pathlib import Path

from company import status

SCRIPT = Path(__file__).resolve().parent.parent / "scripts" / "test_backend.py"
spec = importlib.util.spec_from_file_location("test_backend_script", SCRIPT)
runner = importlib.util.module_from_spec(spec)
spec.loader.exec_module(runner)


def test_every_real_backend_test_file_runs_exactly_once():
    files = runner.test_files()
    assert files, "no backend test files found"
    groups = runner.make_groups(files)
    runner.check_each_file_once(groups, files)
    assert ["tests/test_m1_32_scoring.py"] in groups
    assert any(g and all(f.startswith("tests/reference/") for f in g) for g in groups)


def test_grouping_catches_a_missing_or_doubled_file():
    files = ["tests/test_a.py", "tests/test_b.py", "tests/test_c.py"]
    runner.check_each_file_once(runner.make_groups(files), files)
    for bad in ([["tests/test_a.py"]], [["tests/test_a.py", "tests/test_b.py"], files]):
        try:
            runner.check_each_file_once(bad, files)
        except AssertionError:
            continue
        raise AssertionError("bad grouping was accepted")


def test_status_once_prints_and_returns(capsys, monkeypatch):
    monkeypatch.setattr(status, "screen", lambda: "SCREEN")
    status.main([], interactive=False)
    status.main(["--once"], interactive=True)
    assert capsys.readouterr().out == "SCREEN\nSCREEN\n"
