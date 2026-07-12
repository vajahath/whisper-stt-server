# Whisper STT Server - Startup Script
# First run: creates venv, installs packages, downloads model (~1.6 GB). Takes a few minutes.
# Every run after: starts in seconds.

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ScriptDir

# ── Firewall rule (one-time, requires admin) ──────────────────────────────────
$ruleName = "Whisper STT Server"
$ruleExists = netsh advfirewall firewall show rule name=$ruleName 2>$null
if (-not $ruleExists) {
    $isAdmin = ([Security.Principal.WindowsPrincipal][Security.Principal.WindowsIdentity]::GetCurrent()).IsInRole([Security.Principal.WindowsBuiltInRole]"Administrator")
    if ($isAdmin) {
        netsh advfirewall firewall add rule name=$ruleName dir=in action=allow protocol=TCP localport=8000 | Out-Null
        Write-Host "Firewall rule added." -ForegroundColor Green
    } else {
        Write-Host "NOTE: Run this script as Administrator once to open port 8000 in the firewall." -ForegroundColor Yellow
    }
}

# ── One-time setup ────────────────────────────────────────────────────────────
if (-not (Test-Path "venv")) {
    Write-Host "[1/2] Creating Python virtual environment..." -ForegroundColor Cyan
    python -m venv venv

    Write-Host "[2/2] Installing dependencies..." -ForegroundColor Cyan
    & .\venv\Scripts\python.exe -m pip install --upgrade pip --quiet
    & .\venv\Scripts\python.exe -m pip install -r requirements.txt
    Write-Host "Setup complete." -ForegroundColor Green
}

# ── Activate venv ─────────────────────────────────────────────────────────────
& .\venv\Scripts\Activate.ps1

# ── CUDA DLLs — add cuBLAS to PATH (not bundled by ctranslate2) ──────────────
# ctranslate2 bundles cudnn64_9.dll but not cublas64_12.dll.
# Point this at any folder containing cublas64_12.dll (CUDA toolkit bin/, or a conda env with libcublas).
$env:PATH = "C:\Users\vajuo\miniconda3\envs\facefusion\Library\bin;" + $env:PATH

# ── Configuration ─────────────────────────────────────────────────────────────
# Model options:
#   Systran/faster-whisper-large-v3        <- default: highest accuracy, public
#   Systran/faster-whisper-large-v3-turbo  <- faster, requires HuggingFace login (see README)
$env:WHISPER_MODEL   = "Systran/faster-whisper-large-v3"
$env:WHISPER_DEVICE  = "cuda"
$env:WHISPER_COMPUTE = "float16"
$env:HF_HUB_DISABLE_SYMLINKS_WARNING = "1"

# ── Show network addresses ────────────────────────────────────────────────────
Write-Host ""
Write-Host "==========================================" -ForegroundColor Yellow
Write-Host "  Whisper STT Server  |  port 8000" -ForegroundColor Yellow
Write-Host "  Share one of these URLs with your work machine:" -ForegroundColor Yellow
$upInterfaces = (Get-NetAdapter | Where-Object { $_.Status -eq "Up" }).Name
$ips = (Get-NetIPAddress -AddressFamily IPv4 |
        Where-Object { $_.InterfaceAlias -notlike "*Loopback*" -and
                       $_.IPAddress -notlike "169.*" -and
                       $_.InterfaceAlias -in $upInterfaces }).IPAddress
foreach ($ip in $ips) {
    Write-Host "    http://${ip}:8000" -ForegroundColor Green
}
Write-Host "  Health check : http://localhost:8000/health" -ForegroundColor Cyan
Write-Host "  API docs     : http://localhost:8000/docs" -ForegroundColor Cyan
Write-Host "==========================================" -ForegroundColor Yellow
Write-Host ""
Write-Host "Model will be downloaded on first run (~1.6 GB). Please wait..." -ForegroundColor Gray
Write-Host ""

# ── Start server ──────────────────────────────────────────────────────────────
python server.py
