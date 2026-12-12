param(
    [Parameter(Mandatory=$true)][string]$FreeCAD,
    [Parameter(Mandatory=$true)][string]$Profile,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)
$ErrorActionPreference = 'Stop'
$resolvedFreeCAD = (Resolve-Path -LiteralPath $FreeCAD).Path
$resolvedProfile = (Resolve-Path -LiteralPath $Profile).Path
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$resolvedOutput = (Resolve-Path -LiteralPath $OutputDirectory).Path
$names = @('FREECAD_USER_HOME', 'FREECAD_USER_DATA', 'UNISTATION_TEST_OUTPUT')
$saved = @{}
foreach ($name in $names) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$startedAt = [DateTime]::UtcNow
$process = $null
try {
    $env:FREECAD_USER_HOME = $resolvedProfile
    $env:FREECAD_USER_DATA = $resolvedProfile
    $env:UNISTATION_TEST_OUTPUT = $resolvedOutput
    $projectRoot = Split-Path -Parent $PSScriptRoot
    $arguments = @(
        '-u', "`"$(Join-Path $resolvedOutput 'keyin-user.cfg')`"",
        '-s', "`"$(Join-Path $resolvedOutput 'keyin-system.cfg')`"",
        '-M', "`"$(Join-Path $projectRoot 'UniStation')`"",
        '--log-file', "`"$(Join-Path $resolvedOutput 'keyin-probe.log')`"",
        "`"$(Join-Path $projectRoot 'tests/keyin_probe.FCMacro')`""
    )
    $process = Start-Process -FilePath $resolvedFreeCAD -ArgumentList $arguments -WindowStyle Hidden -PassThru
    Write-Output "Key-in probe process: $($process.Id)"
    $deadline = [DateTime]::UtcNow.AddSeconds(180)
    while (-not $process.WaitForExit(1000) -and [DateTime]::UtcNow -lt $deadline) {}
    if (-not $process.HasExited) { throw "Timed out; inspect process $($process.Id) and keyin-probe.log." }
    $exitCode = $process.ExitCode
    $resultPath = Join-Path $resolvedOutput 'keyin-probe.json'
    if (-not (Test-Path -LiteralPath $resultPath) -or
        (Get-Item -LiteralPath $resultPath).LastWriteTimeUtc -lt $startedAt) {
        throw "FreeCAD exited with code $exitCode without writing a fresh keyin-probe.json."
    }
    $result = Get-Content -LiteralPath $resultPath -Raw -Encoding UTF8 | ConvertFrom-Json
    $result | Select-Object status, method, freecad | Format-List
    $result.cases | Select-Object name, status, callback_count | Format-Table
    if ($exitCode -ne 0) { throw "FreeCAD exit code: $exitCode. See keyin-probe.log." }
    if ($result.status -ne 'passed') { throw "Key-in probe: $($result.status). See $resultPath" }
    if (Select-String -LiteralPath (Join-Path $resolvedOutput 'keyin-probe.log') -Pattern 'Err:|Traceback') {
        throw 'FreeCAD logged an error; inspect keyin-probe.log.'
    }
}
finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
}
