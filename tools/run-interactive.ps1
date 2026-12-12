param(
    [Parameter(Mandatory=$true)][string]$FreeCAD,
    [Parameter(Mandatory=$true)][string]$Profile,
    [Parameter(Mandatory=$true)][string]$OutputDirectory,
    [ValidateSet('line','wire','circle','arc','move','copy')][string]$Command = 'line'
)
$ErrorActionPreference = 'Stop'
$resolvedFreeCAD = (Resolve-Path -LiteralPath $FreeCAD).Path
$resolvedProfile = (Resolve-Path -LiteralPath $Profile).Path
New-Item -ItemType Directory -Force -Path $OutputDirectory | Out-Null
$resolvedOutput = (Resolve-Path -LiteralPath $OutputDirectory).Path
$statePath = Join-Path $resolvedOutput 'interactive-state.json'
if (Test-Path -LiteralPath $statePath) {
    throw "Refusing to overwrite existing acceptance state: $statePath"
}
$projectRoot = Split-Path -Parent $PSScriptRoot
$names = @('FREECAD_USER_HOME','FREECAD_USER_DATA','UNISTATION_TEST_OUTPUT',
    'UNISTATION_ACCEPTANCE_COMMAND','UNISTATION_ACCEPTANCE_RUN_ID',
    'UNISTATION_ACCEPTANCE_SCENARIO_ID')
$saved = @{}
foreach ($name in $names) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
$runId = [guid]::NewGuid().ToString()
try {
    $env:FREECAD_USER_HOME = $resolvedProfile
    $env:FREECAD_USER_DATA = $resolvedProfile
    $env:UNISTATION_TEST_OUTPUT = $resolvedOutput
    $env:UNISTATION_ACCEPTANCE_COMMAND = $Command
    $env:UNISTATION_ACCEPTANCE_RUN_ID = $runId
    $env:UNISTATION_ACCEPTANCE_SCENARIO_ID = $Command
    $arguments = @(
        '-u', "`"$(Join-Path $resolvedOutput 'interactive-user.cfg')`"",
        '-s', "`"$(Join-Path $resolvedOutput 'interactive-system.cfg')`"",
        '-M', "`"$(Join-Path $projectRoot 'UniStation')`"",
        '--log-file', "`"$(Join-Path $resolvedOutput 'interactive.log')`"",
        "`"$(Join-Path $projectRoot 'tests/interactive_acceptance.FCMacro')`""
    )
    # Visible because this runner is explicitly for interactive acceptance.
    $process = Start-Process -FilePath $resolvedFreeCAD -ArgumentList $arguments -WindowStyle Normal -PassThru
    Write-Output "Interactive $Command process: $($process.Id)"
    Write-Output "Run ID: $runId"
    Write-Output "State: $statePath"
}
finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
}
