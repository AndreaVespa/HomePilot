$ErrorActionPreference = 'Stop'
$source = $PSScriptRoot
$target = Join-Path ([Environment]::GetFolderPath('MyDocuments')) 'HomePilot'
Write-Host "Cartella stabile: $target"
if (-not (Get-Command git -ErrorAction SilentlyContinue)) {
    if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "Git e WinGet assenti." }
    winget install --id Git.Git --exact --source winget --accept-package-agreements --accept-source-agreements
    if ($LASTEXITCODE -ne 0) { throw "Installazione Git non completata." }
    $gitPath = Join-Path $env:ProgramFiles 'Git\cmd\git.exe'
    if (Test-Path $gitPath) { $env:Path = (Split-Path $gitPath) + ';' + $env:Path }
    if (-not (Get-Command git -ErrorAction SilentlyContinue)) { throw "Riapri lo script dopo l'installazione di Git." }
}
if ($source.TrimEnd('\') -ne $target.TrimEnd('\')) {
    if (-not (Test-Path $target)) {
        New-Item -ItemType Directory -Path $target | Out-Null
        robocopy $source $target /E /XD .venv __pycache__ snapshots /XF *.plist *.local.json /NJH /NJS /NP
        if ($LASTEXITCODE -ge 8) { throw "Copia della cartella non riuscita." }
    } elseif (Test-Path (Join-Path $target '.git')) {
        $dirty = git -C $target status --porcelain
        if ($LASTEXITCODE -ne 0 -or $dirty) { throw "La cartella permanente contiene modifiche. Non sovrascrivo il lavoro esistente." }
        git -C $target fetch $source main
        if ($LASTEXITCODE -ne 0) { throw "Impossibile importare la versione." }
        git -C $target merge --ff-only FETCH_HEAD
        if ($LASTEXITCODE -ne 0) { throw "Le cronologie divergono. Nessun aggiornamento forzato." }
    } else {
        throw "La cartella Documenti\HomePilot esiste ma non e' un repository. Non sovrascrivo i tuoi file."
    }
}
Set-Location $target
& cmd.exe /c Prepare-Environment.cmd
if ($LASTEXITCODE -ne 0) { throw "Preparazione ambiente non riuscita." }
# A start shortcut always points to the permanent folder.
$desktop = [Environment]::GetFolderPath('Desktop')
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut((Join-Path $desktop 'HomePilot.lnk'))
$shortcut.TargetPath = Join-Path $target 'Start-HomePilot.cmd'
$shortcut.WorkingDirectory = $target
$shortcut.Save()
Write-Host "HomePilot e' configurato in $target. Collegamento creato sul Desktop."
Write-Host "Per consentire gli aggiornamenti via GitHub, esegui Collega-GitHub.cmd dalla nuova cartella."
Start-Process explorer.exe -ArgumentList ('"' + $target + '"')
