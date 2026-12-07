# Puts a new doctrine project on GitHub the way D25 needs it: a copy that only receives releases,
# pushed as Omar. The work, the pull requests and the gates live on Gitea. Run by Omar, once, in
# the project's folder after `doctrine init`, with gh logged in as the owner. (Claude's gh calls
# on repository settings are refused on purpose, so this is the one step that is Omar's.)
#
#     powershell -ExecutionPolicy Bypass -File "D:\1 Software\Small tools\Doctrine\policy\new-project-github.ps1" -Name hunter
#
# It commits the template if nothing is committed yet, creates the public repository as the
# remote `github` and pushes main to it, turns GitHub Actions off, and protects main against
# force pushes and deletion only. Running it again changes nothing.
param(
    [Parameter(Mandatory = $true)][string]$Name,
    [string]$Owner = "OmarAbdo"
)
$ErrorActionPreference = "Stop"
$Repository = "$Owner/$Name"

function Invoke-Program([string]$Program, [string[]]$Arguments) {
    & $Program @Arguments
    if ($LASTEXITCODE -ne 0) { throw "$Program $($Arguments -join ' ') failed (exit code $LASTEXITCODE)." }
}

function Invoke-Git([string[]]$Arguments) {
    Invoke-Program "git" (@("-c", "core.fsmonitor=false") + $Arguments)
}

function Publish-Main {
    & git -c core.fsmonitor=false rev-parse --verify -q HEAD | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Invoke-Git @("add", "-A")
        Invoke-Git @("commit", "-q", "-m", "Start from the doctrine template")
    }
    & gh repo view $Repository --json name | Out-Null
    if ($LASTEXITCODE -ne 0) {
        Invoke-Program "gh" @("repo", "create", $Repository, "--public", "--source", ".", "--remote", "github")
    }
    # No upstream is set: main follows Gitea's main, GitHub only receives it.
    Invoke-Git @("push", "github", "main")
}

function Disable-Actions {
    # The doctrine workflows run on Gitea's runner. On GitHub they would only fail.
    Invoke-Program "gh" @("api", "-X", "PUT", "repos/$Repository/actions/permissions", "-F", "enabled=false")
}

function Protect-Main {
    # A release push from Omar gets through; nothing rewrites or deletes main.
    $protection = @'
{
  "required_status_checks": null,
  "enforce_admins": true,
  "required_pull_request_reviews": null,
  "restrictions": null,
  "required_linear_history": false,
  "allow_force_pushes": false,
  "allow_deletions": false
}
'@
    $file = Join-Path $env:TEMP "doctrine-protection-$Name.json"
    Set-Content -Path $file -Value $protection -Encoding ascii
    try {
        Invoke-Program "gh" @("api", "-X", "PUT", "repos/$Repository/branches/main/protection", "--input", $file)
    } finally {
        Remove-Item $file -Force
    }
}

Publish-Main
Disable-Actions
Protect-Main
Write-Output "https://github.com/$Repository has main, Actions off, no force pushes or deletion."
