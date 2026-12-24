"""Open the app on this computer: backend and frontend together. Ctrl+C to close.

    python scripts/app.py        # then visit http://localhost:3000
"""

import os
import shutil
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def stop(process: subprocess.Popen) -> None:
    if os.name == "nt":  # terminate() would leave Next.js running
        subprocess.run(["taskkill", "/T", "/F", "/PID", str(process.pid)], capture_output=True)
    else:
        process.terminate()


def main() -> None:
    npm = shutil.which("npm") or sys.exit("Node.js is not installed.")
    processes = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--port", "8000"], cwd=ROOT / "backend"),
        subprocess.Popen([npm, "run", "dev"], cwd=ROOT / "ai_investment_platform"),
    ]
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(1)
        sys.exit("One half of the app stopped. See the error above.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            stop(process)


if __name__ == "__main__":
    main()
