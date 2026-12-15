$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $projectRoot

if (Get-Command py -ErrorAction SilentlyContinue) {
    $python = "py"
} elseif (Get-Command python -ErrorAction SilentlyContinue) {
    $python = "python"
} else {
    throw "Python 3.10 or newer is required to build uninstall.exe."
}

& $python -m pip install "PyInstaller>=6,<7"
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install PyInstaller."
}

& $python -m PyInstaller `
    --clean `
    --onefile `
    --console `
    --name uninstall `
    --distpath $projectRoot `
    --workpath (Join-Path $projectRoot "build") `
    --specpath $projectRoot `
    uninstaller.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

$executable = Join-Path $projectRoot "uninstall.exe"
$hash = Get-FileHash $executable -Algorithm SHA256
Write-Host ""
Write-Host "Uninstaller: $executable"
Write-Host "SHA-256: $($hash.Hash)"
