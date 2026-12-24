# M0-22 fix 1: host on Amazon, all of it in Terraform

Hamza decided: everything on Amazon, managed by Terraform. This replaces Vercel and Render. No containers and no Kubernetes. Write it; do not run `apply`, and do not read or ask for any key.

**Shape** (challenge it in the doc if you find something cheaper and as simple):
- **Website:** Amplify Hosting (`aws_amplify_app`, `aws_amplify_branch`), Next.js server rendering, `ai_investment_platform/` as the root, built from one branch.
- **Backend:** one Lightsail server, 1 GB, about $7 a month including its address (checked today on Amazon's price page). App Runner takes no new customers. Lambda does not suit us: background jobs, an in-memory price cache, and a start-up sweep that fails running jobs. Python runs as a `systemd` service, one process, restarts by itself, its own user, only this service's files writable.
- **HTTPS is required** or phones will block the calls. Compare CloudFront in front of the server with Caddy on the server, and pick one that needs no paid domain. If CloudFront: only it may reach the server's port, long requests must not be cut off, and nothing with a login may be cached.
- **Updates:** a push to the hosted branch updates both halves. The server must not need an open SSH port or a key in Jenkins. If the backend's new version fails `/health`, go back to the last good one.
- **Keys:** never in Terraform files, variables, state, user data or logs. Say where Hamza types them once, and how the server reads them. Lightsail servers have no instance role, so deal with that honestly.
- **State:** private, encrypted, versioned S3 with locking, made by a small separate `terraform/bootstrap`. Never in the repo.
- **Money:** a budget alarm by email (address passed as a variable, never written in a file), and a table of every resource with its monthly price. Mark each price you could not check.
- **Old server:** `terraform/main.tf` is only there to destroy the old EC2 server and its state is in Jenkins. Put the new code in `terraform/hosting/` so the two can never touch each other. Say this clearly at the top of both.

Remove `render.yaml` and `vercel.json`, but keep the security headers by moving them to `next.config.ts`. Rewrite `docs/HOSTING.md`: at most 12 steps in plain words from no setup to opening the app on a phone, plus updating, undoing and turning it off. Keep the table of problems, updated.

Run `terraform fmt -check` and `terraform init -backend=false && terraform validate` in each new folder if your tools allow it. If not, say so and I will run them. Answer under 200 words: monthly cost, decisions, what is unchecked.
