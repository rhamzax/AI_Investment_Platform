<#
NOT USED since M0-13 (the Run Container stage is gone). Delete this file.
Writes ansible/backend.env from the Jenkins credential env vars, so the Run
Container stage can copy it to the server (docker run --env-file). LF line
endings: docker would otherwise keep a trailing \r on every value.
The Jenkinsfile deletes the file again when the stage ends.
#>
$ErrorActionPreference = "Stop"
$names = "SUPABASE_URL", "SUPABASE_SECRET_KEY", "GEMINI_API_KEY", "FRED_API_KEY",
         "FINNHUB_API_KEY", "ALPHA_VANTAGE_API_KEY", "SEC_EDGAR_USER_AGENT"
$lines = foreach ($n in $names) {
  $v = [Environment]::GetEnvironmentVariable($n)
  if (-not $v) { throw "$n is not set" }
  "$n=$v"
}
[IO.File]::WriteAllText((Join-Path $PSScriptRoot "..\ansible\backend.env"), (($lines -join "`n") + "`n"))
Write-Host "Wrote ansible/backend.env ($($names.Count) variables)"
