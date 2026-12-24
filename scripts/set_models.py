"""Choose which model each build-team agent uses.

.claude/team.json is the source of truth. This script copies each role's
model into the `model:` line of .claude/agents/<role>.md.

    python scripts/set_models.py show
    python scripts/set_models.py apply
    python scripts/set_models.py set <role> <model>
    python scripts/set_models.py preset <name>
"""

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TEAM_FILE = ROOT / ".claude" / "team.json"
AGENTS_DIR = ROOT / ".claude" / "agents"
MODEL_LINE = re.compile(r"^model:.*$", re.MULTILINE)
SAFE_MODEL = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._:/\[\]-]*$")


def load() -> dict:
    return json.loads(TEAM_FILE.read_text(encoding="utf-8"))


def split_frontmatter(text: str, path: Path) -> tuple[str, str]:
    parts = text.split("---\n", 2)
    if len(parts) != 3 or parts[0] != "":
        sys.exit(f"{path} has no frontmatter")
    return parts[1], parts[2]


def check(team: dict[str, str]) -> None:
    files = {p.stem for p in AGENTS_DIR.glob("*.md")}
    if files != set(team):
        sys.exit(f"team.json and .claude/agents differ: {sorted(files ^ set(team))}")
    for role, model in team.items():
        if not SAFE_MODEL.match(model):
            sys.exit(f"Invalid model name for {role}: {model!r}")


def apply(data: dict) -> None:
    team = data["team"]
    check(team)
    for role, model in team.items():
        path = AGENTS_DIR / f"{role}.md"
        front, body = split_frontmatter(path.read_text(encoding="utf-8"), path)
        if MODEL_LINE.search(front):
            front = MODEL_LINE.sub(lambda _: f"model: {model}", front, count=1)
        else:
            front += f"model: {model}\n"
        path.write_text(f"---\n{front}---\n{body}", encoding="utf-8")
    TEAM_FILE.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
    show(data)
    print("\nRestart Claude Code to pick up changes.")


def show(data: dict) -> None:
    for role, model in data["team"].items():
        print(f"{role:20} {model}")


def main(args: list[str]) -> None:
    data = load()
    match args:
        case ["show"]:
            show(data)
        case ["apply"]:
            apply(data)
        case ["set", role, model]:
            if role not in data["team"]:
                sys.exit(f"Unknown role {role!r}. Choose from: {', '.join(data['team'])}")
            data["team"][role] = model
            apply(data)
        case ["preset", name]:
            if name not in data["presets"]:
                sys.exit(f"Unknown preset {name!r}. Choose from: {', '.join(data['presets'])}")
            data["team"] = dict(data["presets"][name])
            apply(data)
        case _:
            sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
