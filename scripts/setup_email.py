"""Send Agentum's sign-in codes through Resend. Run it yourself, in your own terminal:

    .venv/Scripts/python scripts/setup_email.py

It asks for a Supabase access token and a Resend key, changes the email settings in Supabase,
and forgets both. Nothing is saved, printed or put in a file.
"""

import sys
from getpass import getpass

import httpx

API = "https://api.supabase.com/v1"
SUBJECT = "Your Agentum code"
BODY = (
    "<h2>Your Agentum code is {{ .Token }}</h2>"
    "<p>Enter it on the sign-in page. If you didn't ask for this, ignore this email.</p>"
)


def ask_secret(label: str, prefix: str) -> str:
    # Some terminals add control characters when pasting.
    value = "".join(c for c in getpass(f"{label} (hidden as you paste): ") if c.isprintable()).strip()
    if not value.startswith(prefix):
        sys.exit(f"That should start with {prefix}. Nothing was changed.")
    return value


def call(client: httpx.Client, method: str, path: str, **kwargs):
    try:
        response = client.request(method, API + path, **kwargs)
    except httpx.HTTPError as error:
        sys.exit(f"Could not reach Supabase ({type(error).__name__}).")
    if response.is_error:
        # Never print the request: it holds the keys.
        sys.exit(f"Supabase refused ({response.status_code}): {response.text[:300]}")
    return response.json()


def main(client: httpx.Client) -> None:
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
    sender = input("Send from [onboarding@resend.dev]: ").strip() or "onboarding@resend.dev"
    config = f"/projects/{project.get('ref') or project['id']}/config/auth"

    # Supabase only allows its emails to be edited once a sender is set, so that goes first.
    call(client, "PATCH", config, json={
        "smtp_host": "smtp.resend.com",
        "smtp_port": "465",
        "smtp_user": "resend",
        "smtp_pass": ask_secret("Resend key", "re_"),
        "smtp_admin_email": sender,
        "smtp_sender_name": "Agentum",
    })
    call(client, "PATCH", config, json={
        "mailer_subjects_magic_link": SUBJECT,
        "mailer_subjects_confirmation": SUBJECT,
        "mailer_templates_magic_link_content": BODY,
        "mailer_templates_confirmation_content": BODY,
    })
    now = call(client, "GET", config)
    done = now.get("smtp_host") == "smtp.resend.com" and all(
        "{{ .Token }}" in (now.get(f"mailer_templates_{name}_content") or "") for name in ("magic_link", "confirmation")
    )
    if not done:
        sys.exit("Supabase accepted the changes but does not show them. Check Authentication, Emails.")
    print(f"Done. {project['name']} now emails codes from {sender}.")


if __name__ == "__main__":
    with httpx.Client(timeout=30) as http:
        main(http)
