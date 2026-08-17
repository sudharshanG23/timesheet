param(
    [string]$BindHost = "127.0.0.1",
    [int]$Port = 8000,
    [switch]$Reload
)

$ErrorActionPreference = "Stop"

$backendRoot = Split-Path -Parent $MyInvocation.MyCommand.Path
$venvPython = Join-Path $backendRoot ".venv\Scripts\python.exe"

function Test-SupportedPython {
    param([string]$PythonPath)

    if (-not (Test-Path $PythonPath)) {
        return $false
    }

    try {
        & $PythonPath -c "import sys; raise SystemExit(0 if sys.version_info[:2] in {(3, 11), (3, 12)} else 1)"
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

function Test-BackendModules {
    param([string]$PythonPath)

    try {
        & $PythonPath -c "import slowapi, uvicorn"
        return $LASTEXITCODE -eq 0
    }
    catch {
        return $false
    }
}

$pythonExe = $null

if (Test-SupportedPython $venvPython) {
    $pythonExe = $venvPython
}

if (-not $pythonExe) {
    $localAppData = [Environment]::GetFolderPath("LocalApplicationData")
    $pythonCandidates = @(
        (Join-Path $localAppData "Programs\Python\Python312\python.exe"),
        (Join-Path $localAppData "Programs\Python\Python311\python.exe"),
        "C:\Python312\python.exe",
        "C:\Python311\python.exe",
        "C:\Program Files\Python312\python.exe",
        "C:\Program Files\Python311\python.exe"
    )

    foreach ($candidate in ($pythonCandidates | Select-Object -Unique)) {
        if (Test-SupportedPython $candidate) {
            $pythonExe = $candidate
            break
        }
    }
}

if (-not $pythonExe) {
    $pythonCommand = Get-Command python -ErrorAction SilentlyContinue
    if ($pythonCommand -and (Test-SupportedPython $pythonCommand.Source)) {
        $pythonExe = $pythonCommand.Source
    }
}

if (-not $pythonExe) {
    Write-Error "Python 3.11 or 3.12 was not found. Create backend/.venv or install a supported Python version before starting the API."
}

if (-not (Test-BackendModules $pythonExe)) {
    Write-Host "The backend dependencies are not installed for $pythonExe." -ForegroundColor Yellow
    Write-Host "Install them with:" -ForegroundColor Yellow
    Write-Host "  & `"$pythonExe`" -m pip install -r requirements.txt" -ForegroundColor Yellow
    exit 1
}

$uvicornArgs = @(
    "-m",
    "uvicorn",
    "app.main:app",
    "--host",
    $BindHost,
    "--port",
    $Port.ToString()
)

if ($Reload) {
    $uvicornArgs += "--reload"
}

Push-Location $backendRoot
try {
    & $pythonExe @uvicornArgs
}
finally {
    Pop-Location
}
