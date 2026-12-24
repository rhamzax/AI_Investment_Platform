"""Open the company: start every role as its own A2A service. Ctrl+C to close.

    python -m company.start             # real work, uses your Claude plan or API key
    python -m company.start --dry-run   # canned replies, free, to test the messaging
"""

import os
import secrets
import shutil
import signal
import subprocess
import sys
import time

import httpx
from a2a.utils.constants import AGENT_CARD_WELL_KNOWN_PATH

from company.roster import ROOT, STATE_DIR, employees, model_for, stop

STARTUP_SECONDS = 60


def write_token() -> None:
    STATE_DIR.mkdir(exist_ok=True)
    (STATE_DIR / ".gitignore").write_text("*\n", encoding="utf-8")
    path = STATE_DIR / "token"
    path.unlink(missing_ok=True)
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
    with os.fdopen(descriptor, "w", encoding="utf-8") as file:
        file.write(secrets.token_urlsafe(32))


def main(args: list[str]) -> None:
    if args not in ([], ["--dry-run"]):
        sys.exit(__doc__)
    env = {**os.environ, "COMPANY_DRY_RUN": "1" if args else "0"}
    staff = employees()

    for person in staff.values():
        try:
            httpx.get(person.url, timeout=2)
        except httpx.TransportError:
            continue
        sys.exit(f"Port {person.port} is in use. Is the company already running?")

    signal.signal(signal.SIGTERM, signal.default_int_handler)  # close cleanly on kill too
    write_token()
    shutil.rmtree(STATE_DIR / "now", ignore_errors=True)  # left over if the company was killed
    processes = {
        role: subprocess.Popen(
            [sys.executable, "-m", "company.service", role],
            cwd=ROOT, env=env, start_new_session=True,
        )
        for role in staff
    }
    try:
        deadline = time.monotonic() + STARTUP_SECONDS
        for person in staff.values():
            while True:
                if processes[person.role].poll() is not None:
                    sys.exit(f"{person.title} stopped while starting. See the error above.")
                try:
                    card = httpx.get(person.url + AGENT_CARD_WELL_KNOWN_PATH, timeout=5).json()
                    break
                except httpx.TransportError:
                    if time.monotonic() > deadline:
                        sys.exit(f"{person.title} did not start in time.")
                    time.sleep(0.2)
            print(f"  {card['name']:20} {model_for(person.role):10} {person.url}", flush=True)

        mode = "dry run, canned replies" if args else "live"
        print(f"\n{len(staff)} agents ready ({mode}). In another terminal: claude --agent orchestrator", flush=True)
        while True:
            for role, process in processes.items():
                if process.poll() is not None:
                    sys.exit(f"{role} stopped. Closing the company.")
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nClosing.")
    finally:
        for process in processes.values():
            stop(process)
        for process in processes.values():
            process.wait()
        (STATE_DIR / "token").unlink(missing_ok=True)


if __name__ == "__main__":
    main(sys.argv[1:])
