# Hosting the app online (M0-22)

Page on Vercel (`ai_investment_platform/`), API on Render (`backend/`, native Python, no container). Both rebuild when `v2` is pushed. `main`, Jenkins and `terraform/` are not touched: `vercel.json` stops Vercel building `main`, and `render.yaml` watches `v2` only.

**Status: written, not yet run.** The tool this was written in could not start Python or Node, so nothing below was tested on a real build. Run "Prove it on this computer" first.

## Steps for Hamza (11)

1. Merge `backend-engineer/M0-3` into `v2` first. Its CORS code is what the API needs. Then do "Prove it on this computer" below.
2. Choose the one stable page address now, for example `https://agentum-v2.vercel.app` (the name is yours; Vercel says if it is taken). It is used in steps 6, 7 and 8.
3. **Render**: New, Blueprint, pick this repo and branch `v2`, file `render.yaml`. It asks for the key names listed under "Names" below: paste each value from your own `.env`. Check the plan price on the screen before you approve. `starter` is a paid always-on plan, about US$7 a month by my memory, which I could not check. The free plan sleeps after 15 minutes and a sleep kills a strategy that is being built.
4. Copy the API address Render shows (`https://agentum-api...onrender.com`, may differ).
5. **Vercel**: Add New, Project, pick this repo. Root Directory `ai_investment_platform`. Settings, Git: Production Branch `v2`. Settings, Environment Variables, for Production and Preview: the three names under "Names". `NEXT_PUBLIC_TRIGGER_API_URL` is the address from step 4, starting `https://`, no `/` at the end. Deploy.
6. Vercel, Settings, Domains: add the address from step 2 and assign it to Git branch `v2`.
7. Render, Environment: set `CORS_ORIGINS` to exactly that address (`https://`, no `/` at the end). Saving restarts the API. Add `http://localhost:3000` after a comma only if you want local pages to use this API.
8. Supabase, Authentication, URL Configuration: add `https://<your address>/auth/confirm` to the redirect list. No wildcards. Leave Site URL alone while `main`'s site still uses it.
9. On your phone open the address. Vercel asks you to sign in to Vercel once (Deployment Protection on previews): that is expected.
10. Sign in. Passkeys do not carry over from `localhost`: make a new one on this address.
11. Check the two Yahoo-dependent things (problem 9 below): search a ticker on the New page and run one test of `SPY`. If they fail, read the Render logs and tell the orchestrator before anyone else uses it.

### Names (values never go in the repo)

- **Render** (`render.yaml`, all `sync: false` so you type them): `SUPABASE_URL`, `SUPABASE_SECRET_KEY`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_JWKS_URL`, `GEMINI_API_KEY`, `ANTHROPIC_API_KEY`, `FRED_API_KEY`, `FINNHUB_API_KEY`, `ALPHA_VANTAGE_API_KEY`, `SEC_EDGAR_USER_AGENT`, `CORS_ORIGINS`. Also set (not secret, already in the file): `PYTHON_VERSION`. Optional if used: `AGENT_MODEL`, `STRATEGIST_MODEL`, `RESEARCH_MODEL`, `STRATEGIST_FALLBACK_MODEL`, `STRATEGIST_MAX_CALL_CENTS`.
- **Vercel**: `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY`, `NEXT_PUBLIC_TRIGGER_API_URL`. Only if Google or Apple sign-in is on: `NEXT_PUBLIC_GOOGLE_SIGN_IN`, `NEXT_PUBLIC_APPLE_SIGN_IN` (value `1`).
- **Never** put `SUPABASE_SECRET_KEY` or any AI key on Vercel, and never start a Vercel name with `NEXT_PUBLIC_` unless it may be read by anyone.

### Undo it

- Render: the service, Settings, Delete Service. Billing stops.
- Vercel: the project, Settings, Delete Project.
- Supabase: remove the redirect entry from step 8.
- Nothing else changed: `main`, Jenkins and `terraform/` were never touched. If a key might have leaked, rotate it where it was made.

### Turn it off for a while

- Render: the service, Suspend. (Bills nothing while suspended; check the page.)
- Vercel: Settings, Git, Disconnect. The last build stays up; to take the page down too, Settings, Domains, remove the address.

## CORS and Vercel previews

The API allows an exact list in `CORS_ORIGINS`: never `*`, and not every `vercel.app` site (anyone can make one). Vercel gives every branch a new address, so:

- Give `v2` the one stable address (step 6) and list only that. Open the app there on your phone.
- Another branch's preview page loads but its API calls are refused. That is the safe default. To try one, add its exact address to `CORS_ORIGINS`.
- Later, if you want every preview of this project: it needs a change in `backend/main.py` (`allow_origin_regex`, matching only `^https://<project>-[a-z0-9-]+-<your-team-slug>\.vercel\.app$`). Your team name is part of the address, so as far as I know nobody else can make a site that matches. It needs your approval and a test first, so it is not done.

## Prove it on this computer

Needs `npm --prefix ai_investment_platform ci` once and the Python `.venv`. Add `BACKEND_DIR` only to test a backend in another folder.

    python scripts/preview.py --fake-auth

It builds the page, then serves the production build on `http://127.0.0.1:3100` and the API on `http://localhost:8100` (different addresses, `0.0.0.0`, no reload, one process). `--fake-auth` prints `FAKE_TOKEN=...`, a login made by a key that exists only while it runs; it needs no Supabase and the database stays unreachable on purpose, which is how the 500 is made. Then, from another terminal (use the token in place of `<token>`):

    curl -i -X OPTIONS http://localhost:8100/strategist/runs -H "Origin: http://127.0.0.1:3100" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: authorization,content-type"
    curl -i -X OPTIONS http://localhost:8100/strategist/runs -H "Origin: http://evil.example" -H "Access-Control-Request-Method: POST"
    curl -i -X OPTIONS http://localhost:8100/strategist/runs -H "Origin: http://127.0.0.1:3100" -H "Access-Control-Request-Method: POST" -H "Access-Control-Request-Headers: x-evil"
    curl -i "http://localhost:8100/tickers/search?q=ap" -H "Origin: http://127.0.0.1:3100"
    curl -i -X POST http://localhost:8100/prices/sync -H "Origin: http://127.0.0.1:3100" -H "Authorization: Bearer <token>"

What the code says should come back (read from `backend-engineer/M0-3`, not yet seen on a screen): 1) 200, `access-control-allow-origin: http://127.0.0.1:3100`, allowed methods `GET, POST, DELETE`, allowed headers `Authorization, Content-Type`, no `allow-credentials`. 2) 400 and no `access-control-allow-origin`. 3) 400 `Disallowed CORS headers`. 4) 401 with `access-control-allow-origin` set. 5) 500 with `access-control-allow-origin` set and the plain text `Something went wrong on our side. Please try again.` If any differs, that is a finding.

## Every problem hosting would hit

| # | Problem | File | Cause | Fix |
|---|---|---|---|---|
| 1 | Fixed `localhost` | `backend/main.py` (M0-3) `parse_cors_origins` | Empty `CORS_ORIGINS` means `http://localhost:3000`, so every online call is blocked | Set `CORS_ORIGINS` (step 7) |
| 1b | Fixed `localhost` | `ai_investment_platform/lib/api.ts:27` | An unset `NEXT_PUBLIC_TRIGGER_API_URL` becomes the text `undefined/...`; `README.md:90` still says it has a default | Set it (step 5); a page on `https` may not call an `http` API, so it must be `https://` |
| 2 | Build-time variables | `lib/api.ts`, `lib/supabase/*.ts`, `proxy.ts`, `app/login/page.tsx:12-13` | `NEXT_PUBLIC_*` are written into the page at build. Changing one needs a new Vercel deploy, and Preview needs its own copy | Set for Production and Preview (step 5); redeploy after any change |
| 3 | Windows-only code | `scripts/app.py` (`taskkill`), `jenkins/*.ps1`, `Jenkinsfile` | Local and CI only, not run on hosts. Nothing Windows-only found in `backend/` by search | None. But Linux file names are case-sensitive: a wrong capital in an `import` builds here and fails on Vercel. Fix on the first failed build |
| 4 | Packages on Linux | `backend/requirements.txt` | None found that is Windows-only. Every line is `>=` with no top limit, so each Render build installs whatever is newest, and a new release can break it | Pin: in a new Python 3.12 Linux venv run `pip install -r requirements.txt` then `pip freeze`, and keep that list as the build file. Not done: could not run pip here |
| 5 | Needs the process awake | `routes/strategist.py:101,137`, `main.py` `/generate` | Strategy builds and tests run as background tasks inside the web process, up to 240 s | Paid always-on plan (`render.yaml`). The free plan would kill them |
| 6 | Jobs lost on restart | `limits/quota.py:66` `sweep_running` | A restart or deploy ends running jobs; on start every `running` row is marked failed ("Server restarted") | Accepted. Every `v2` push cuts a build in progress: the user sees "run it again". Do not push while someone is building |
| 7 | More than one process | `limits/quota.py:67`, `market/cached.py:24` | The sweep assumes one process: a second one would fail the first one's jobs. The price cache is per process | `--workers 1` and `numInstances: 1` in `render.yaml`. Never scale out without a lease column (the code says so) |
| 8 | Files written to disk | none found in `backend/` or the page code (only tests write files) | Render's disk is wiped on restart; Vercel's is read-only. `yfinance` keeps its own small cache under the home folder | Nothing to do; if `yfinance` errors on a read-only folder, set its cache folder to `/tmp` |
| 9 | Yahoo blocking server addresses | `backend/market/yfinance_provider.py`, `main.py` `/tickers/search`, `ingestion/validate.py` | Yahoo often refuses or rate-limits cloud addresses. Search then returns an empty list (looks like "no match") and adding a position says "Unknown ticker" | Test it (step 11) before sharing. If blocked: the stored `prices_daily` table still serves repeat tests; for new tickers a paid source behind `PriceProvider` is needed. That is Hamza's call (cost) |
| 10 | Passkeys and email sign-in | `lib/passkey.ts`, `app/login/passkey/page.tsx` | A passkey belongs to one site address. Each preview address needs its own, and `localhost` ones do not move. Email sign-in uses a code, not a link, so it needs no address | Sign in only on the stable address (steps 6, 10). If passkeys name the site in the Supabase settings, set it to the same address. I did not find where; check |
| 11 | Supabase Site URL and redirects | `app/auth/confirm/route.ts` (Google and Apple return here) | The new address is not in Supabase's list, so the return is refused | Step 8: exact address, no wildcards. The Google and Apple consoles name Supabase's address, not ours, so they stay as they are |
| 12 | `.env` files | `backend/db/client.py:6` `load_dotenv()`, `.gitignore` `.env*` | Hosts have no `.env`: the call finds nothing and the real environment is used. A `.env` must never be uploaded | Type values in the dashboards only. `preview.py` uses placeholders if the page's Supabase names are unset |
| 13 | Secure headers | `ai_investment_platform/next.config.ts` has none; the API sends none | Browsers get no `nosniff`, framing or referrer rules | `ai_investment_platform/vercel.json` adds `X-Content-Type-Options`, `X-Frame-Options: DENY`, `Referrer-Policy`. **Not done:** a `Content-Security-Policy` (needs testing against Supabase and the charts) and HSTS (Vercel sets it on its own addresses only; add it when there is a custom domain) |
| 14 | Previews need a login | Vercel Deployment Protection (default on) | The phone is asked to sign in to Vercel | Fine for one person. Turn off per project only if someone else must open it |

## What was not done

No pinned `requirements`, no CSP, no `allow_origin_regex`, no tests run. `backend/.env.example` already gets `CORS_ORIGINS` from `backend-engineer/M0-3`, so it is not edited here (it would conflict).
