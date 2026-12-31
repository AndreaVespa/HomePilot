# Per-user source installer, no admin or Git required.
$ErrorActionPreference = 'Stop'
$root = Join-Path $env:LOCALAPPDATA 'HomePilot'
$version = '1.0.0-rc.1'
$target = Join-Path $root "releases\$version"
$source = $PSScriptRoot
if (-not (Get-Command py -ErrorAction SilentlyContinue) -and -not (Test-Path (Join-Path $root 'venv\Scripts\python.exe'))) {
    throw 'Install Python 3.12 with the Python Launcher before installing HomePilot.'
}
if (-not (Test-Path (Join-Path $source 'homepilot\__main__.py'))) { throw 'Extract the complete package before installation.' }
if (-not (Test-Path $target)) {
    $stage = $target + '.' + [Guid]::NewGuid().ToString('N')
    New-Item -ItemType Directory -Path $stage -Force | Out-Null
    try {
        foreach ($name in @('homepilot','docs','requirements.txt','Start-HomePilot.cmd','Prepare-Environment.cmd','README.md','LICENSE','SECURITY.md','Install-Ollama.cmd','Setup-Windows.cmd','Diagnostica-HomePilot.cmd')) {
            Copy-Item -LiteralPath (Join-Path $source $name) -Destination $stage -Recurse
        }
        Get-ChildItem -LiteralPath $stage -Directory -Recurse -Filter '__pycache__' | Remove-Item -Recurse -Force
        Move-Item -LiteralPath $stage -Destination $target
    } finally { if (Test-Path $stage) { Remove-Item -LiteralPath $stage -Recurse -Force } }
}
Push-Location $target
try {
    & cmd.exe /c Prepare-Environment.cmd
    if ($LASTEXITCODE -ne 0) { throw 'Environment setup failed. Existing phone data and backups have not been changed.' }
} finally { Pop-Location }
$shell = New-Object -ComObject WScript.Shell
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcut = $shell.CreateShortcut((Join-Path $desktop 'HomePilot Preview.lnk'))
$shortcut.TargetPath = Join-Path $target 'Start-HomePilot.cmd'
$shortcut.WorkingDirectory = $target
$shortcut.Save()
Write-Host "Installed HomePilot $version at $target. Open HomePilot Preview on your desktop."
Write-Host 'If a previous HomePilot session is running, close its terminal before opening this version.'
