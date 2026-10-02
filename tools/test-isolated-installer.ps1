param([string]$Site = 'https://outreach-tools-blue.vercel.app', [string]$TestDirectory = '')
$ErrorActionPreference = 'Stop'
$master = [IO.Path]::GetFullPath((Split-Path -Parent $PSScriptRoot))
$outside = if($TestDirectory){[IO.Path]::GetFullPath($TestDirectory)}else{Join-Path $env:TEMP ('OutreachMachine-Consolidation-' + [guid]::NewGuid().ToString('N').Substring(0,8))}
if(-not $outside.StartsWith(([IO.Path]::GetFullPath($env:TEMP).TrimEnd('\')+'\OutreachMachine-Consolidation-'),[StringComparison]::OrdinalIgnoreCase)){throw 'Test installation must stay in its temporary test directory'}
New-Item -ItemType Directory -Path $outside -Force | Out-Null
Copy-Item -LiteralPath "$master\releases\windows\0.1.0-rc1\OutreachMachine-Setup.exe" -Destination $outside
Copy-Item -LiteralPath "$master\apps\windows\tests\outside_installer_test.py" -Destination $outside
# The test installer uses the product's existing AppId. Preserve its uninstall
# registration and startup value so testing never changes the installed product.
$uninstall = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{A895953B-5899-4252-BDEA-40C1C48C2EE0}_is1'
$run = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Run'
$hadKey = Test-Path -LiteralPath $uninstall
$savedValues = @{}
$savedKinds = @{}
if ($hadKey) { $key=Get-Item -LiteralPath $uninstall; foreach($name in $key.GetValueNames()) { $savedValues[$name]=$key.GetValue($name); $savedKinds[$name]=$key.GetValueKind($name) } }
$runKey=Get-Item -LiteralPath $run
$hadStartup=$runKey.GetValueNames() -contains 'OutreachMachine'
$startupValue=$runKey.GetValue('OutreachMachine')
$startupKind=if($hadStartup){$runKey.GetValueKind('OutreachMachine')}else{[Microsoft.Win32.RegistryValueKind]::String}
$env:OUTREACH_AUDITED_WORKSPACE=$master
$env:OUTREACH_TEST_SITE=$Site
$env:OUTREACH_FORBIDDEN_PATHS=@(
    (Join-Path (Split-Path -Parent $master) 'LOCAL REEL TRANSCRIBER'),
    (Join-Path (Split-Path -Parent $master) 'PORTABLE FILE OUTREACHER'),
    (Join-Path (Split-Path -Parent $master) 'REEL SCRAPER TOOL'),
    (Join-Path (Split-Path -Parent $master) 'ChatGPT\testing')
) | ConvertTo-Json -Compress
try {
    & "$master\apps\windows\.buildenv\Scripts\python.exe" "$outside\outside_installer_test.py"
    if ($LASTEXITCODE) { throw 'External installer test failed; evidence retained in temporary directory.' }
    Copy-Item -LiteralPath "$outside\outside-results.json" -Destination "$master\docs\installer-isolation-results.json"
} finally {
    # Stop this disposable instance even on a failed network test.
    $env:OUTREACH_TEST_DATA=Join-Path $outside 'UserData'
    if (Test-Path -LiteralPath "$outside\Installed\OutreachMachine.exe") {
        $stop=Start-Process -FilePath "$outside\Installed\OutreachMachine.exe" -ArgumentList '--quit' -WindowStyle Hidden -PassThru
        $stop.WaitForExit(40000) | Out-Null
    }
    Remove-Item Env:\OUTREACH_TEST_DATA -ErrorAction SilentlyContinue
    if ($hadKey) {
        New-Item -Path $uninstall -Force | Out-Null
        $key=[Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\Microsoft\Windows\CurrentVersion\Uninstall\{A895953B-5899-4252-BDEA-40C1C48C2EE0}_is1', $true)
        foreach($name in $key.GetValueNames()) { if(-not $savedValues.ContainsKey($name)){ $key.DeleteValue($name) } }
        foreach($name in $savedValues.Keys){$key.SetValue($name,$savedValues[$name],$savedKinds[$name])}
    } elseif (Test-Path -LiteralPath $uninstall) { Remove-Item -LiteralPath $uninstall -Recurse }
    $runKey=[Microsoft.Win32.Registry]::CurrentUser.OpenSubKey('Software\Microsoft\Windows\CurrentVersion\Run', $true)
    if($hadStartup){$runKey.SetValue('OutreachMachine',$startupValue,$startupKind)} elseif($runKey.GetValueNames() -contains 'OutreachMachine'){$runKey.DeleteValue('OutreachMachine')}
    Write-Output "Installer test directory: $outside; original installer registration/startup restored."
}
