param(
    [Parameter(Mandatory = $true)][string]$FreeCAD,
    [Parameter(Mandatory = $true)][string]$Profile,
    [Parameter(Mandatory = $true)][string]$OutputDirectory,
    [ValidateSet('smoke', 'qt', 'all')][string]$Suite = 'all'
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
    [void][System.IO.Directory]::CreateDirectory($outputPath)
}
$resolvedOutput = (Resolve-Path -LiteralPath $outputPath).Path
$names = @('FREECAD_USER_HOME', 'FREECAD_USER_DATA', 'UNISTATION_TEST_OUTPUT')
$saved = @{}
foreach ($name in $names) { $saved[$name] = [Environment]::GetEnvironmentVariable($name, 'Process') }
try {
    $env:FREECAD_USER_HOME = $resolvedProfile
    $env:FREECAD_USER_DATA = $resolvedProfile
    $env:UNISTATION_TEST_OUTPUT = $resolvedOutput
    if ($Suite -in @('smoke', 'all')) {
        & (Join-Path $PSScriptRoot 'run-smoke.ps1') -FreeCAD $resolvedFreeCAD
    }
    if ($Suite -in @('qt', 'all')) {
        & (Join-Path $PSScriptRoot 'run-qt-input.ps1') -FreeCAD $resolvedFreeCAD
    }
}
finally {
    foreach ($name in $names) { [Environment]::SetEnvironmentVariable($name, $saved[$name], 'Process') }
}
