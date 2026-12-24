# M0-22: get the app ready to host, and find deploy problems now

Hamza wants the app online so he can open every change on his phone, and wants to find CORS and other deploy problems early. Prepare it. Do not deploy, create accounts, or put a key anywhere.

Plan: Vercel for `ai_investment_platform/`, Render's native Python service (no container) for `backend/`, both redeploying when `v2`-line branches are pushed. `main` and Jenkins stay as they are. Vercel previews give a new address per branch: say how CORS should treat them without allowing `*` or every `vercel.app` site.

1. **Config:** `render.yaml` (one always-on worker, health check `/health`, pinned Python version, Linux-safe dependencies, only names for keys with `sync: false`), and Vercel settings if the defaults are not enough. Keep it out of `terraform/` for now.
2. **Prove it on this computer:** `scripts/preview.py` runs the production build of the frontend and uvicorn without reload, bound like a host (`0.0.0.0`, `PORT` from the environment), with the page and the API on different addresses, for example `http://127.0.0.1:3100` against `http://localhost:8100`. Then test preflight requests with `curl`: allowed address, unknown address, `Authorization` header, a 401 and a 500 must all carry the right headers. Use branch `backend-engineer/M0-3`'s CORS code by reading it with `git show`: it merges before we deploy.
3. **List every problem hosting would hit**, each with file, cause and fix: fixed `localhost` addresses, variables needed at build time, Windows-only code, packages missing on Linux, work that needs the process to stay awake, jobs lost on a restart, more than one process, files written to disk, Yahoo blocking server addresses, passkeys and email sign-in on a new address, Supabase Site URL and redirect list, `.env` files, and secure headers.
4. **`docs/HOSTING.md`:** steps for Hamza, at most 12, in plain words, saying which key names go where and never any value. Include how to undo it and how to turn it off.

Answer under 200 words: what broke when you ran it, the real `curl` headers, and what must be fixed before going live.
