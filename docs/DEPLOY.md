# How the deploy works

A push to `main` starts Jenkins (GitHub webhook, job `ai-investment-platform`, branch `*/main`). It tests, builds, pushes images and **changes the real server**. Work on `v2`. Only you merge to `main`.

## Stages (`Jenkinsfile`)
| # | Stage | What it does | Credentials (Jenkins IDs) | Touches |
|---|---|---|---|---|
| 1 | Build | `npm ci`, `npm run build` | `supabase-url`, `supabase-publishable-key`, `trigger-api-url` | nothing outside the PC |
| 2 | Test | Backend unit tests (`pytest` in `backend/`, no secrets), then starts both servers and runs the Selenium tests (`jenkins/run-selenium.ps1`) | `supabase-secret-key`, `gemini-api-key`, `fred-api-key`, `finnhub-api-key`, `alpha-vantage-api-key`, `sec-edgar-user-agent` | **the real Supabase database** (tests add and delete rows with the secret key); Gemini, Finnhub etc. if a test triggers them |
| 3 | Docker Build | Builds the frontend and backend images. The frontend gets `http://3.23.129.7:8000` baked in | `dockerhub` | local Docker |
| 4 | Docker Push | Pushes `<user>/ai-investment-platform:<build>` and `:latest`, plus `-backend:<build>` | `dockerhub` | **Docker Hub** |
| 5 | Terraform | `terraform apply -auto-approve`: one EC2 `t3.medium` in us-east-2, key pair, security group. Writes `ansible/key.pem` | `aws-access-key-id`, `aws-secret-access-key` | **AWS** |
| 6 | Ansible: Configure | Installs Docker and k3s on the server | `key.pem` | the server |
| 7 | Run Container | Copies the backend keys to the server, runs the backend (port 8000) and frontend (port 80) containers, deletes the key file | the six backend keys above | the server, and the real database through the backend |
| 8 | Kubernetes | Runs the frontend a second time in k3s, 3 copies, on a NodePort (30000-32767) | `key.pem` | the server |

One-time setup scripts: `jenkins/setup-job.ps1` (creates the job from `job-config.xml`) and `jenkins/add-credentials.ps1` (reads `.env.local` and `backend/.env` and creates the credentials; it never prints them).

## What costs money
- **AWS**, from stage 5, for as long as the server exists. About $30/month for the `t3.medium`, plus about $5 for disk and the public IPv4 address (my estimate from list prices, not checked in your bill).
- Docker Hub is free for what is pushed here. Supabase, Gemini and Finnhub use your existing plans.
- Nothing else. Rebuilding does not create a second server, as long as Terraform's state file (in the Jenkins workspace) still exists.

## Stop it or tear it down
- **Stop new deploys:** Jenkins -> the job -> Disable Project. Also remove the GitHub webhook. Both are free and reversible.
- **Stop a running build:** Abort it in Jenkins. Stages 5-8 change the server, so abort before stage 5 if unsure.
- **Stop the AWS bill:** open the Jenkins workspace folder `terraform/` and run `terraform destroy` with the two AWS keys set. It deletes the server, key pair and security group, and the app goes offline. Cost: free. Hamza runs it, not an agent.
- Docker Hub images stay until deleted by hand.

## What fails if Jenkins runs today
- The Test stage fails at `pip install -r backend\requirements-dev.txt` until that file arrives from the backend role. After that, any failing unit test stops the stage.
- If the Jenkins workspace was ever wiped, stage 5 fails with "already exists" errors for the key pair `ai-platform-key` and the group `ai-platform-sg`, because the state file lives in the workspace.
- Terraform picks the newest Ubuntu image on every run (`most_recent = true`). When Canonical publishes a new one, the next push replaces the server. Its IP changes, but the frontend image still points at `3.23.129.7`.
- I cannot see the Jenkins machine, so I do not know if Docker Desktop, Node, Python, Chrome and Terraform are there, or if the credentials exist.

# Changes needed for logins (M0)
Not made yet. From `docs/design/M0-1.md`:
1. `backend/main.py` lines 18-24: replace `allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]` with the `CORS_ORIGINS` list (default `http://localhost:3000`), methods `GET, POST, DELETE`, headers `Authorization, Content-Type`. Backend engineer.
2. `jenkins/write-backend-env.ps1` line 8-9: add `"CORS_ORIGINS"` to `$names`. The script throws on an empty value (line 12).
3. `Jenkinsfile` lines 144-152 (Run Container `environment`): add `CORS_ORIGINS = 'http://3.23.129.7'`. It is not a secret, so no credential is needed. The Test stage needs nothing, since the default matches.
4. `backend/.env.example`: add `CORS_ORIGINS=` with an empty value. Add `PyJWT[crypto]` to `backend/requirements.txt` with a pinned version (the image installs it by itself).
5. `testing_scripts/conftest.py`:
   - lines 43-47 (`db`): keep the secret-key client, add a session fixture that creates and deletes `selenium-owner@agentum.test`, and a `signed_in` fixture that logs in through `/login`.
   - lines 50-55 (`held_tickers`, `remove_positions`): filter by the test user's id.
   - lines 76-81 (`hold_position`): add the `Authorization: Bearer` header. Get the token from a separate client built with `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, which the Jenkinsfile already sets (lines 16-17).
   - Every `testing_scripts/test_*.py` that opens a page needs `signed_in`, or `proxy.ts` sends it to `/login`.
6. `jenkins/run-selenium.ps1`, `Jenkinsfile`: nothing for the Selenium change itself. `backend/tests/sql/policies.sql` needs a local `supabase start`, so Jenkins will not run it. Run it by hand.
7. Not in the pipeline, done by you: the owner SQL, the migration, and the Supabase dashboard settings (item 14 in the design).
8. The k3s copy of the frontend (stage 8) is on a different address from `CORS_ORIGINS`, so logins from it will be refused. Either add its address, or drop stage 8 (your choice).
