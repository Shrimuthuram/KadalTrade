$ErrorActionPreference = 'Stop'

$root = $PSScriptRoot
$venvPython = Join-Path $root '.venv\Scripts\python.exe'
$requirements = Join-Path $root 'backend\requirements.txt'
$frontend = Join-Path $root 'frontend'
$frontendEnv = Join-Path $frontend '.env'
$envTemplate = Join-Path $root '.env.example'

if (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) {
    throw 'Python Launcher (py.exe) was not found. Install Python 3.11-3.14 with the launcher, then rerun setup.ps1.'
}

if (-not (Test-Path $venvPython)) {
    $selectedPython = $null
    foreach ($candidate in @('3.11', '3.14', '3.13', '3.12')) {
        & py.exe "-$candidate" --version *> $null
        if ($LASTEXITCODE -eq 0) {
            $selectedPython = $candidate
            break
        }
    }

    if (-not $selectedPython) {
        throw 'No supported Python 3.11-3.14 interpreter was found. Install one, then rerun setup.ps1.'
    }

    Write-Host "Creating .venv with Python $selectedPython..."
    & py.exe "-$selectedPython" -m venv (Join-Path $root '.venv')
    if ($LASTEXITCODE -ne 0) {
        throw 'Could not create .venv. Check the Python installation and rerun setup.ps1.'
    }
}

$pythonVersionText = (& $venvPython --version 2>&1).ToString()
if ($pythonVersionText -notmatch 'Python (\d+)\.(\d+)') {
    throw "Could not read the virtual environment Python version: $pythonVersionText"
}
$pythonMajor = [int]$Matches[1]
$pythonMinor = [int]$Matches[2]
if ($pythonMajor -ne 3 -or $pythonMinor -lt 11 -or $pythonMinor -gt 14) {
    throw "$pythonVersionText is outside the supported Python 3.11-3.14 range. Rename .venv and rerun setup.ps1 with a supported interpreter."
}

$nodeCommand = Get-Command node.exe -ErrorAction SilentlyContinue
$npmCommand = Get-Command npm.cmd -ErrorAction SilentlyContinue
if (-not $nodeCommand -or -not $npmCommand) {
    throw 'Node.js 20.x or 22+ and npm 10+ are required. Install Node.js LTS, reopen PowerShell, and rerun setup.ps1.'
}
$nodeVersionText = (& $nodeCommand.Source --version).Trim().TrimStart('v')
$nodeVersion = [version]$nodeVersionText
if ($nodeVersion.Major -lt 20 -or $nodeVersion.Major -eq 21) {
    throw "Node.js $nodeVersionText is outside the supported Vite range. Install Node.js 20.x or 22+."
}
$npmVersionText = (& $npmCommand.Source --version).Trim()
if ([version]$npmVersionText -lt [version]'10.0') {
    throw "npm $npmVersionText is too old. Install Node.js 20.x or 22+, which includes npm 10+."
}

Write-Host 'Installing pinned Python dependencies...'
& $venvPython -m pip install -r $requirements
if ($LASTEXITCODE -ne 0) {
    throw 'Python dependency installation failed. See the pip error above.'
}

Write-Host 'Installing frontend dependencies from package-lock.json...'
Push-Location $frontend
try {
    & $npmCommand.Source ci
    if ($LASTEXITCODE -ne 0) {
        throw 'npm ci failed. See the npm error above.'
    }
}
finally {
    Pop-Location
}

if (-not (Test-Path $frontendEnv)) {
    Copy-Item -LiteralPath $envTemplate -Destination $frontendEnv
    Write-Host 'Created frontend/.env from .env.example.'
}
else {
    Write-Host 'Kept existing frontend/.env unchanged.'
}

Write-Host "Setup complete. Python: $pythonVersionText; Node.js: v$nodeVersionText; npm: $npmVersionText."
Write-Host 'Start the app with: powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\start-project.ps1'
