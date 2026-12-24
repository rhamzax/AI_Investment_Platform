"""Run one SQL migration file on your Supabase project. Run it yourself, in your own terminal:

    .venv/Scripts/python scripts/run_migration.py backend/db/migrations/002_m1_strategies.sql

It asks for a Supabase access token, shows which project and file, and waits for a yes.
The token is never printed or saved.
"""

import sys
from pathlib import Path

import httpx

from setup_email import ask_secret, call  # scripts/ is on sys.path when this file is run


def main(client: httpx.Client, path: Path) -> None:
    sql = path.read_text(encoding="utf-8")
    client.headers["Authorization"] = f"Bearer {ask_secret('Supabase access token', 'sbp_')}"
    projects = call(client, "GET", "/projects")
    if not projects:
        sys.exit("That token can see no projects.")
    for number, project in enumerate(projects, 1):
        print(f"  {number}. {project['name']}")
    choice = input("Number of the Agentum project: ").strip()
    if not choice.isdecimal() or not 1 <= int(choice) <= len(projects):
        sys.exit("No such project. Nothing was changed.")
    project = projects[int(choice) - 1]
    print(f"File: {path.name}")
    print(f"Project: {project['name']}")
    if input("Run this file on that project? Type yes: ").strip().lower() != "yes":
        sys.exit("Not run.")
    call(client, "POST", f"/projects/{project.get('ref') or project['id']}/database/query", json={"query": sql})
    print(f"Done. {path.name} ran on {project['name']}.")


if __name__ == "__main__":
    if len(sys.argv) != 2 or not Path(sys.argv[1]).is_file():
        sys.exit("Usage: python scripts/run_migration.py <file.sql>")
    with httpx.Client(timeout=120) as http:
        main(http, Path(sys.argv[1]))
