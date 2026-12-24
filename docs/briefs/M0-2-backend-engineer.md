# M0-2 Backend test setup

Goal: `cd backend && pytest` runs with one command and passes, with no network, no .env file and no API keys.

Files you may change:
- backend/tests/ (new)
- backend/requirements-dev.txt (new): includes requirements.txt with `-r`, plus pytest, and httpx if FastAPI's TestClient needs it
- backend/pytest.ini (new), only if it is needed for imports to work or to stop collection of backend/venv
- backend/README.md: a short "Tests" section with the command

Do not change backend/main.py. Another role is editing it.

Tests:
- GET /health returns 200 and {"status": "ok"}
- An unknown route returns 404

Add a guard in backend/tests/conftest.py that applies to every test: any attempt to open a non-loopback network connection fails with a clear message, so later tests cannot reach Supabase, Yahoo or a model by accident. On Windows, asyncio itself uses a loopback socket pair, so loopback must keep working. Add one test proving the guard blocks an outside address. Keep it small and use only the standard library and pytest.

pytest is on your PATH and already installed. Run it from the backend folder with `python -m pytest backend` or `pytest backend` if you cannot change folder, and check that both the repo root and the backend folder work.

Reply with the files changed and the real test output.
