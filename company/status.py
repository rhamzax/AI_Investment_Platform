"""Watch the company work. In a terminal it refreshes every 2 seconds, Ctrl+C to close.
Piped, or with --once, it prints once and exits.

    python -m company.status [--once]
"""

import json
import os
import sys
import time

from company.roster import STATE_DIR, employees, model_for
from company.worktree import changed, path_for


def screen() -> str:
    lines = [f"Agentum company, {time.strftime('%H:%M:%S')}", ""]
    for role in employees():
        try:
            now = json.loads((STATE_DIR / "now" / f"{role}.json").read_text(encoding="utf-8"))
        except (FileNotFoundError, json.JSONDecodeError):  # idle, or caught mid-write
            lines.append(f"  idle     {role}")
            continue
        minutes, seconds = divmod(int(time.time() - now["since"]), 60)
        lines.append(f"  WORKING  {role} ({model_for(role)})  {minutes}m{seconds:02}s  {now['task']}")
        lines += [f"             {name}" for name in sorted(changed(path_for(role)))]
    lines += ["", "Last finished:"]
    log = STATE_DIR / "messages.jsonl"
    for line in log.read_text(encoding="utf-8").splitlines()[-5:] if log.exists() else []:
        done = json.loads(line)
        title = done["brief"].strip().splitlines()[0].lstrip("# ")
        cost = f"${done['cost_usd']:.2f}" if done["cost_usd"] is not None else "cost unknown"
        lines.append(f"  {'done  ' if done['ok'] else 'FAILED'}  {done['to']}  {done['seconds']:.0f}s  {cost}  {title}")
    return "\n".join(lines)


def main(argv: list[str], interactive: bool) -> None:
    if "--once" in argv or not interactive:  # piped output or --once: print one screen and exit
        print(screen())
        return
    try:
        while True:
            text = screen()
            os.system("cls" if os.name == "nt" else "clear")
            print(text, flush=True)
            time.sleep(2)
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main(sys.argv[1:], sys.stdout.isatty())
