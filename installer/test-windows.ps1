# For a disposable Windows CI runner only. Refuse an existing installation.
$ErrorActionPreference = 'Stop'
if ($env:GITHUB_ACTIONS -ne 'true' -or $env:RUNNER_ENVIRONMENT -ne 'github-hosted') {
    throw 'Run this test only on a fresh GitHub-hosted Windows runner.'
}
$root = Join-Path $env:LOCALAPPDATA 'Programs\ScreenRest'
if (Test-Path $root) { throw 'Existing installation found.' }
$exe = Join-Path $PWD 'out\ScreenRest_2.0.1_Setup_x64.exe'
$expected = (Get-Content 'out\SHA256SUMS.txt').Split(' ')[0]
if ((Get-FileHash $exe -Algorithm SHA256).Hash -ne $expected) { throw 'Setup hash mismatch.' }
Write-Host "Testing SHA-256 $expected"
$p = Start-Process -FilePath $exe -ArgumentList '/S' -Wait -PassThru
$report = Join-Path $root 'InstallTest.txt'
if (Test-Path $report) { Get-Content $report }
if ($p.ExitCode -ne 0) { throw "Setup failed with exit code $($p.ExitCode)" }
if ((Get-Content $report -Raw) -notmatch '^PASS') { throw 'Install self-test failed.' }
if (!(Test-Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ScreenRest')) {
    throw 'Missing uninstall registration'
}
$shortcut = Join-Path ([Environment]::GetFolderPath('Programs')) 'ScreenRest\ScreenRest.lnk'
if (!(Test-Path $shortcut)) { throw 'Missing Start menu shortcut' }
$python = Join-Path $root 'python.exe'
# Use real Windows font metrics and the same platform plugin as installed launches.
$env:QT_QPA_PLATFORM = 'windows'
& $python -B -m unittest discover -s "$PWD\tests" -v
if ($LASTEXITCODE -ne 0) { throw 'Installed runtime failed UI tests' }
$launcher = Join-Path $root 'ScreenRest.exe'
Start-Process -FilePath $launcher
$target = Join-Path $root 'pythonw.exe'
$active = $null
for ($i=0; $i -lt 25; $i++) {
    Start-Sleep -Seconds 1
    $active = Get-Process -Name pythonw -ErrorAction SilentlyContinue | Where-Object {
        $_.Path -eq $target -and $_.MainWindowTitle -eq 'ScreenRest'
    }
    if ($active) { break }
}
if (!$active) { throw 'Desktop launcher did not open the dashboard' }
Write-Host 'PASS  Dashboard opened via ScreenRest.exe'
$active | Stop-Process
Start-Sleep -Seconds 2
$uninstaller = Join-Path $root 'Uninstall.exe'
$process = Start-Process -FilePath $uninstaller -ArgumentList '/S' -Wait -PassThru
for ($i=0; $i -lt 15 -and (Test-Path $launcher); $i++) { Start-Sleep -Seconds 1 }
if ($process.ExitCode -ne 0 -or (Test-Path $launcher) -or (Test-Path $shortcut) -or
    (Test-Path 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ScreenRest')) {
    throw 'Uninstall check failed'
}
Write-Host 'PASS  Uninstall removed application, shortcut and registration'
