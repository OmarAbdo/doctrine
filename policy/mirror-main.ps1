# Pushes Gitea's main to GitHub's main, fast-forward only (decisions D23, #11). Omar runs it in his
# own terminal after merging on Gitea; in a Claude session the push-main rule refuses it.
#
#     powershell -ExecutionPolicy Bypass -File "D:\1 Software\Small tools\Doctrine\policy\mirror-main.ps1"
#
# It never force-pushes: when GitHub's main has a commit Gitea's lacks, it stops and says so.
param(
    [string]$Repository = (Get-Location).Path,
    [string]$Gitea = "gitea",
    [string]$GitHub = "origin"
)
$ErrorActionPreference = "Stop"

function Invoke-Git {
    $output = & git -C $Repository -c core.fsmonitor=false @args
    if ($LASTEXITCODE -ne 0) { throw "git $($args -join ' ') failed (exit code $LASTEXITCODE)" }
    return $output
}

Invoke-Git fetch -q $Gitea main
Invoke-Git fetch -q $GitHub main
$giteaMain = "$(Invoke-Git rev-parse "refs/remotes/$Gitea/main")".Trim()
$githubMain = "$(Invoke-Git rev-parse "refs/remotes/$GitHub/main")".Trim()
if ($giteaMain -eq $githubMain) {
    Write-Output "GitHub's main is already Gitea's main ($giteaMain)."
    exit 0
}
& git -C $Repository -c core.fsmonitor=false merge-base --is-ancestor $githubMain $giteaMain
if ($LASTEXITCODE -ne 0) {
    Write-Output "Not a fast-forward: GitHub's main ($githubMain) has commits Gitea's main lacks. Nothing was pushed."
    exit 1
}
Invoke-Git push -q $GitHub "refs/remotes/$Gitea/main:refs/heads/main"
Write-Output "GitHub's main is now $giteaMain, the same as Gitea's."
