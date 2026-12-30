# Optional: run on a computer with gh authenticated to your GitHub account.
# Creates a new private repo only; never pushes to an existing remote.
$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Install GitHub CLI from https://cli.github.com/." }
gh auth status
if ($LASTEXITCODE -ne 0) { throw "Authenticate first: gh auth login" }
if (-not (Test-Path .git)) {
    git init -b main
    if ($LASTEXITCODE -ne 0) { throw "Git init failed." }
    git add .
    git commit -m "Initial HomePilot v0.1"
    if ($LASTEXITCODE -ne 0) { throw "Git commit failed. Configure your Git identity." }
}
if (git remote) { throw "A remote already exists. Review it manually." }
gh repo create HomePilot --private --source=. --remote=origin --push
if ($LASTEXITCODE -ne 0) { throw "Repository creation or push failed. Check output before retrying." }
