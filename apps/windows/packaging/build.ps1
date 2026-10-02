param([switch]$Portable)
$ErrorActionPreference = 'Stop'
$projectRoot = Split-Path -Parent $PSScriptRoot
Set-Location -LiteralPath $projectRoot
$runningBuild = Get-Process OutreachMachine -ErrorAction SilentlyContinue | Where-Object { $_.Path -and $_.Path.StartsWith((Join-Path $projectRoot 'dist'), [StringComparison]::OrdinalIgnoreCase) }
if ($runningBuild) {
    throw 'Quit the test application before rebuilding its files.'
}
& '.\.buildenv\Scripts\python.exe' -m PyInstaller --noconfirm packaging/OutreachMachine.spec
if ($LASTEXITCODE) { throw 'Application build failed.' }
& '.\tools\InnoSetup\ISCC.exe' packaging/installer.iss
if ($LASTEXITCODE) { throw 'Installer build failed.' }
if ($Portable) {
    & '.\.buildenv\Scripts\python.exe' packaging/package_release.py --portable
} else {
    & '.\.buildenv\Scripts\python.exe' packaging/package_release.py --manifest-only
}
if ($LASTEXITCODE) { throw 'Release archive failed.' }
