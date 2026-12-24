# M0-13: What should Terraform manage now?

Terraform for EC2 and Kubernetes is out (`terraform/main.tf` stays only for the destroy, see `docs/DEPLOY.md`). Prices are list prices from memory. **Everything marked (unchecked) I have not verified: check the vendor page before you pay.** No code is written yet.

| | (a) Supabase auth settings | (b) GitHub settings | (c) Managed hosting |
|---|---|---|---|
| **Gives** | Email confirmation, site URL, redirect URLs kept in code and reviewable, not clicked in a dashboard (M0-1 item 14) | `main` protected: no direct push or force-push, required checks. Backs up rule 7 | Frontend and backend online with HTTPS, no server to patch |
| **Monthly cost** | $0 on your current Supabase plan | $0 if the repo is public; private repos may need a paid plan for branch protection (unchecked) | Frontend $0-20; backend about $5-10 (unchecked, see below) |
| **Key** | Supabase personal access token (not the project keys) | GitHub fine-grained token, repo Administration write | One API key per host |
| **Provider** | `supabase/supabase` (settings resource; field coverage for auth unchecked) | `integrations/github` | Vercel: `vercel/vercel`. Render: `render-oss/render` (unchecked). Railway, Fly: community or limited (unchecked) |
| **Risk** | A wrong site URL or redirect breaks every login. Auth block may overwrite settings not in code: import first, read the plan | A rule that is too strict locks you out of `main`: keep yourself as bypass admin | Real money and a public attack surface. Env vars (all keys) must reach the host, and the Terraform state would hold them |

## State (all three)
State holds secrets. Not S3 (no AWS now). Recommend **HCP Terraform free tier** with remote state (limits unchecked), or a local state file kept out of git and backed up. Never in the repo, never in Jenkins workspace again. Token comes from your shell, not Jenkins, so a push cannot change anything.

## Hosting and the backend's needs
FastAPI needs background tasks (a process that keeps running after the response) and, from M2, a daily scheduler.
- **Vercel:** frontend only. Its functions are short-lived, so it does **not** suit the backend. Hobby plan is non-commercial (unchecked).
- **Render:** always-on web service (paid, about $7, unchecked) runs background tasks. Cron jobs are a separate paid service (unchecked). Free tier sleeps: no.
- **Railway:** always-on service plus cron schedule, usage-based about $5+ (unchecked).
- **Fly.io:** always-on machine plus scheduled machines (unchecked).
Alternative with no extra cron service: run the scheduler inside the always-on backend process (APScheduler), valid on any always-on host, but a restart can skip a run.

## Recommendation: first step is (a)
It costs $0, needs no new vendor, and replaces a manual dashboard task already on your list. Scope: import the current auth settings, set localhost URLs only, check `terraform plan` shows no unintended change, then apply by hand (you run it, not Jenkins). Do (b) second. Leave (c) until the app has users: a host choice also decides the CORS origin and Site URL.

## Decisions for Hamza
1. Approve (a) as the first step and create a Supabase access token.
2. Is the repo public or private (decides (b) cost)?
3. State in HCP Terraform, or local and backed up?
