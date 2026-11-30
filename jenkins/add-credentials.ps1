<#
Creates (or updates) Jenkins "Secret text" credentials from the project's env files:
  ai_investment_platform/.env.local  (frontend build)   and   backend/.env  (backend, for the Test stage)
Usage:
  .\jenkins\add-credentials.ps1 -User admin -ApiToken <token> [-JenkinsUrl http://localhost:8080]
Get an API token: Jenkins -> your user (top right) -> Security -> Add new Token.
To add more credentials later, extend the maps below.
#>
param(
  [Parameter(Mandatory)] [string]$User,
  [Parameter(Mandatory)] [string]$ApiToken,
  [string]$JenkinsUrl = "http://localhost:8080"
)
$ErrorActionPreference = "Stop"

# Per env file: env var name in the file  ->  Jenkins credential ID (referenced by the Jenkinsfile).
# SUPABASE_URL is not listed: it's the same value as NEXT_PUBLIC_SUPABASE_URL, so the Jenkinsfile reuses 'supabase-url'.
$sources = @(
  @{ File = Join-Path $PSScriptRoot "..\ai_investment_platform\.env.local"; Map = [ordered]@{
      "NEXT_PUBLIC_SUPABASE_URL"             = "supabase-url"
      "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY" = "supabase-publishable-key"
      "NEXT_PUBLIC_TRIGGER_API_URL"          = "trigger-api-url"
  } },
  @{ File = Join-Path $PSScriptRoot "..\backend\.env"; Map = [ordered]@{
      "SUPABASE_SECRET_KEY"   = "supabase-secret-key"
      "GEMINI_API_KEY"        = "gemini-api-key"
      "FRED_API_KEY"          = "fred-api-key"
      "FINNHUB_API_KEY"       = "finnhub-api-key"
      "ALPHA_VANTAGE_API_KEY" = "alpha-vantage-api-key"
      "SEC_EDGAR_USER_AGENT"  = "sec-edgar-user-agent"
  } }
)

# Parse KEY=VALUE lines (ignores comments/blank lines, strips surrounding quotes) -> credential ID => secret
$secrets = [ordered]@{}
foreach ($src in $sources) {
  if (-not (Test-Path $src.File)) { throw "Env file not found: $($src.File)" }
  $envVars = @{}
  foreach ($line in Get-Content $src.File) {
    if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
      $envVars[$Matches[1]] = $Matches[2].Trim('"', "'")
    }
  }
  $missing = @($src.Map.Keys | Where-Object { -not $envVars[$_] })
  if ($missing.Count) { throw "Missing in $($src.File): $($missing -join ', ')" }
  foreach ($name in $src.Map.Keys) { $secrets[$src.Map[$name]] = @{ Name = $name; Value = $envVars[$name] } }
}

$auth = @{ Authorization = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("${User}:${ApiToken}")) }
$hdr  = @{ "Content-Type" = "application/xml" } + $auth

# CSRF crumb (needed unless an API token session is exempt; harmless if absent)
$web = @{ UseBasicParsing = $true }
try {
  $c = Invoke-RestMethod "$JenkinsUrl/crumbIssuer/api/json" -Headers $auth -SessionVariable s
  $hdr[$c.crumbRequestField] = $c.crumb
  $web.WebSession = $s
} catch { }

$store = "$JenkinsUrl/credentials/store/system/domain/_"

foreach ($id in $secrets.Keys) {
  $name   = $secrets[$id].Name
  $secret = [Security.SecurityElement]::Escape($secrets[$id].Value)
  $xml = @"
<org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl>
  <scope>GLOBAL</scope>
  <id>$id</id>
  <description>$name</description>
  <secret>$secret</secret>
</org.jenkinsci.plugins.plaincredentials.impl.StringCredentialsImpl>
"@

  $exists = $true
  try { Invoke-WebRequest "$store/credential/$id/api/json" -Headers $auth @web | Out-Null }
  catch { $exists = $false }

  if ($exists) { $uri = "$store/credential/$id/config.xml"; "Updating '$id'..." }
  else         { $uri = "$store/createCredentials";         "Creating '$id'..." }

  Invoke-WebRequest $uri -Method Post -Headers $hdr -Body $xml @web | Out-Null
}
"Done: $JenkinsUrl/manage/credentials/"
