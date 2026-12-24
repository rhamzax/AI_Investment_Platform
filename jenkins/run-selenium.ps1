<#
Runs the Selenium suite against freshly started servers (the Jenkins "Test" stage).

  1. Creates a Python venv (.ci-venv) with the backend + test dependencies, then runs the
     backend unit tests (pytest in backend\). If they fail, the script stops here.
  2. Starts the FastAPI backend on :8000 and the built Next.js frontend on :3000.
  3. Waits until both respond, then runs pytest with headless Chrome.
  4. Always stops both servers. Server output is written to logs\.

Prerequisites: `npm run build` already ran in ai_investment_platform\, and the backend's
env vars are set (Jenkins injects them; locally backend\.env is loaded instead).
Set $env:PYTHON to a python.exe path if `python` isn't on PATH (e.g. Jenkins service).

Run locally from the repo root:  powershell -ExecutionPolicy Bypass -File jenkins\run-selenium.ps1
  -Tests <path>   run only these tests, e.g. -Tests testing_scripts\test_1.py (default: all)
  -ShowBrowser    open a visible Chrome window instead of headless (local runs only)
#>
param(
  [string]$Tests = "testing_scripts",
  [switch]$ShowBrowser
)
# "Continue", not "Stop": in Windows PowerShell 5.1, native tools writing to stderr (pip warnings)
# would otherwise abort the script. Failures are checked explicitly via $LASTEXITCODE.
$ErrorActionPreference = "Continue"
$root = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
Set-Location $root
$logs = Join-Path $root "logs"
New-Item -ItemType Directory -Force $logs | Out-Null

function Wait-Http([string]$url, $proc, [int]$seconds) {
  $deadline = (Get-Date).AddSeconds($seconds)
  while ((Get-Date) -lt $deadline) {
    if ($proc.HasExited) { throw "Server for $url exited early. See logs\." }
    try { Invoke-WebRequest $url -UseBasicParsing -TimeoutSec 5 | Out-Null; return }
    catch { if ($_.Exception.Response) { return } }   # any HTTP status means the server is up
    Start-Sleep -Seconds 2
  }
  throw "Timed out after ${seconds}s waiting for $url"
}

$backend = $null; $frontend = $null; $exitCode = 1
try {
  # 1. Python environment (venv is reused between builds; pip skips what's installed)
  $venvPy = Join-Path $root ".ci-venv\Scripts\python.exe"
  if (-not (Test-Path $venvPy)) {
    # Find Python: $env:PYTHON, then PATH, then standard install folders. The Jenkins service
    # (LocalSystem) doesn't see per-user installs on PATH, hence the folder search.
    $python = $env:PYTHON
    if (-not $python -and (Get-Command python -ErrorAction SilentlyContinue)) { $python = "python" }
    if (-not $python) {
      $python = @(Get-ChildItem "C:\Users\*\AppData\Local\Programs\Python\Python3*\python.exe",
                                "C:\Program Files\Python3*\python.exe" -ErrorAction SilentlyContinue |
                  Sort-Object FullName -Descending | Select-Object -First 1 -ExpandProperty FullName)[0]
    }
    if (-not $python) { throw "Python not found. Install it, or set a PYTHON env var to python.exe's full path." }
    Write-Host "Creating venv with $python ..."
    & $python -m venv .ci-venv
    if ($LASTEXITCODE) { throw "Could not create venv. Is Python installed? Set PYTHON to python.exe's full path." }
  }
  & $venvPy -m pip install --quiet --disable-pip-version-check -r backend\requirements.txt -r testing_scripts\requirements.txt
  if ($LASTEXITCODE) { throw "pip install failed" }

  # 1b. Backend unit tests first, with the real keys removed from the environment (they must not need
  # them). They are put back afterwards, even if the tests fail. A failure throws, so Selenium never starts.
  & $venvPy -m pip install --quiet --disable-pip-version-check -r backend\requirements-dev.txt
  if ($LASTEXITCODE) { throw "pip install of backend\requirements-dev.txt failed" }
  $keyNames = "SUPABASE_URL", "SUPABASE_SECRET_KEY", "GEMINI_API_KEY", "FRED_API_KEY",
              "FINNHUB_API_KEY", "ALPHA_VANTAGE_API_KEY", "SEC_EDGAR_USER_AGENT"
  $savedKeys = @{}
  foreach ($n in $keyNames) { $savedKeys[$n] = [Environment]::GetEnvironmentVariable($n, "Process") }
  Push-Location (Join-Path $root "backend")
  try {
    foreach ($n in $keyNames) { [Environment]::SetEnvironmentVariable($n, $null, "Process") }
    & $venvPy -m pytest -v; $unitExit = $LASTEXITCODE
  } finally {
    Pop-Location
    foreach ($n in $keyNames) { [Environment]::SetEnvironmentVariable($n, $savedKeys[$n], "Process") }
  }
  if ($unitExit) { throw "Backend unit tests failed (pytest exit code $unitExit)" }

  # 2. Start servers (refuse if something else, e.g. your dev servers, already holds the ports)
  foreach ($port in 3000, 8000) {
    if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
      throw "Port $port is already in use. Stop whatever is running on it and re-run."
    }
  }
  Write-Host "Starting backend (:8000) and frontend (:3000) ..."
  $backend = Start-Process $venvPy -ArgumentList "-m", "uvicorn", "main:app", "--port", "8000" `
    -WorkingDirectory (Join-Path $root "backend") -NoNewWindow -PassThru `
    -RedirectStandardOutput "$logs\backend.out.log" -RedirectStandardError "$logs\backend.err.log"
  $frontend = Start-Process "cmd.exe" -ArgumentList "/c", "npm start" `
    -WorkingDirectory (Join-Path $root "ai_investment_platform") -NoNewWindow -PassThru `
    -RedirectStandardOutput "$logs\frontend.out.log" -RedirectStandardError "$logs\frontend.err.log"

  Wait-Http "http://127.0.0.1:8000/health" $backend 90
  Wait-Http "http://localhost:3000/" $frontend 90
  Write-Host "Both servers are up."

  # 3. Run the tests (headless: the Jenkins service has no desktop to open a window on)
  if ($ShowBrowser) { $env:HEADLESS = $null } else { $env:HEADLESS = "1" }
  & $venvPy -m pytest $Tests -v
  $exitCode = $LASTEXITCODE
}
catch {
  Write-Host "ERROR: $_"
  $exitCode = 1
}
finally {
  # 4. Stop servers, including child processes (npm -> node)
  foreach ($p in $backend, $frontend) {
    if ($p -and -not $p.HasExited) { taskkill /T /F /PID $p.Id *> $null }
  }
  Write-Host "Servers stopped."
}
exit $exitCode
