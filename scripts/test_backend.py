"""Run the backend tests in up to 5 parallel pytest processes (standard library only).

    python scripts/test_backend.py
"""

import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

BACKEND = Path(__file__).resolve().parent.parent / "backend"
MAX_PROCESSES = 5
SLOW_FILES = ["tests/test_m1_32_scoring.py"]
SLOW_DIRS = ["tests/reference"]


def test_files() -> list[str]:
    return sorted(p.relative_to(BACKEND).as_posix() for p in (BACKEND / "tests").rglob("test_*.py"))


def make_groups(files: list[str]) -> list[list[str]]:
    """Slow files and slow folders get a group each; the rest is dealt out over the remaining processes."""
    groups = [[f] for f in SLOW_FILES if f in files]
    for d in SLOW_DIRS:
        group = [f for f in files if f.startswith(d + "/")]
        if group:
            groups.append(group)
    taken = {f for g in groups for f in g}
    rest = [f for f in files if f not in taken]
    n = max(1, min(MAX_PROCESSES - len(groups), len(rest)))
    groups += [rest[i::n] for i in range(n) if rest[i::n]]
    return groups


def check_each_file_once(groups: list[list[str]], files: list[str]) -> None:
    flat = [f for g in groups for f in g]
    assert sorted(flat) == sorted(files), "every test file must be in exactly one group"
    assert len(groups) <= MAX_PROCESSES, "too many processes"


def run_group(files: list[str], procs: list) -> tuple[int, str]:
    proc = subprocess.Popen(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-q", *files],
        cwd=BACKEND, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, encoding="utf-8", errors="replace",
    )
    procs.append(proc)
    out = proc.communicate()[0]
    return proc.returncode, out


def main() -> int:
    files = test_files()
    groups = make_groups(files)
    check_each_file_once(groups, files)
    procs: list = []
    pool = ThreadPoolExecutor(len(groups))
    try:
        results = list(pool.map(lambda g: run_group(g, procs), groups))
    except KeyboardInterrupt:  # the children get Ctrl+C from the terminal too; make sure
        for p in procs:
            p.terminate()
        pool.shutdown(wait=False, cancel_futures=True)
        raise
    failed = False
    for i, (files_in_group, (code, out)) in enumerate(zip(groups, results), 1):
        lines = out.strip().splitlines()
        summary = lines[-1] if lines else "no output"
        print(f"group {i} ({len(files_in_group)} files, exit {code}): {summary}")
        if code != 0:  # exit 5 means nothing collected, which also counts as a failure
            failed = True
            print(out)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
