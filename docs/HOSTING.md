# Hosting the app online (M0-22)

All on Amazon, all in Terraform. No containers, no Kubernetes.

- **Website:** Amplify Hosting, Next.js server rendering, built from branch `v2` (`ai_investment_platform/`).
- **API:** one Lightsail server (1 GB), Python as one `systemd` service, behind CloudFront for HTTPS.
- **Code:** `terraform/bootstrap/` (state bucket, run once), `terraform/hosting/` (everything else). `terraform/main.tf` only destroys the old EC2 server: its state is in Jenkins and the new code never touches it.

**Status: `terraform fmt` and `terraform validate` pass in both folders (2026-12-24). Nothing has been planned, applied or run on Amazon.**

## Why this shape

- **HTTPS: CloudFront, not Caddy.** CloudFront gives a free `https://xxxx.cloudfront.net` address with AWS's certificate. Caddy needs a real name to get a certificate, so a free `sslip.io` name would be a third party we depend on and share rate limits with. Cost of CloudFront: about $0 at our size.
- **Weak spot, said plainly:** CloudFront to the server is plain HTTP, because a bare IP address cannot have a certificate CloudFront accepts. The link is AWS to AWS, but it is not encrypted. If that is not acceptable, the fix is a domain (about $12 a year) and a certificate on the server.
- **"Only CloudFront may reach the server":** Lightsail's firewall cannot list CloudFront's addresses. So port 80 is open, and nginx on the server returns 403 to any request without a secret header that only our CloudFront adds. That header value is made by Terraform and is the one gate value that sits in state (private, encrypted).
- **Nothing logged in is cached:** the cache policy is `CachingDisabled` for every path, and `Authorization` is passed through. Long requests: 60 s, the most AWS allows without asking. The app starts long jobs in the background and the page polls, so this should be enough (not checked).
- **Lambda / App Runner:** no. Lambda breaks background jobs, the price cache and the start-up sweep. App Runner takes no new customers.
- **Updates without SSH or a key in Jenkins:** the server pulls. A timer every 2 minutes fetches the branch, builds the new version next to the old one, switches, and checks `/health` for 60 s. If it fails, it goes back to the last good version and does not retry that commit. Jenkins is not involved. Port 22 is closed.
- **Keys:** never in Terraform, variables, state, user data or logs. Lightsail servers have no instance role, so the server cannot ask AWS for secrets. Instead you type them once, on the server, with hidden input (`sudo agentum-set-secrets`). They go in `/etc/agentum/backend.env`, readable only by root and the API's own user, and `systemd` loads them as environment variables. The server needs no AWS key at all.

### What still ends up in state (private, encrypted, versioned S3)

1. The GitHub token, because Amplify's Terraform resource needs it. Make it fine-grained, read-only, this one repo.
2. The CloudFront gate value (above).
3. The Supabase address and **publishable** key (public by design: every browser gets them). The Supabase **secret** key and every AI key are never given to Terraform or Amplify.

## Steps (12)

1. Merge `backend-engineer/M0-3` into `v2` (its CORS code is needed) and push `v2`.
2. Install Terraform 1.10 or newer and the AWS CLI. Sign in as yourself (`aws configure sso`). Do not give any key to an agent.
3. On GitHub make a fine-grained token: this repo only, read-only Contents and Metadata, plus whatever Amplify asks for webhooks (it tells you on the first apply).
4. Make the state bucket (about $0): `terraform -chdir=terraform/bootstrap init`, then `plan`, then `apply`. Copy the `state_bucket` name it prints.
5. `terraform -chdir=terraform/hosting init -backend-config="bucket=<state_bucket>"`.
6. In the same PowerShell window set the values (they stay in the window, not in a file): `$env:TF_VAR_repo_url`, `TF_VAR_github_token` (use `Read-Host`), `TF_VAR_supabase_url`, `TF_VAR_supabase_publishable_key`, `TF_VAR_alert_email`. Optional: `TF_VAR_budget_usd`, `TF_VAR_deploy_branch`.
7. `terraform -chdir=terraform/hosting plan`. Read it: about 15 things made, nothing destroyed. Then `apply`. Cost: about $8 to $10 a month (table below). The first build takes several minutes.
8. Type the keys once. Lightsail console, `agentum-api`, Networking, IPv4 Firewall, add rule SSH restricted to "Lightsail browser SSH/RDP". Open "Connect using SSH", run `sudo agentum-set-secrets`, and answer every prompt (names listed there). `CORS_ORIGINS` is the `website_address` output, exactly. The gate prompt wants `terraform -chdir=terraform/hosting output -raw origin_gate`. Then delete the SSH rule. (The next `apply` removes it too.)
9. Check the API: open `<api_address>/health` in a browser. It must answer. Before step 8 it answers 403; that is correct.
10. Supabase, Authentication, URL Configuration: add `<website_address>/auth/confirm` to the redirect list. No wildcards.
11. On your phone open `website_address`. Sign in. Passkeys do not carry over: make a new one on this address.
12. Search a ticker on the New page and run one test of `SPY` (problem 9 below). If either fails, read `journalctl -u agentum-api` on the server and tell the orchestrator before anyone else uses it.

### Check the files (before step 4)

`terraform fmt -check -recursive terraform/bootstrap terraform/hosting`, then in each of the two folders `terraform init -backend=false` and `terraform validate`. Commit the `.terraform.lock.hcl` files they create (hashes, no secrets): that pins the provider versions exactly.

## Update, undo, turn off

- **Update:** push to `v2`. Amplify rebuilds the page. The server picks up the API within 2 minutes. Look at `sudo journalctl -u agentum-update` on the server for "now running <commit>". Every update restarts the API and ends running jobs (problem 6). Do not push while someone is building.
- **Undo a bad update:** the server undoes it by itself if `/health` fails. If it passes but is wrong, revert the commit on `v2` and push. The page: Amplify console, the branch, redeploy an earlier build.
- **Change a key:** step 8 again; Enter keeps the others.
- **Turn off for a while:** Lightsail console, stop the server (its address stays, billing continues at a lower rate; unchecked). To pay nothing: undo, below.
- **Undo everything:** `terraform -chdir=terraform/hosting destroy`. This touches only the new hosting. The state bucket stays (about $0); delete it in the console only if you are done for good. Remove the Supabase redirect from step 10.

## Money

Region `us-east-2`. Alarm: an email at 80% of `budget_usd` (default $20) actual spend, and at a 100% forecast. **Unchecked** means I could not look at Amazon's page today; check before you apply.

| Resource | Per month | Checked? |
|---|---|---|
| Lightsail server, 1 GB, includes its address and transfer | $7 | Yes, 2026-12-24 |
| Lightsail static IP (while attached) | $0 | No |
| CloudFront, price class 100, no caching | $0 under the free tier (1 TB, 10M requests) | No |
| Amplify build minutes (about 3 min a push) | about $0.03 a push | No |
| Amplify page hosting and server rendering (one user) | under $1 | No |
| S3 state bucket | under $0.10 | No |
| AWS Budgets (first two are free) | $0 | No |
| Secrets, IAM, Terraform | $0 | n/a |
| **Total** | **about $8 to $10** | |

## CORS and previews

The API allows only the exact list in `CORS_ORIGINS`, never `*`. The hosted branch has one address, so list only that. Amplify previews of other branches are not turned on. To try another page address, add it to `CORS_ORIGINS` (step 8).

## Check it on this computer

`python scripts/preview.py --fake-auth` serves the production build on `http://127.0.0.1:3100` and the API on `http://localhost:8100`, with a fake login, no Supabase. Use the `curl` checks from `backend-engineer/M0-3` to see: an allowed origin gets `access-control-allow-origin`, `http://evil.example` gets 400, an unknown header gets 400. Not run here.

## Every problem hosting would hit

| # | Problem | File | Cause | Fix |
|---|---|---|---|---|
| 1 | Fixed `localhost` | `backend/main.py` (M0-3) `parse_cors_origins` | Empty `CORS_ORIGINS` means `http://localhost:3000`, so every online call is blocked | Set `CORS_ORIGINS` (step 8) |
| 1b | Fixed `localhost` | `ai_investment_platform/lib/api.ts:27` | An unset `NEXT_PUBLIC_TRIGGER_API_URL` becomes the text `undefined/...` | Terraform sets it to the CloudFront address (`https://`, as a page on `https` may not call `http`) |
| 2 | Build-time variables | `lib/api.ts`, `lib/supabase/*.ts`, `proxy.ts`, `app/login/page.tsx` | `NEXT_PUBLIC_*` are written into the page at build | Set in `website.tf`. A change needs `apply`, then a rebuild |
| 3 | Windows-only code | `scripts/app.py`, `jenkins/*.ps1`, `Jenkinsfile` | Local and CI only. Linux file names are case-sensitive: a wrong capital in an `import` builds on Windows and fails on the server | Fix on the first failed build |
| 4 | Packages unpinned | `backend/requirements.txt` | Every line is `>=`, so each server build installs the newest. A new release can break `/health` (the server then keeps the old version, but the update never lands) | Pin: in a Python 3.12 Linux venv run `pip install -r requirements.txt` then `pip freeze` and keep that list. Not done: could not run pip. Backend-engineer's file |
| 5 | Needs the process awake | `routes/strategist.py`, `main.py` `/generate` | Builds and tests run as background tasks, up to 240 s | A server that is always on (Lightsail), not Lambda |
| 6 | Jobs lost on restart | `limits/quota.py` `sweep_running` | A restart or update ends running jobs; on start every `running` row is marked failed | Accepted. User sees "run it again" |
| 7 | More than one process | `limits/quota.py`, `market/cached.py` | Sweep assumes one process; the price cache is per process | `--workers 1` in the unit. Never add a second server without a lease column |
| 8 | Files written to disk | none found in `backend/` | `yfinance` keeps a small cache under the home folder | The unit sets `HOME` and `XDG_CACHE_HOME` to the one writable folder `/var/lib/agentum` |
| 9 | Yahoo blocking server addresses | `backend/market/yfinance_provider.py`, `/tickers/search`, `ingestion/validate.py` | Yahoo often refuses cloud addresses (AWS too). Search returns an empty list and adding a position says "Unknown ticker" | Test it (step 12). If blocked, a paid source behind `PriceProvider` is needed: Hamza's call |
| 10 | Passkeys | `lib/passkey.ts`, `app/login/passkey/page.tsx` | A passkey belongs to one site address | Sign in only on `website_address`. Check whether the Supabase passkey settings name the site |
| 11 | Supabase redirects | `app/auth/confirm/route.ts` | The new address is not in Supabase's list | Step 10 |
| 12 | `.env` files | `backend/db/client.py` `load_dotenv()`, `.gitignore` | The server has no `.env`; the real environment from `/etc/agentum/backend.env` is used | Never upload a `.env` |
| 13 | Secure headers | `ai_investment_platform/next.config.ts` | Browsers need `nosniff`, framing and referrer rules | Done in `next.config.ts` (moved from `vercel.json`). **Not done:** `Content-Security-Policy` (needs testing against Supabase and charts) and HSTS (add with a custom domain). The API sends no headers |
| 14 | Amplify and Next.js 16 | `package.json` `next 16.4.6`, `proxy.ts` | Amplify's docs list supported Next.js versions; I could not confirm 16 and its `proxy.ts` | If the first build or the middleware fails, tell the orchestrator. Fallback: a second small Lightsail server running `next start` behind the same CloudFront (about +$7) |
| 15 | CloudFront needs a name | `terraform/hosting/api.tf` | CloudFront refuses a bare IP as origin; I use AWS's `ec2-<ip>.<region>.compute.amazonaws.com` name for the static IP. Not checked that it resolves for Lightsail | If `apply` or `/health` fails on this, say so; the other route is `aws_lightsail_distribution` (about $5 more) |

## What was not done

Nothing planned or applied. Pinned `requirements`, CSP and HSTS not done. New variable names are `TF_VAR_*` typed in a shell, so they are not in `.env.example`.
