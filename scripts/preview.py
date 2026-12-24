"""Run the production build the way a host does, to find deploy problems before there is a host.

    python scripts/preview.py              # page http://127.0.0.1:3100, API http://localhost:8100
    python scripts/preview.py --fake-auth  # also prints a throwaway login token for CORS tests (no real Supabase)

Different addresses for page and API, so the browser applies CORS exactly as it will online.
No reload, bound to 0.0.0.0, ports from the environment. Ctrl+C to close.
Env: FRONTEND_PORT (3100), API_PORT (8100), BACKEND_DIR (backend: only to test another checkout's backend).
"""

import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path

from app import stop  # same folder: scripts/ is on sys.path when this file is run

ROOT = Path(__file__).resolve().parent.parent
FRONT_PORT = os.environ.get("FRONTEND_PORT", "3100")
API_PORT = os.environ.get("API_PORT", "8100")
PAGE = f"http://127.0.0.1:{FRONT_PORT}"
API = f"http://localhost:{API_PORT}"
FAKE_SUPABASE = "http://127.0.0.1:9"  # nothing listens here


def fake_auth(env: dict) -> str:
    """A throwaway signing key and a token it signed, so the real auth code runs with no Supabase.
    Nothing is kept: the key dies with this process."""
    import jwt
    from cryptography.hazmat.primitives.asymmetric import ec

    key = ec.generate_private_key(ec.SECP256R1())
    jwk = json.loads(jwt.algorithms.ECAlgorithm.to_jwk(key.public_key()))
    jwk |= {"kid": "preview", "alg": "ES256", "use": "sig"}
    jwks = Path(tempfile.mkdtemp()) / "jwks.json"
    jwks.write_text(json.dumps({"keys": [jwk]}))
    env |= {"SUPABASE_URL": FAKE_SUPABASE, "SUPABASE_JWKS_URL": jwks.as_uri(), "SUPABASE_SECRET_KEY": ""}
    claims = {"sub": str(uuid.uuid4()), "aud": "authenticated", "iss": f"{FAKE_SUPABASE}/auth/v1",
              "exp": int(time.time()) + 3600}
    return jwt.encode(claims, key, algorithm="ES256", headers={"kid": "preview"})


def main() -> None:
    npm = shutil.which("npm") or sys.exit("Node.js is not installed.")
    backend = ROOT / os.environ.get("BACKEND_DIR", "backend")
    api_env = {**os.environ, "CORS_ORIGINS": PAGE}  # exactly the page's address, as it will be set online
    token = fake_auth(api_env) if "--fake-auth" in sys.argv else None

    # NEXT_PUBLIC_* are written into the page when it is built, so they are set here, not at start.
    web = ROOT / "ai_investment_platform"
    build_env = {"NEXT_PUBLIC_SUPABASE_URL": FAKE_SUPABASE, "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY": "preview",
                 **os.environ, "NEXT_PUBLIC_TRIGGER_API_URL": API}  # placeholders only if the real ones are unset
    if subprocess.run([npm, "run", "build"], cwd=web, env=build_env).returncode:
        sys.exit("The production build failed. See the error above.")

    processes = [
        subprocess.Popen([sys.executable, "-m", "uvicorn", "main:app", "--host", "0.0.0.0", "--port", API_PORT],
                         cwd=backend, env=api_env),
        subprocess.Popen([npm, "run", "start", "--", "-H", "0.0.0.0", "-p", FRONT_PORT], cwd=web, env=build_env),
    ]
    print(f"\nPage {PAGE}   API {API}   CORS_ORIGINS={PAGE}")
    if token:
        print(f"FAKE_TOKEN={token}", flush=True)
    try:
        while all(process.poll() is None for process in processes):
            time.sleep(1)
        sys.exit("One half of the preview stopped. See the error above.")
    except KeyboardInterrupt:
        pass
    finally:
        for process in processes:
            stop(process)


if __name__ == "__main__":
    main()
