$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

$venvPython = Join-Path $projectRoot ".venv\Scripts\python.exe"
if (Test-Path $venvPython) {
    $python = $venvPython
} else {
    $python = "py"
}

& $python -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install build dependencies."
}

& $python -m PyInstaller `
    --clean `
    --noconsole `
    --onefile `
    --name GumbysAnnouncementBot `
    --distpath $projectRoot `
    --workpath (Join-Path $projectRoot "build") `
    --specpath $projectRoot `
    gui.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

$executable = Join-Path $projectRoot "GumbysAnnouncementBot.exe"
$hash = Get-FileHash $executable -Algorithm SHA256
Write-Host ""
Write-Host "Executable: $executable"
Write-Host "SHA-256: $($hash.Hash)"
