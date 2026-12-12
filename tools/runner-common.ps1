# Shared FreeCAD runner checks. Dot-source from the public scripts; no module.

function Get-UniStationSuiteSpec {
    param([Parameter(Mandatory = $true)][ValidateSet('smoke', 'qt')][string]$Suite)
    if ($Suite -eq 'smoke') {
        return @{
            ResultName = 'freecad-smoke.json'
            LogName    = 'freecad.log'
            ClaimName  = 'smoke-runner.claim'
            ReportName = 'smoke-runner.json'
            Macro      = 'tests/freecad_smoke.FCMacro'
            UserCfg    = 'user.cfg'
            SystemCfg  = 'system.cfg'
            Reserved   = @(
                'user.cfg', 'system.cfg', 'freecad.log', 'freecad-smoke.json',
                'smoke-runner.json', 'smoke-runner.claim'
            )
        }
    }
    return @{
        ResultName = 'qt-input.json'
        LogName    = 'qt-input.log'
        ClaimName  = 'qt-runner.claim'
        ReportName = 'qt-runner.json'
        Macro      = 'tests/qt_input.FCMacro'
        UserCfg    = 'qt-user.cfg'
        SystemCfg  = 'qt-system.cfg'
        Reserved   = @(
            'qt-user.cfg', 'qt-system.cfg', 'qt-input.log', 'qt-input.json',
            'line-visual', 'qt-runner.json', 'qt-runner.claim'
        )
    }
}

function Assert-UniStationReservedClear {
    param(
        [Parameter(Mandatory = $true)][string]$OutputDirectory,
        [Parameter(Mandatory = $true)][string[]]$Names
    )
    if (-not (Test-Path -LiteralPath $OutputDirectory)) { return }
    if (-not (Test-Path -LiteralPath $OutputDirectory -PathType Container)) {
        throw "Output path is not a directory: $OutputDirectory. Choose a new UNISTATION_TEST_OUTPUT."
    }
    foreach ($name in @($Names)) {
        $path = Join-Path $OutputDirectory $name
        if (Test-Path -LiteralPath $path) {
            throw "Reserved output path already exists: $path. Choose a new UNISTATION_TEST_OUTPUT."
        }
    }
}

function New-UniStationRunClaim {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)][string]$RunId
    )
    $stream = $null
    try {
        $stream = [System.IO.File]::Open(
            $Path,
            [System.IO.FileMode]::CreateNew,
            [System.IO.FileAccess]::Write,
            [System.IO.FileShare]::None)
    }
    catch [System.IO.IOException] {
        if (Test-Path -LiteralPath $Path) {
            throw "Run claim is already held: $Path"
        }
        throw
    }
    try {
        $bytes = [System.Text.Encoding]::UTF8.GetBytes($RunId)
        $stream.Write($bytes, 0, $bytes.Length)
    }
    finally {
        if ($null -ne $stream) { $stream.Dispose() }
    }
}

function Write-UniStationRunnerReport {
    param(
        [Parameter(Mandatory = $true)][string]$Path,
        [Parameter(Mandatory = $true)]$Report
    )
    $directory = Split-Path -Parent $Path
    $temporary = Join-Path $directory ('.runner-report-' + [guid]::NewGuid().ToString('N') + '.tmp')
    $json = ($Report | ConvertTo-Json -Depth 6) + "`n"
    $utf8 = New-Object System.Text.UTF8Encoding -ArgumentList $false
    [System.IO.File]::WriteAllText($temporary, $json, $utf8)
    $backup = $null
    try {
        if (-not [System.IO.File]::Exists($Path)) {
            [System.IO.File]::Move($temporary, $Path)
            return
        }
        $backup = Join-Path $directory ('.runner-report-' + [guid]::NewGuid().ToString('N') + '.bak')
        $replaced = $false
        $replaceError = $null
        for ($attempt = 1; $attempt -le 5; $attempt++) {
            try {
                [System.IO.File]::Replace($temporary, $Path, $backup)
                $replaced = $true
                break
            }
            catch {
                $replaceError = $_
                if ($attempt -lt 5) { Start-Sleep -Milliseconds 40 }
            }
        }
        if (-not $replaced) { throw $replaceError }
    }
    catch {
        if ([System.IO.File]::Exists($temporary)) {
            Remove-Item -LiteralPath $temporary -Force -ErrorAction SilentlyContinue
        }
        throw
    }
    finally {
        if ($null -ne $backup -and [System.IO.File]::Exists($backup)) {
            Remove-Item -LiteralPath $backup -Force -ErrorAction SilentlyContinue
        }
    }
}

function Sync-UniStationExitedProcess {
    param($Process)
    if (-not $Process.HasExited) { return }
    $refresh = $Process.PSObject.Methods['Refresh']
    if ($null -ne $refresh) { $null = $refresh.Invoke() }
}

function Get-UniStationLogFailure {
    param([Parameter(Mandatory = $true)][string]$LogPath)
    if (-not (Test-Path -LiteralPath $LogPath -PathType Leaf)) {
        return 'Log file is missing.'
    }
    $text = Get-Content -LiteralPath $LogPath -Raw -Encoding UTF8
    if ($null -eq $text) { $text = '' }
    foreach ($marker in @('Err:', 'Traceback', 'Access violation')) {
        if ($text -match [regex]::Escape($marker)) {
            return "Log contains $marker"
        }
    }
    return $null
}

function Get-UniStationQtFailure {
    param($Result, [string]$RequestedFilter)
    if ($null -eq $Result.PSObject.Properties['cases'] -or $null -eq $Result.cases) {
        return 'Qt result has no cases.'
    }
    $cases = @($Result.cases)
    if ($cases.Count -eq 0) { return 'Qt result has no cases.' }
    $names = New-Object System.Collections.Generic.List[string]
    $seen = New-Object 'System.Collections.Generic.HashSet[string]'
    foreach ($case in $cases) {
        $name = [string]$case.name
        if ([string]::IsNullOrWhiteSpace($name)) { return 'Qt case name is empty.' }
        if ([string]::CompareOrdinal([string]$case.status, 'passed') -ne 0) {
            return "Qt case '$name' status is '$($case.status)'."
        }
        if (-not $seen.Add($name)) { return 'Qt case names are not unique.' }
        $names.Add($name)
    }

    $jsonFilter = $null
    if ($null -ne $Result.PSObject.Properties['case_filter']) { $jsonFilter = $Result.case_filter }
    if ([string]::IsNullOrEmpty($RequestedFilter)) {
        if (-not [string]::IsNullOrEmpty([string]$jsonFilter)) {
            return 'Qt case_filter does not match an empty request.'
        }
    }
    else {
        if ([string]::CompareOrdinal([string]$jsonFilter, $RequestedFilter) -ne 0) {
            return 'Qt case_filter does not match the requested filter.'
        }
        $requestedNames = @($RequestedFilter.Split(','))
        $requestedSeen = New-Object 'System.Collections.Generic.HashSet[string]'
        foreach ($requestedName in $requestedNames) {
            if ([string]::IsNullOrWhiteSpace($requestedName)) {
                return 'Requested Qt case filter contains an empty name.'
            }
            if (-not $requestedSeen.Add($requestedName)) {
                return 'Requested Qt case filter contains duplicate names.'
            }
        }
        $requestedSet = @($requestedNames | Sort-Object)
        $actualSet = @($names | Sort-Object)
        if ($requestedSet.Count -ne $actualSet.Count) {
            return 'Qt case names do not match the requested filter.'
        }
        for ($index = 0; $index -lt $requestedSet.Count; $index++) {
            if ([string]::CompareOrdinal([string]$requestedSet[$index], [string]$actualSet[$index]) -ne 0) {
                return 'Qt case names do not match the requested filter.'
            }
        }
    }
    return $null
}

function Invoke-UniStationSuiteRun {
    param(
        [Parameter(Mandatory = $true)][ValidateSet('smoke', 'qt')][string]$Suite,
        [Parameter(Mandatory = $true)][string]$FreeCAD,
        [Parameter(Mandatory = $true)][int]$TimeoutSeconds,
        [string]$OutputDirectory,
        [Parameter(Mandatory = $true)][string]$ProjectRoot
    )
    $ErrorActionPreference = 'Stop'
    $spec = Get-UniStationSuiteSpec -Suite $Suite
    $runId = [guid]::NewGuid().ToString()
    if (-not $OutputDirectory) { $OutputDirectory = $env:UNISTATION_TEST_OUTPUT }
    if (-not $OutputDirectory) {
        $OutputDirectory = Join-Path $ProjectRoot "tmp/test-runs/$Suite-$runId"
    }
    $outputPath = [System.IO.Path]::GetFullPath($OutputDirectory)
    Assert-UniStationReservedClear -OutputDirectory $outputPath -Names $spec.Reserved
    if (-not (Test-Path -LiteralPath $outputPath)) {
        [void][System.IO.Directory]::CreateDirectory($outputPath)
    }
    $outputPath = (Resolve-Path -LiteralPath $outputPath).Path
    $claimPath = Join-Path $outputPath $spec.ClaimName
    New-UniStationRunClaim -Path $claimPath -RunId $runId
    $others = @($spec.Reserved | Where-Object { $_ -ne $spec.ClaimName })
    Assert-UniStationReservedClear -OutputDirectory $outputPath -Names $others
    Write-Host "Run output: $outputPath"

    $executable = [System.IO.Path]::GetFullPath($FreeCAD)
    $resultPath = Join-Path $outputPath $spec.ResultName
    $logPath = Join-Path $outputPath $spec.LogName
    $reportPath = Join-Path $outputPath $spec.ReportName
    $arguments = @(
        '-u', "`"$(Join-Path $outputPath $spec.UserCfg)`"",
        '-s', "`"$(Join-Path $outputPath $spec.SystemCfg)`"",
        '-M', "`"$(Join-Path $ProjectRoot 'UniStation')`"",
        '--log-file', "`"$logPath`"",
        "`"$(Join-Path $ProjectRoot $spec.Macro)`""
    )
    $caseFilter = $null
    if ($Suite -eq 'qt') {
        $rawFilter = [Environment]::GetEnvironmentVariable('UNISTATION_GUI_CASES', 'Process')
        if (-not [string]::IsNullOrEmpty($rawFilter)) { $caseFilter = $rawFilter }
    }
    $started = [datetime]::UtcNow

    function Save-SuiteReport {
        param($Status, $Failure, $ProcessId, $ExitCode, $Finished)
        $finishedText = $null
        if ($null -ne $Finished) { $finishedText = ([datetime]$Finished).ToString('o') }
        $report = [pscustomobject]@{
            schema_version   = 1
            run_id           = $runId
            suite            = $Suite
            executable       = $executable
            arguments        = @($arguments)
            output_directory = $outputPath
            started_at       = $started.ToString('o')
            finished_at      = $finishedText
            pid              = $ProcessId
            exit_code        = $ExitCode
            status           = $Status
            failure_reason   = $Failure
            result_path      = $resultPath
            log_path         = $logPath
            case_filter      = $caseFilter
        }
        Write-UniStationRunnerReport -Path $reportPath -Report $report
    }

    $process = $null
    $oldOutputDirectory = $env:UNISTATION_TEST_OUTPUT
    try {
        # FreeCAD inherits the resolved directory when its process starts.
        $env:UNISTATION_TEST_OUTPUT = $outputPath
        $process = Start-Process -FilePath $executable -ArgumentList $arguments -WindowStyle Hidden -PassThru
    }
    catch {
        Save-SuiteReport -Status 'launch_failed' -Failure $_.Exception.Message -ProcessId $null -ExitCode $null -Finished ([datetime]::UtcNow)
        throw
    }
    finally {
        $env:UNISTATION_TEST_OUTPUT = $oldOutputDirectory
    }

    Save-SuiteReport -Status 'running' -Failure $null -ProcessId $process.Id -ExitCode $null -Finished $null
    $deadline = [datetime]::UtcNow.AddSeconds($TimeoutSeconds)
    while (-not $process.WaitForExit(1000) -and [datetime]::UtcNow -lt $deadline) {}
    if (-not $process.HasExited) {
        Save-SuiteReport -Status 'timed_out' -Failure "Timed out after $TimeoutSeconds seconds." -ProcessId $process.Id -ExitCode $null -Finished ([datetime]::UtcNow)
        throw "Timed out; inspect test process $($process.Id) and $($spec.LogName)."
    }

    Sync-UniStationExitedProcess -Process $process
    try {
        $measured = $process.ExitCode
    }
    catch {
        $measured = $null
    }
    if ($null -eq $measured) {
        Save-SuiteReport -Status 'failed' -Failure 'FreeCAD exit code is unknown.' -ProcessId $process.Id -ExitCode $null -Finished ([datetime]::UtcNow)
        throw "FreeCAD process $($process.Id) exit code is unknown."
    }
    $measured = [int]$measured
    if ($measured -ne 0) {
        Save-SuiteReport -Status 'failed' -Failure "FreeCAD exit code is $measured." -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
        throw "FreeCAD process $($process.Id) exited with code $measured."
    }

    if (-not (Test-Path -LiteralPath $resultPath -PathType Leaf) -or
        (Get-Item -LiteralPath $resultPath).LastWriteTimeUtc -lt $started) {
        $reason = 'The process did not write a fresh result.'
        Save-SuiteReport -Status 'failed' -Failure $reason -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
        throw $reason
    }
    try {
        $result = Get-Content -LiteralPath $resultPath -Raw -Encoding UTF8 | ConvertFrom-Json
    }
    catch {
        $reason = "Result JSON is unreadable: $($_.Exception.Message)"
        Save-SuiteReport -Status 'failed' -Failure $reason -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
        throw $reason
    }
    if ([string]::CompareOrdinal([string]$result.status, 'passed') -ne 0) {
        $reason = "Result status is '$($result.status)'."
        Save-SuiteReport -Status 'failed' -Failure $reason -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
        throw "$reason See $resultPath"
    }
    try {
        $logFailure = Get-UniStationLogFailure -LogPath $logPath
    }
    catch {
        $reason = "Log file is unreadable: $($_.Exception.Message)"
        Save-SuiteReport -Status 'failed' -Failure $reason -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
        throw
    }
    if ($null -ne $logFailure) {
        Save-SuiteReport -Status 'failed' -Failure $logFailure -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
        throw $logFailure
    }
    if ($Suite -eq 'qt') {
        $qtFailure = Get-UniStationQtFailure -Result $result -RequestedFilter $caseFilter
        if ($null -ne $qtFailure) {
            Save-SuiteReport -Status 'failed' -Failure $qtFailure -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
            throw $qtFailure
        }
    }

    Save-SuiteReport -Status 'passed' -Failure $null -ProcessId $process.Id -ExitCode $measured -Finished ([datetime]::UtcNow)
    if ($Suite -eq 'smoke') {
        Write-Output "FreeCAD smoke process: $($process.Id)"
    }
    else {
        Write-Output "Qt input test process: $($process.Id)"
    }
    Write-Output "ExitCode: $measured"
    Write-Output "Runner report: $reportPath"
    if ($Suite -eq 'smoke') {
        Write-Output 'Smoke tests: passed'
    }
    else {
        $result.cases | Select-Object name, status | Format-Table
    }
}
