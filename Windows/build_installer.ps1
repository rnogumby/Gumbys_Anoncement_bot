$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

if (Get-Command py -ErrorAction SilentlyContinue) {
    $python = "py"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = "python"
} else {
    throw "Python 3.10 or newer is required to build installer.exe."
}

& $python -m pip install "PyInstaller>=6,<7"
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install PyInstaller."
}

& $python -m PyInstaller `
    --clean `
    --onefile `
    --console `
    --name installer `
    --distpath $projectRoot `
    --workpath (Join-Path $projectRoot "build") `
    --specpath $projectRoot `
    --add-data "bot.py;." `
    --add-data "gui.py;." `
    --add-data "requirements.txt;." `
    --add-data ".env.example;." `
    installer.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

$executable = Join-Path $projectRoot "installer.exe"
$hash = Get-FileHash $executable -Algorithm SHA256
Write-Host ""
Write-Host "Installer: $executable"
Write-Host "SHA-256: $($hash.Hash)"
