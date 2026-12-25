$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$statePath = Join-Path $root '.run\processes.json'
if (-not (Test-Path $statePath)) {
    Write-Host 'No startup-script process state found; nothing was stopped.'
    Write-Host 'For manually started services, press Ctrl+C in each service terminal.'
    exit 0
}

$state = Get-Content -LiteralPath $statePath -Raw | ConvertFrom-Json
if ([IO.Path]::GetFullPath([string]$state.root) -ne [IO.Path]::GetFullPath($root)) {
    throw 'The saved process state belongs to a different project path. Refusing to stop processes.'
}

$targets = @(
    @{ Id = [int]$state.backendPid; Marker = 'backend\local_server.py'; Label = 'backend' },
    @{ Id = [int]$state.frontendPid; Marker = 'frontend\node_modules\vite\bin\vite.js'; Label = 'frontend' }
)
$stateSafeToRemove = $true

foreach ($target in $targets) {
    $processInfo = Get-CimInstance Win32_Process -Filter "ProcessId = $($target.Id)" -ErrorAction SilentlyContinue
    if (-not $processInfo) {
        Write-Host "$($target.Label) process is already stopped."
        continue
    }

    $commandLine = [string]$processInfo.CommandLine
    if ($commandLine.IndexOf($root, [StringComparison]::OrdinalIgnoreCase) -lt 0 -or
        $commandLine.IndexOf($target.Marker, [StringComparison]::OrdinalIgnoreCase) -lt 0) {
        Write-Warning "PID $($target.Id) no longer matches the recorded $($target.Label) command; leaving it untouched."
        $stateSafeToRemove = $false
        continue
    }

    Stop-Process -Id $target.Id -Force -ErrorAction SilentlyContinue
    Write-Host "Stopped $($target.Label) process (PID $($target.Id))."
}

if ($stateSafeToRemove) {
    Remove-Item -LiteralPath $statePath -Force
    Write-Host 'KadalTrade local services stopped. In-memory local data is recreated at next backend startup.'
}
else {
    Write-Warning "The process state at $statePath was kept because one PID did not match; review it before retrying."
}
