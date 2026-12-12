param(
    [Parameter(Mandatory=$true)][string]$FreeCAD,
    [Parameter(Mandatory=$true)][string]$Profile,
    [Parameter(Mandatory=$true)][string]$OutputDirectory
)

$ErrorActionPreference = 'Stop'
$resolvedFreeCAD = (Resolve-Path -LiteralPath $FreeCAD).Path
$resolvedProfile = (Resolve-Path -LiteralPath $Profile).Path
$outputPath = [System.IO.Path]::GetFullPath($OutputDirectory)

if (Test-Path -LiteralPath $outputPath) {
    if (-not (Test-Path -LiteralPath $outputPath -PathType Container)) {
        throw "OutputDirectory is not a directory: $outputPath"
    }
    if (@(Get-ChildItem -LiteralPath $outputPath -Force).Count -ne 0) {
        throw "OutputDirectory must be empty: $outputPath"
    }
}
else {
    New-Item -ItemType Directory -Path $outputPath | Out-Null
}
$resolvedOutput = (Resolve-Path -LiteralPath $outputPath).Path

$environmentNames = @(
    'FREECAD_USER_HOME',
    'FREECAD_USER_DATA',
    'UNISTATION_TEST_OUTPUT',
    'UNISTATION_ACCEPTANCE_COMMAND',
    'UNISTATION_ACCEPTANCE_RUN_ID',
    'UNISTATION_ACCEPTANCE_SCENARIO_ID'
)
$savedEnvironment = @{}
foreach ($name in $environmentNames) {
    $savedEnvironment[$name] = [Environment]::GetEnvironmentVariable($name, 'Process')
}

$runId = [Guid]::NewGuid().ToString('N')
$resultPath = Join-Path $resolvedOutput 'observer-probe.json'
$logPath = Join-Path $resolvedOutput 'observer.log'
$projectRoot = Split-Path -Parent $PSScriptRoot
$arguments = @(
    '-u', "`"$(Join-Path $resolvedOutput 'observer-user.cfg')`"",
    '-s', "`"$(Join-Path $resolvedOutput 'observer-system.cfg')`"",
    '-M', "`"$(Join-Path $projectRoot 'UniStation')`"",
    '--log-file', "`"$logPath`"",
    "`"$(Join-Path $projectRoot 'tests/observer_probe.FCMacro')`""
)

try {
    $env:FREECAD_USER_HOME = $resolvedProfile
    $env:FREECAD_USER_DATA = $resolvedProfile
    $env:UNISTATION_TEST_OUTPUT = $resolvedOutput
    $env:UNISTATION_ACCEPTANCE_COMMAND = 'line'
    $env:UNISTATION_ACCEPTANCE_RUN_ID = $runId
    $env:UNISTATION_ACCEPTANCE_SCENARIO_ID = 'observer_probe'

    $startedAt = [DateTime]::UtcNow
    $process = Start-Process -FilePath $resolvedFreeCAD -ArgumentList $arguments -WindowStyle Hidden -PassThru
    $deadline = [DateTime]::UtcNow.AddSeconds(60)
    while (-not $process.WaitForExit(1000) -and [DateTime]::UtcNow -lt $deadline) {}
    if (-not $process.HasExited) {
        throw "Timed out waiting for FreeCAD process $($process.Id); inspect $logPath."
    }
    if ($process.ExitCode -ne 0) {
        throw "FreeCAD process $($process.Id) exited with code $($process.ExitCode); inspect $logPath."
    }
    if (-not (Test-Path -LiteralPath $resultPath -PathType Leaf) -or
        (Get-Item -LiteralPath $resultPath).LastWriteTimeUtc -lt $startedAt) {
        throw "FreeCAD did not write a fresh observer probe result: $resultPath"
    }

    $report = Get-Content -LiteralPath $resultPath -Raw -Encoding UTF8 | ConvertFrom-Json
    if ($report.status -ne 'passed') {
        throw "Observer probe status was '$($report.status)'; see $resultPath"
    }
    if ($report.run_id -ne $runId) {
        throw "Observer probe run_id did not match $runId; see $resultPath"
    }
    if (Select-String -LiteralPath $logPath -Pattern 'Err:|Traceback|Access violation') {
        throw "FreeCAD logged an error; inspect $logPath."
    }

    Write-Output "PID: $($process.Id)"
    Write-Output "runId: $runId"
    Write-Output "result: $resultPath"
    Write-Output "status: $($report.status)"
}
finally {
    foreach ($name in $environmentNames) {
        [Environment]::SetEnvironmentVariable($name, $savedEnvironment[$name], 'Process')
    }
}
