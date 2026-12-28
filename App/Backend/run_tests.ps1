# Backend Test Runner
param([switch]$Quick, [switch]$Coverage, [switch]$Verbose, [string]$TestFile = "")

function Write-Success { Write-Host $args -ForegroundColor Green }
function Write-Info { Write-Host $args -ForegroundColor Cyan }
function Write-Warning { Write-Host $args -ForegroundColor Yellow }
function Write-Error { Write-Host $args -ForegroundColor Red }

Write-Info "Backend Test Runner - AdventskalenderTombola"
Write-Host ""

# Security Check: Warn about automatic dependency installation
if (-not (Test-Path "venv\Scripts\Activate.ps1")) {
    Write-Warning "Virtual Environment nicht gefunden."
    Write-Warning "Abhängigkeiten werden automatisch installiert."
    Write-Warning "Stellen Sie sicher, dass requirements.txt vertrauenswürdig ist!"
    
    $installDeps = Read-Host "Abhängigkeiten automatisch installieren? (j/n)"
    if ($installDeps -ne 'j' -and $installDeps -ne 'J') {
        Write-Error "Abbruch: Abhängigkeiten müssen manuell installiert werden."
        exit 1
    }
}

Write-Info "Activating Virtual Environment..."
& ".\venv\Scripts\Activate.ps1"

# Cleanup handler: deactivate venv on exit
$originalErrorActionPreference = $ErrorActionPreference
$ErrorActionPreference = "SilentlyContinue"

# Register cleanup on exit
function Cleanup-Venv {
    if ($env:VIRTUAL_ENV) {
        & ".\venv\Scripts\Deactivate.ps1" 2>$null
    }
}

# Ensure cleanup runs on exit
$null = Register-EngineEvent -SourceIdentifier PowerShell.Exiting -Action { Cleanup-Venv }

$ErrorActionPreference = $originalErrorActionPreference

Write-Info "Checking Dependencies..."
if (-not (python -c "import pytest" 2>$null)) {
    Write-Warning "Installing Dependencies..."
    
    # Security: Check if requirements-dev.txt exists and is not empty
    if (-not (Test-Path "requirements-dev.txt")) {
        Write-Error "requirements-dev.txt nicht gefunden!"
        exit 1
    }

    $reqContent = Get-Content "requirements-dev.txt" -Raw
    if ([string]::IsNullOrWhiteSpace($reqContent)) {
        Write-Error "requirements-dev.txt ist leer!"
        exit 1
    }

    Write-Info "Installing from requirements-dev.txt..."
    pip install -r requirements-dev.txt

    Write-Success "Dependencies installed successfully"
}
else {
    Write-Success "Dependencies already installed"
}

$env:PYTHONPATH = "$PWD"
$env:FLASK_ENV = "testing"
$env:SECRET_KEY = "test-secret-key"
$env:JWT_SECRET_KEY = "test-jwt-secret-key"

$cmd = "pytest"
if ($TestFile) { $cmd += " $TestFile" } else { $cmd += " app\" }
if ($Verbose) { $cmd += " -v -s" } else { $cmd += " -v" }
if ($Coverage -or (-not $Quick)) { $cmd += " --cov=app --cov-report=term --cov-report=xml --cov-report=html" }

Write-Info "Running: $cmd"
Write-Host ""
Invoke-Expression $cmd
$exitCode = $LASTEXITCODE

Write-Host ""
if ($exitCode -eq 0) {
    Write-Success "All tests passed!"
}
else {
    Write-Host "Tests failed!" -ForegroundColor Red
}

exit $exitCode
