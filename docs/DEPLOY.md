# How the pipeline works (after M0-13)

A push to `main` starts Jenkins (GitHub webhook, job `ai-investment-platform`, branch `*/main`). It builds, tests and pushes images to Docker Hub. **It no longer touches AWS and deploys nothing.** Work on `v2`. Only you merge to `main`.

## Stages (`Jenkinsfile`)
| # | Stage | What it does | Credentials (Jenkins IDs) | Touches |
|---|---|---|---|---|
| 1 | Build | `npm ci`, `npm run build` | `supabase-url`, `supabase-publishable-key`, `trigger-api-url` | nothing outside the PC |
| 2 | Test | Backend unit tests (`pytest` in `backend/`), then starts both servers and runs the Selenium tests (`jenkins/run-selenium.ps1`) | `supabase-secret-key`, `gemini-api-key`, `fred-api-key`, `finnhub-api-key`, `alpha-vantage-api-key`, `sec-edgar-user-agent` | **the real Supabase database** (tests add and delete rows with the secret key); Gemini, Finnhub etc. if a test triggers them |
| 3 | Docker Build | Builds the frontend and backend images. The frontend gets the `trigger-api-url` credential baked in (no server IP any more) | `dockerhub` | local Docker |
| 4 | Docker Push | Pushes `<user>/ai-investment-platform:<build>` and `:latest`, plus `-backend:<build>` | `dockerhub` | **Docker Hub** |

Removed in M0-13: Terraform apply, Ansible configure, Run Container, Kubernetes, the `runAnsible` helper and `jenkins/write-backend-env.ps1` (its file is marked for deletion: the orchestrator should delete it). No Jenkinsfile stage uses the `aws-access-key-id` or `aws-secret-access-key` credentials any more.

**Recommendation on stages 3-4:** nothing uses these images today, so I recommend removing both (and the `dockerhub` credential) unless the managed-host plan in `docs/design/M0-13-terraform.md` needs them. I left them in. They only write to Docker Hub, which is free for this use.

One-time setup scripts: `jenkins/setup-job.ps1` (creates the job from `job-config.xml`) and `jenkins/add-credentials.ps1` (reads `.env.local` and `backend/.env` and creates the credentials; it never prints them). It never created the AWS or Docker Hub credentials, so those were added by hand.

## What costs money
- **Now:** nothing from the pipeline. Docker Hub is free for what is pushed here. Supabase, Gemini and Finnhub use your existing plans.
- **Until you tear it down:** the old EC2 server, if it still exists. About $30/month for the `t3.medium` plus about $5 for disk and the public IPv4 address (my estimate from list prices, not checked in your bill). Pushes no longer change it, so it just keeps running and billing.

## Stop it
- **Stop builds:** Jenkins -> the job -> Disable Project. Also remove the GitHub webhook. Both are free and reversible.

## Tear down the old AWS server (Hamza runs this, not an agent)
Do it in this order. `terraform/main.tf` stays in the repo until step 6 is done, because it is what destroys the server.

1. **Disable the Jenkins job** (above), so no build runs while you work.
2. **Find the state file.** It is `terraform.tfstate` inside the job's workspace, in the `terraform/` folder. On a default Windows Jenkins service that is probably `C:\ProgramData\Jenkins\.jenkins\workspace\ai-investment-platform\terraform\` (unchecked: your path may differ; Jenkins -> the job -> Workspace shows it). **Copy the whole `terraform/` folder to a safe place first**, including the hidden `.terraform` folder and `terraform.tfstate`, and work from the copy.
3. **Set the AWS keys** for your shell (the same values as the Jenkins credentials `aws-access-key-id` and `aws-secret-access-key`; do not paste them into chat or files):
   ```
   $env:AWS_ACCESS_KEY_ID = "..."
   $env:AWS_SECRET_ACCESS_KEY = "..."
   ```
4. **Preview, then destroy**, from the copied `terraform/` folder:
   ```
   terraform init -input=false
   terraform plan -destroy
   terraform destroy
   ```
   The plan must list exactly: `aws_instance.app`, `aws_security_group.app`, `aws_key_pair.app`, `tls_private_key.ssh`, `local_sensitive_file.ssh_key`. Anything else, stop and ask. Type `yes` to confirm. Cost: free; it ends the ~$35/month.
5. **Check the AWS console, region us-east-2 (Ohio)** (top-right region menu). Each list must show nothing left from this project:
   - EC2 -> Instances: no instance named `ai-investment-platform` (state `Terminated` is fine and disappears after about an hour).
   - EC2 -> Volumes: none left (the 20 GB disk goes with the instance).
   - EC2 -> Elastic IPs: none (this project never created one).
   - EC2 -> Key Pairs: no `ai-platform-key`.
   - EC2 -> Security Groups: no `ai-platform-sg`.
   - Also open the EC2 Dashboard ("Resources" panel) to see counts in this region, and use the region menu to glance at other regions in case a run was started with another one (unchecked: the code only uses us-east-2).
   - Next day: Billing -> Bills, confirm EC2 charges stop.
6. **Clean up the repo:** tell the orchestrator the destroy is done. Then `terraform/main.tf`, `ansible/` and the `aws-*` Jenkins credentials can be deleted, and the AWS keys can be deactivated in IAM.

### If the state file is gone
`terraform destroy` with no state does nothing, and a fresh `terraform apply` would fail with "already exists" for `ai-platform-key` and `ai-platform-sg`. Do **not** run apply. Delete by hand in the console (us-east-2), in this order:
1. EC2 -> Instances -> select `ai-investment-platform` -> Instance state -> Terminate. Wait until it shows Terminated.
2. EC2 -> Security Groups -> delete `ai-platform-sg` (it fails while the instance still exists).
3. EC2 -> Key Pairs -> delete `ai-platform-key`.
4. Check Volumes and Elastic IPs are empty, then do the checks in step 5 above.

If two instances carry that name, a rebuild happened at some point: terminate each, after checking the launch time is from this project.

## What fails if Jenkins runs today
- The Test stage fails at `pip install -r backend\requirements-dev.txt` until that file arrives from the backend role. After that, any failing unit test stops the stage.
- I cannot see the Jenkins machine, so I do not know if Docker Desktop, Node, Python and Chrome are there, or if the credentials exist.

# Changes needed for logins (M0)
Not made yet. From `docs/design/M0-1.md`. The old items about the server address and the k3s copy no longer apply: with no server there is no deployed `CORS_ORIGINS` yet, and `docs/design/M0-1.md` still mentions `http://3.23.129.7` in section 6 and item 14 (not mine to edit: use the new host's address when there is one).
1. `backend/main.py` lines 18-24: replace `allow_origins=["*"]`, `allow_methods=["*"]`, `allow_headers=["*"]` with the `CORS_ORIGINS` list (default `http://localhost:3000`), methods `GET, POST, DELETE`, headers `Authorization, Content-Type`. Backend engineer.
2. `backend/.env.example`: add `CORS_ORIGINS=` with an empty value. Add `PyJWT[crypto]` to `backend/requirements.txt` with a pinned version (the image installs it by itself).
3. `testing_scripts/conftest.py`:
   - lines 43-47 (`db`): keep the secret-key client, add a session fixture that creates and deletes `selenium-owner@agentum.test`, and a `signed_in` fixture that logs in through `/login`.
   - lines 50-55 (`held_tickers`, `remove_positions`): filter by the test user's id.
   - lines 76-81 (`hold_position`): add the `Authorization: Bearer` header. Get the token from a separate client built with `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, which the Jenkinsfile already sets.
   - Every `testing_scripts/test_*.py` that opens a page needs `signed_in`, or `proxy.ts` sends it to `/login`.
4. `backend/tests/sql/policies.sql` needs a local `supabase start`, so Jenkins will not run it. Run it by hand.
5. Not in the pipeline, done by you: the owner SQL, the migration, and the Supabase dashboard settings (item 14 in the design).
