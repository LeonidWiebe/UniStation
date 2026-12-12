param([string]$FreeCAD = 'C:\Program Files\FreeCAD 1.1\bin\FreeCAD.exe')
$ErrorActionPreference = 'Stop'
. (Join-Path $PSScriptRoot 'runner-common.ps1')
$projectRoot = Split-Path -Parent $PSScriptRoot
Invoke-UniStationSuiteRun -Suite qt -FreeCAD $FreeCAD -TimeoutSeconds 180 -ProjectRoot $projectRoot
