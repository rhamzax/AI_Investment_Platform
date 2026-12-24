#!/bin/bash
# Runs once as root on first boot (Lightsail user data adds REPO_URL and BRANCH above this).
# Safe to run again. Holds NO secrets: keys are typed later with `sudo agentum-set-secrets`.
set -euo pipefail
exec >>/var/log/agentum-install.log 2>&1

export DEBIAN_FRONTEND=noninteractive
apt-get update
apt-get install -y git nginx python3-venv curl

id agentum >/dev/null 2>&1 || useradd --system --home-dir /var/lib/agentum --shell /usr/sbin/nologin agentum
install -d -m 0755 /opt/agentum/releases /var/lib/agentum-deploy
install -d -m 0750 -o root -g agentum /etc/agentum
install -d -m 0750 -o agentum -g agentum /var/lib/agentum

if [ -n "${REPO_URL:-}" ]; then
  printf 'REPO_URL=%s\nBRANCH=%s\n' "$REPO_URL" "$BRANCH" >/etc/agentum/deploy.conf
fi
touch /etc/agentum/backend.env /etc/agentum/deploy.env
chown root:agentum /etc/agentum/backend.env && chmod 0640 /etc/agentum/backend.env
chmod 0600 /etc/agentum/deploy.env
[ -d /opt/agentum/repo/.git ] || git init -q /opt/agentum/repo

# --- nginx: only requests carrying the CloudFront gate value get through -----------------
rm -f /etc/nginx/sites-enabled/default
# Until set-secrets runs, no value matches, so everything is refused.
[ -f /etc/nginx/conf.d/agentum-gate.conf ] || cat >/etc/nginx/conf.d/agentum-gate.conf <<'EOF'
map $http_x_origin_verify $agentum_ok { default 0; }
EOF
chmod 0640 /etc/nginx/conf.d/agentum-gate.conf
cat >/etc/nginx/conf.d/agentum-site.conf <<'EOF'
server_tokens off;
server {
  listen 80 default_server;
  server_name _;
  client_max_body_size 1m;
  if ($agentum_ok = 0) { return 403; }
  location / {
    proxy_pass http://127.0.0.1:8000;
    proxy_http_version 1.1;
    proxy_set_header Host $host;
    proxy_set_header X-Forwarded-Proto https;
    proxy_read_timeout 70s;
  }
}
EOF
nginx -t
systemctl enable --now nginx
systemctl reload nginx

# --- the API: one process, own user, only /var/lib/agentum writable ------------------------
cat >/etc/systemd/system/agentum-api.service <<'EOF'
[Unit]
Description=Agentum API (one process: backend/limits/quota.py assumes it)
After=network-online.target
Wants=network-online.target

[Service]
User=agentum
Group=agentum
WorkingDirectory=/opt/agentum/current/backend
EnvironmentFile=/etc/agentum/backend.env
Environment=HOME=/var/lib/agentum XDG_CACHE_HOME=/var/lib/agentum/cache PYTHONDONTWRITEBYTECODE=1
ExecStart=/opt/agentum/current/venv/bin/uvicorn main:app --host 127.0.0.1 --port 8000 --workers 1
Restart=always
RestartSec=3
MemoryMax=700M
NoNewPrivileges=true
ProtectSystem=strict
ReadWritePaths=/var/lib/agentum
ProtectHome=true
PrivateTmp=true
PrivateDevices=true
ProtectKernelTunables=true
ProtectKernelModules=true
ProtectControlGroups=true
RestrictAddressFamilies=AF_INET AF_INET6 AF_UNIX
CapabilityBoundingSet=
LockPersonality=true

[Install]
WantedBy=multi-user.target
EOF

# --- self-update: the server pulls the branch; nothing connects in -----------------------
cat >/usr/local/sbin/agentum-update <<'EOF'
#!/bin/bash
# Build the newest commit of the branch next to the running one, switch, check /health,
# and go back to the last good release if it fails. A failed commit is not retried.
set -uo pipefail
exec 9>/run/agentum-update.lock; flock -n 9 || exit 0
. /etc/agentum/deploy.conf
G=/opt/agentum/repo; R=/opt/agentum/releases; BAD=/var/lib/agentum-deploy/bad
tok=$(grep -m1 '^GIT_TOKEN=' /etc/agentum/deploy.env | cut -d= -f2- || true)
if [ -n "$tok" ]; then   # via environment, so it never shows in a process list
  export GIT_CONFIG_COUNT=1 GIT_CONFIG_KEY_0=http.extraHeader
  GIT_CONFIG_VALUE_0="Authorization: Basic $(printf 'x-access-token:%s' "$tok" | base64 -w0)"
  export GIT_CONFIG_VALUE_0
fi
git -C $G fetch -q "$REPO_URL" "$BRANCH" || { echo "fetch failed"; exit 1; }
new=$(git -C $G rev-parse FETCH_HEAD)
prev=$(readlink -f /opt/agentum/current || true)
[ "$prev" = "$R/$new" ] && exit 0
[ "$new" = "$(cat $BAD 2>/dev/null || true)" ] && exit 0
rel=$R/$new
fail() { echo "$new" >$BAD; echo "deploy of $new failed: $1"; exit 1; }
if [ ! -f $rel/.ok ]; then
  rm -rf $rel; mkdir -p $rel
  git -C $G archive "$new" backend | tar -x -C $rel || fail "archive"
  python3 -m venv $rel/venv || fail "venv"
  $rel/venv/bin/pip install --no-cache-dir -r $rel/backend/requirements.txt || { rm -rf $rel; fail "pip"; }
  touch $rel/.ok
fi
ln -sfn $rel /opt/agentum/current.new && mv -T /opt/agentum/current.new /opt/agentum/current
systemctl restart agentum-api
for i in $(seq 30); do
  curl -fsS -m 3 http://127.0.0.1:8000/health >/dev/null && { echo "now running $new"; ok=1; break; }
  sleep 2
done
if [ -z "${ok:-}" ]; then
  echo "$new" >$BAD
  if [ -n "$prev" ] && [ -f "$prev/.ok" ]; then
    ln -sfn "$prev" /opt/agentum/current.new && mv -T /opt/agentum/current.new /opt/agentum/current
    systemctl restart agentum-api
    echo "$new failed /health; back on $prev"
  else
    echo "$new failed /health and there is no earlier release"
  fi
  exit 1
fi
ls -1dt $R/* | tail -n +4 | xargs -r rm -rf   # keep the newest 3
EOF
chmod 0755 /usr/local/sbin/agentum-update

cat >/etc/systemd/system/agentum-update.service <<'EOF'
[Unit]
Description=Update the Agentum API to the newest commit of the hosted branch

[Service]
Type=oneshot
ExecStart=/usr/local/sbin/agentum-update
EOF
cat >/etc/systemd/system/agentum-update.timer <<'EOF'
[Unit]
Description=Check for a new Agentum API version every 2 minutes

[Timer]
OnBootSec=30s
OnUnitActiveSec=2min

[Install]
WantedBy=timers.target
EOF

# --- the one place secrets are typed: hidden input, never echoed, never logged ------------
cat >/usr/local/sbin/agentum-set-secrets <<'EOF'
#!/bin/bash
# Type each value (hidden). Press Enter to keep the current one. Needs root.
set -euo pipefail
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
umask 077
F=/etc/agentum/backend.env
names="SUPABASE_URL SUPABASE_SECRET_KEY SUPABASE_PUBLISHABLE_KEY SUPABASE_JWKS_URL GEMINI_API_KEY ANTHROPIC_API_KEY FRED_API_KEY FINNHUB_API_KEY ALPHA_VANTAGE_API_KEY SEC_EDGAR_USER_AGENT CORS_ORIGINS AGENT_MODEL STRATEGIST_MODEL RESEARCH_MODEL STRATEGIST_FALLBACK_MODEL STRATEGIST_MAX_CALL_CENTS"
for n in $names; do
  read -rsp "$n (Enter to keep): " v; echo
  [ -z "$v" ] && continue
  case "$v" in *$'\n'*|*\'*|*\"*) echo "no quotes or line breaks in $n"; exit 1;; esac
  { grep -v "^$n=" $F || true; echo "$n=$v"; } >$F.new && mv $F.new $F
done
chown root:agentum $F; chmod 0640 $F
read -rsp "ORIGIN_GATE from 'terraform output -raw origin_gate' (Enter to keep): " g; echo
if [ -n "$g" ]; then
  [[ $g =~ ^[A-Za-z0-9]{32,}$ ]] || { echo "gate value looks wrong"; exit 1; }
  printf 'map $http_x_origin_verify $agentum_ok { default 0; "%s" 1; }\n' "$g" >/etc/nginx/conf.d/agentum-gate.conf
  chmod 0640 /etc/nginx/conf.d/agentum-gate.conf
  nginx -t && systemctl reload nginx
fi
read -rsp "GIT_TOKEN, read-only, only if the repo is private (Enter to keep): " t; echo
if [ -n "$t" ]; then printf 'GIT_TOKEN=%s\n' "$t" >/etc/agentum/deploy.env; chmod 0600 /etc/agentum/deploy.env; fi
rm -f /var/lib/agentum-deploy/bad
systemctl restart agentum-api 2>/dev/null || true
/usr/local/sbin/agentum-update || true
echo "done. Check:  curl -s http://127.0.0.1:8000/health"
EOF
chmod 0750 /usr/local/sbin/agentum-set-secrets

systemctl daemon-reload
systemctl enable agentum-api
systemctl enable --now agentum-update.timer
