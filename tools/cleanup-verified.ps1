$ErrorActionPreference='Stop'
$master=[IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
if(-not (Get-Content -LiteralPath "$master\docs\production-final-results.json" -Raw | ConvertFrom-Json).passed){throw 'Production test gate did not pass'}
if(-not (Get-Content -LiteralPath "$master\docs\originals-isolation-results.json" -Raw | ConvertFrom-Json).passed){throw 'Rebuild/isolation gate did not pass'}
$release=Join-Path $master 'releases/windows/0.1.0-rc1/OutreachMachine-Setup.exe'
$external='C:\TEMP\OutreachMachine-Consolidation-c6a5fa88\OutreachMachine-Setup.exe'
if((Get-FileHash -LiteralPath $release -Algorithm SHA256).Hash -ne (Get-FileHash -LiteralPath $external -Algorithm SHA256).Hash){throw 'Tested installer is not the final installer'}
$items=@(
    @{Path='archive/_to-delete/old-sites-node_modules';Reason='Inactive reproducible Sites dependencies; source/lock/history kept'},
    @{Path='archive/_to-delete/standalone-scanner-build';Reason='Superseded generated scanner intermediate; source/spec/tests kept'},
    @{Path='archive/_to-delete/standalone-scanner-dist';Reason='Superseded standalone executables; integrated installer tested'},
    @{Path='archive/_to-delete/duplicate-standalone-model.bin';Reason='Exact SHA256 match to canonical model; tests passed'},
    @{Path='archive/_to-delete/old-windows-build';Reason='Old generated intermediate; new installer rebuilt twice'},
    @{Path='archive/_to-delete/old-windows-dist';Reason='Old packaged duplicate resources; rebuilt installer tested externally'},
    @{Path='apps/windows/build';Reason='New reproducible intermediate; build/test evidence retained'},
    @{Path='apps/windows/dist';Reason='New reproducible unpacked app; matching final installer tested externally'}
)
$oldInstaller=Join-Path $master 'archive/_review/pre-consolidation/OutreachMachine-Setup.exe'
$original=Join-Path (Split-Path -Parent $master) 'PORTABLE FILE OUTREACHER/release/OutreachMachine-Setup.exe'
if((Test-Path -LiteralPath $oldInstaller) -and (Test-Path -LiteralPath $original)){
    if((Get-FileHash -LiteralPath $oldInstaller -Algorithm SHA256).Hash -eq (Get-FileHash -LiteralPath $original -Algorithm SHA256).Hash){
        $items+=@{Path='archive/_review/pre-consolidation/OutreachMachine-Setup.exe';Reason='Exact installer copy still preserved in original folder; new installer tested'}
    }
}
$records=@()
foreach($entry in $items){
    $path=[IO.Path]::GetFullPath((Join-Path $master $entry.Path))
    if(-not $path.StartsWith($master+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Cleanup path outside master'}
    if(-not (Test-Path -LiteralPath $path)){continue}
    $item=Get-Item -LiteralPath $path -Force
    if($item.Attributes -band [IO.FileAttributes]::ReparsePoint){throw 'Refusing reparse-point target'}
    $bytes=if($item.PSIsContainer){(Get-ChildItem -LiteralPath $path -File -Recurse -Force | Measure-Object Length -Sum).Sum}else{$item.Length}
    $records+=@{Path=$entry.Path;Bytes=$bytes;Reason=$entry.Reason}
}
# The deletion manifest exists before any permanent cleanup.
$records | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath "$master\docs\cleanup-deletions.json"
foreach($entry in $records){
    $path=[IO.Path]::GetFullPath((Join-Path $master $entry.Path))
    if(-not $path.StartsWith($master+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Invalid final cleanup target'}
    Remove-Item -LiteralPath $path -Recurse -Force
}
Write-Output ($records | ConvertTo-Json -Depth 5)
