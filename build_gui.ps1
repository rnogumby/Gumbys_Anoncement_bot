$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $python = $venvPython
} else {
    $python = "py"
}

& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install build dependencies."
}

& $python -m PyInstaller `
    --clean `
    --noconsole `
    --onefile `
    --name GumbysAnnouncementBot `
    gui.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

Copy-Item .env.example "dist\.env.example" -Force

$executable = Join-Path $projectRoot "dist\GumbysAnnouncementBot.exe"
$hash = Get-FileHash $executable -Algorithm SHA256
Write-Host ""
Write-Host "Executable: $executable"
Write-Host "SHA-256: $($hash.Hash)"
