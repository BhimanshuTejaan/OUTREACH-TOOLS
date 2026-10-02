$ErrorActionPreference = 'Stop'
$master = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
function Assert-InMaster([string]$path) {
    $full = [IO.Path]::GetFullPath($path)
    if (-not $full.StartsWith($master + '\', [StringComparison]::OrdinalIgnoreCase)) { throw "Path outside master: $full" }
    return $full
}
function Move-Checked([string]$from, [string]$to) {
    $from = Assert-InMaster (Join-Path $master $from)
    $to = Assert-InMaster (Join-Path $master $to)
    if (-not (Test-Path -LiteralPath $from)) { throw "Missing source $from" }
    if (Test-Path -LiteralPath $to) { throw "Destination already exists $to" }
    New-Item -ItemType Directory -Path (Split-Path -Parent $to) -Force | Out-Null
    Move-Item -LiteralPath $from -Destination $to
}
if (-not (Test-Path -LiteralPath (Join-Path $master 'docs/AUDIT-INVENTORY.md'))) { throw 'Inventory must exist before consolidation' }
git -C "$master\testing\reel-transcriber-vercel" tag pre-consolidation-2026-10-02
if ($LASTEXITCODE) { throw 'Safety tag failed' }
Move-Checked 'testing/reel-transcriber-vercel/.git' '.git'
Move-Checked 'testing/reel-transcriber-vercel' 'apps/website'
Move-Checked 'PORTABLE FILE OUTREACHER' 'apps/windows'
Move-Checked 'apps/windows/src/local_services.py' 'core/transcriber/local_services.py'
Move-Checked 'apps/windows/src/instagram_scraper' 'core/instagram-scraper/instagram_scraper'
Move-Checked 'apps/windows/src/website_bridge.py' 'core/instagram-scraper/website_bridge.py'
Move-Checked 'apps/windows/release' 'releases/windows/0.1.0-rc1'
Move-Checked 'LOCAL REEL TRANSCRIBER' 'archive/legacy/local-reel-transcriber'
Move-Checked 'REEL SCRAPER TOOL' 'archive/legacy/instagram-scanner'
Move-Checked 'testing' 'archive/legacy/testing'
Move-Checked 'archive/legacy/testing/reel-transcriber/node_modules' 'archive/_to-delete/old-sites-node_modules'
Move-Checked 'archive/legacy/instagram-scanner/build' 'archive/_to-delete/standalone-scanner-build'
Move-Checked 'archive/legacy/instagram-scanner/dist' 'archive/_to-delete/standalone-scanner-dist'
Move-Checked 'archive/legacy/local-reel-transcriber/ggml-small.en.bin' 'archive/_to-delete/duplicate-standalone-model.bin'
Move-Checked 'apps/windows/build' 'archive/_to-delete/old-windows-build'
Move-Checked 'apps/windows/dist' 'archive/_to-delete/old-windows-dist'
Move-Checked 'releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe' 'archive/_review/pre-consolidation/OutreachMachine-Setup.exe'
foreach ($folder in @('apps/macos','core/shared','infrastructure/database','infrastructure/deployment','releases/macos')) {
    New-Item -ItemType Directory -Path (Assert-InMaster (Join-Path $master $folder)) -Force | Out-Null
}
Write-Output 'Moves completed; no held files permanently deleted.'
