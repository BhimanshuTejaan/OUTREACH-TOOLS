$ErrorActionPreference='Stop'
$master=[IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$documents=Split-Path -Parent $master
$paths=@(
    (Join-Path $documents 'LOCAL REEL TRANSCRIBER'),
    (Join-Path $documents 'PORTABLE FILE OUTREACHER'),
    (Join-Path $documents 'REEL SCRAPER TOOL'),
    (Join-Path $documents 'ChatGPT\testing')
)
$moved=@();$locked=@();$paused=@();$results=@{}
try {
    foreach($source in $paths){
        $resolved=[IO.Path]::GetFullPath($source)
        if($resolved -notin $paths -or -not $resolved.StartsWith($documents+'\',[StringComparison]::OrdinalIgnoreCase)){throw 'Invalid original target'}
        if(-not (Test-Path -LiteralPath $resolved)){continue}
        $destination=$resolved+'.consolidation-isolation'
        if(Test-Path -LiteralPath $destination){throw 'A previous isolation rename already exists'}
        # Only the obsolete standalone helper is paused; the installed production
        # Outreach Machine and its identity are never stopped or changed.
        if($resolved.EndsWith('\LOCAL REEL TRANSCRIBER')){
            $script=Join-Path $resolved 'reel_transcriber.py'
            foreach($process in (Get-CimInstance Win32_Process -Filter "name='pythonw.exe'")){
                if($process.CommandLine.Contains($script)){
                    $paused+=@{Exe=$process.ExecutablePath;Script=$script;Directory=$resolved}
                    Stop-Process -Id $process.ProcessId
                }
            }
        }
        try{Move-Item -LiteralPath $resolved -Destination $destination;$moved+=@{Source=$resolved;Destination=$destination}}
        catch{$locked+=@{Path=$resolved;Reason='Directory locked; runtime path audit also checks this original'} }
    }
    $results.hidden_originals=@($moved | ForEach-Object{$_.Source})
    $results.locked_originals=$locked
    Set-Location -LiteralPath "$master\apps\website"
    npm.cmd exec --yes --package=node@22 -- node node_modules/next/dist/bin/next build --webpack *> "$master\docs\website-isolated-build.log"
    if($LASTEXITCODE){throw 'Website build failed while originals hidden'}
    $results.website_build='PASS'
    Set-Location -LiteralPath $master
    & "$master\apps\windows\packaging\build.ps1" *> "$master\docs\windows-isolated-build.log"
    if($LASTEXITCODE){throw 'Windows build failed while originals hidden'}
    $results.windows_installer_build='PASS'
    $results.passed=$true
} finally {
    foreach($entry in $moved){
        if(Test-Path -LiteralPath $entry.Source){throw 'Cannot restore original; name already exists'}
        Move-Item -LiteralPath $entry.Destination -Destination $entry.Source
    }
    foreach($entry in $paused){
        Start-Process -FilePath $entry.Exe -ArgumentList @(('"'+$entry.Script+'"'),'--background') -WorkingDirectory $entry.Directory -WindowStyle Hidden
    }
    $results.originals_restored=$true
    $results.paused_legacy_helpers_restored=$paused.Count
    $results | ConvertTo-Json -Depth 6 | Set-Content -LiteralPath "$master\docs\originals-isolation-results.json"
}
$results | ConvertTo-Json -Depth 6
