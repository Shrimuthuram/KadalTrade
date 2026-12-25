$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$python = Join-Path $root '.venv\Scripts\python.exe'
$backendScript = Join-Path $root 'backend\local_server.py'
$frontend = Join-Path $root 'frontend'
$viteScript = Join-Path $frontend 'node_modules\vite\bin\vite.js'
$frontendEnv = Join-Path $frontend '.env'
$stateDirectory = Join-Path $root '.run'
$statePath = Join-Path $stateDirectory 'processes.json'

if (-not (Test-Path $python)) {
    throw 'Project dependencies are not set up. Run setup.ps1 first.'
}
if (-not (Test-Path $viteScript)) {
    throw 'Vite is not installed. Run setup.ps1 first.'
}

$pythonVersionText = (& $python --version 2>&1).ToString()
if ($pythonVersionText -notmatch 'Python 3\.(1[1-4])') {
    throw "$pythonVersionText is outside the supported Python 3.11-3.14 range. Run setup.ps1 with a supported interpreter."
}
$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
if (-not $nodeCommand) {
    throw 'Node.js was not found on PATH. Install Node.js 20.x or 22+ and reopen PowerShell.'
}
$nodeVersionText = (& $nodeCommand.Source --version).Trim().TrimStart('v')
$nodeVersion = [version]$nodeVersionText
if ($nodeVersion.Major -lt 20 -or $nodeVersion.Major -eq 21) {
    throw "Node.js $nodeVersionText is outside the supported Vite range. Install Node.js 20.x or 22+."
}

& $python -c 'import boto3'
if ($LASTEXITCODE -ne 0) {
    throw 'Python dependencies are missing. Run setup.ps1.'
}

if (-not (Test-Path $frontendEnv)) {
    Copy-Item -LiteralPath (Join-Path $root '.env.example') -Destination $frontendEnv
}
$apiSetting = Get-Content -LiteralPath $frontendEnv | Where-Object { $_ -match '^VITE_API_BASE_URL=' } | Select-Object -First 1
if (-not $apiSetting -or $apiSetting -notmatch '^VITE_API_BASE_URL=https?://(127\.0\.0\.1|localhost):8000/?$') {
    throw 'Local mode requires VITE_API_BASE_URL=http://127.0.0.1:8000 in frontend/.env. This script will not overwrite existing configuration.'
}
if ($env:VITE_API_BASE_URL -and $env:VITE_API_BASE_URL -notmatch '^https?://(127\.0\.0\.1|localhost):8000/?$') {
    throw 'The VITE_API_BASE_URL environment variable overrides frontend/.env with a non-local URL. Clear it in this PowerShell session and retry.'
}

foreach ($port in @(8000, 5173)) {
    $listener = Get-NetTCPConnection -State Listen -LocalPort $port -ErrorAction SilentlyContinue
    if ($listener) {
        throw "Port $port is already in use. Stop the existing project process or choose another port before starting."
    }
}

$backendProcess = $null
$frontendProcess = $null
try {
    Write-Host 'Starting local API...'
    $backendProcess = Start-Process -FilePath $python `
        -ArgumentList ('"' + $backendScript + '"') `
        -WorkingDirectory $root -PassThru

    $apiReady = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $health = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/health' -TimeoutSec 2
            $catches = Invoke-RestMethod -Uri 'http://127.0.0.1:8000/catches' -TimeoutSec 2
            if ($health.status -eq 'ok' -and [int]$catches.count -gt 0) {
                $apiReady = $true
                break
            }
        }
        catch {
            Start-Sleep -Seconds 1
        }
    }
    if (-not $apiReady) {
        throw 'The local API did not become healthy with seeded catch data. Check the backend process window.'
    }

    Write-Host 'Starting Vite frontend...'
    $frontendProcess = Start-Process -FilePath $nodeCommand.Source `
        -ArgumentList ('"' + $viteScript + '" --host 127.0.0.1') `
        -WorkingDirectory $frontend -PassThru

    $frontendReady = $false
    for ($attempt = 0; $attempt -lt 30; $attempt++) {
        try {
            $null = Invoke-WebRequest -UseBasicParsing -Uri 'http://127.0.0.1:5173/' -TimeoutSec 2
            $frontendReady = $true
            break
        }
        catch {
            Start-Sleep -Seconds 1
        }
    }
    if (-not $frontendReady) {
        throw 'The frontend did not become ready. Check the Vite process window.'
    }

    New-Item -ItemType Directory -Path $stateDirectory -Force | Out-Null
    @{
        root = $root
        backendPid = $backendProcess.Id
        frontendPid = $frontendProcess.Id
    } | ConvertTo-Json | Set-Content -LiteralPath $statePath -Encoding ASCII

    Write-Host ''
    Write-Host 'KadalTrade is ready:'
    Write-Host '  Frontend: http://127.0.0.1:5173/'
    Write-Host '  API:      http://127.0.0.1:8000/health'
    Write-Host 'Stop with: powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\stop-project.ps1'
    Write-Host 'Keep this terminal open; Ctrl+C here also stops the two services.'

    try {
        while ((Get-Process -Id $backendProcess.Id -ErrorAction SilentlyContinue) -and
               (Get-Process -Id $frontendProcess.Id -ErrorAction SilentlyContinue)) {
            Start-Sleep -Seconds 2
        }
    }
    finally {
        if (Get-Process -Id $frontendProcess.Id -ErrorAction SilentlyContinue) {
            Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
        }
        if (Get-Process -Id $backendProcess.Id -ErrorAction SilentlyContinue) {
            Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
        }
        if (Test-Path $statePath) {
            Remove-Item -LiteralPath $statePath -Force
        }
    }
}
catch {
    if ($frontendProcess -and (Get-Process -Id $frontendProcess.Id -ErrorAction SilentlyContinue)) {
        Stop-Process -Id $frontendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    if ($backendProcess -and (Get-Process -Id $backendProcess.Id -ErrorAction SilentlyContinue)) {
        Stop-Process -Id $backendProcess.Id -Force -ErrorAction SilentlyContinue
    }
    throw
}
