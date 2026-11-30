<#
Creates (or updates) Jenkins "Secret text" credentials from ai_investment_platform/.env.local.
Usage:
  .\jenkins\add-credentials.ps1 -User admin -ApiToken <token> [-JenkinsUrl http://localhost:8080] [-EnvFile <path>]
Get an API token: Jenkins -> your user (top right) -> Security -> Add new Token.
To add more credentials later, extend $map below.
#>
param(
  [Parameter(Mandatory)] [string]$User,
  [Parameter(Mandatory)] [string]$ApiToken,
  [string]$JenkinsUrl = "http://localhost:8080",
  [string]$EnvFile
)
$ErrorActionPreference = "Stop"
# Resolved here, not in param(): Windows PowerShell 5.1 leaves $PSScriptRoot empty in param defaults
if (-not $EnvFile) { $EnvFile = Join-Path $PSScriptRoot "..\ai_investment_platform\.env.local" }

# Env var name in the .env file  ->  Jenkins credential ID (referenced by the Jenkinsfile)
$map = [ordered]@{
  "NEXT_PUBLIC_SUPABASE_URL"             = "supabase-url"
  "NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY" = "supabase-publishable-key"
  "NEXT_PUBLIC_TRIGGER_API_URL"          = "trigger-api-url"
}

# Parse KEY=VALUE lines (ignores comments/blank lines, strips surrounding quotes)
if (-not (Test-Path $EnvFile)) { throw "Env file not found: $EnvFile" }
$envVars = @{}
foreach ($line in Get-Content $EnvFile) {
  if ($line -match '^\s*([A-Za-z_][A-Za-z0-9_]*)\s*=\s*(.*?)\s*$') {
    $envVars[$Matches[1]] = $Matches[2].Trim('"', "'")
  }
}
$missing = @($map.Keys | Where-Object { -not $envVars[$_] })
if ($missing.Count) { throw "Missing in ${EnvFile}: $($missing -join ', ')" }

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

foreach ($name in $map.Keys) {
  $id     = $map[$name]
  $secret = [Security.SecurityElement]::Escape($envVars[$name])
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
