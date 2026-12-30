$ErrorActionPreference='Stop'
Set-Location $PSScriptRoot
if (-not (Test-Path '.git')) { throw "Esegui Install-Permanent.cmd prima." }
if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Git non disponibile. Riapri Install-Permanent.cmd." }
if (-not (Get-Command gh -ErrorAction SilentlyContinue)) {
    winget install --id GitHub.cli --exact --source winget --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Installazione GitHub CLI non completata." }
    $ghPath=Join-Path $env:ProgramFiles 'GitHub CLI\gh.exe'
    if (Test-Path $ghPath) { $env:Path=(Split-Path $ghPath)+';'+$env:Path }
    if (-not (Get-Command gh -ErrorAction SilentlyContinue)) { throw "Riapri Collega-GitHub.cmd dopo l'installazione." }
}
gh auth status --hostname github.com
if ($LASTEXITCODE -ne 0) {
    gh auth login --hostname github.com --web --git-protocol https
    if ($LASTEXITCODE -ne 0) { throw "Autenticazione GitHub annullata." }
}
$login=gh api user --jq .login
if ($LASTEXITCODE -ne 0) { throw "Impossibile verificare l'account." }
if ($login -ine 'AndreaVespa') { throw "Account GitHub diverso da AndreaVespa. Verifica prima di pubblicare." }
$remotes=git remote
if ($LASTEXITCODE -ne 0) { throw 'Impossibile leggere i remote.' }
if ($remotes -contains 'origin') {
    $origin=git remote get-url origin
    if ($origin -notmatch '^https://github\.com/AndreaVespa/HomePilot(?:\.git)?$') { throw "Remote esistente diverso da HomePilot." }
    $private=gh repo view "$login/HomePilot" --json isPrivate --jq .isPrivate
    if ($LASTEXITCODE -ne 0) { throw "Impossibile verificare il repository remoto." }
    if ($private -ne 'true') { throw "Il repository esistente non risulta privato." }
    Write-Host "Repository gia collegato: https://github.com/$login/HomePilot"
    exit 0
}
if (git status --porcelain) { throw "Repository locale modificato. Controlla i file prima della pubblicazione." }
Write-Host "Creo https://github.com/$login/HomePilot come repository PRIVATO."
gh auth setup-git --hostname github.com
if ($LASTEXITCODE -ne 0) { throw "Configurazione autenticazione Git non riuscita." }
gh repo create "$login/HomePilot" --private --source=. --remote=origin --push
if ($LASTEXITCODE -ne 0) { throw "Creazione o push non riusciti. Non sovrascrivo un repository preesistente." }
Write-Host "Repository privato creato. Da ora gli aggiornamenti arriveranno tramite Aggiorna-HomePilot.cmd."
