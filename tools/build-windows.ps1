$ErrorActionPreference = 'Stop'
$master = Split-Path -Parent $PSScriptRoot
& (Join-Path $master 'apps/windows/packaging/build.ps1')
if ($LASTEXITCODE) { exit $LASTEXITCODE }
