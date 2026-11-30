<#
Creates (or updates) the Jenkins job from jenkins/job-config.xml.
Usage:
  .\jenkins\setup-job.ps1 -User admin -ApiToken <token> [-JenkinsUrl http://localhost:8080] [-JobName ai-investment-platform]
Get an API token: Jenkins -> your user (top right) -> Security -> Add new Token.
#>
param(
  [Parameter(Mandatory)] [string]$User,
  [Parameter(Mandatory)] [string]$ApiToken,
  [string]$JenkinsUrl = "http://localhost:8080",
  [string]$JobName = "ai-investment-platform"
)
$ErrorActionPreference = "Stop"
$xml  = Get-Content (Join-Path $PSScriptRoot "job-config.xml") -Raw
$auth = @{ Authorization = "Basic " + [Convert]::ToBase64String([Text.Encoding]::ASCII.GetBytes("${User}:${ApiToken}")) }
$hdr  = @{ "Content-Type" = "application/xml" } + $auth

# CSRF crumb (needed unless an API token session is exempt; harmless if absent)
try {
  $c = Invoke-RestMethod "$JenkinsUrl/crumbIssuer/api/json" -Headers $auth -SessionVariable s
  $hdr[$c.crumbRequestField] = $c.crumb
} catch { $s = $null }

$exists = $true
try { Invoke-WebRequest "$JenkinsUrl/job/$JobName/api/json" -Headers $auth -WebSession $s -UseBasicParsing | Out-Null }
catch { $exists = $false }

if ($exists) { $uri = "$JenkinsUrl/job/$JobName/config.xml"; "Updating job '$JobName'..." }
else         { $uri = "$JenkinsUrl/createItem?name=$JobName"; "Creating job '$JobName'..." }

Invoke-WebRequest $uri -Method Post -Headers $hdr -Body $xml -WebSession $s -UseBasicParsing | Out-Null
"Done: $JenkinsUrl/job/$JobName/"
