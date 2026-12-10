#Requires -Version 7.0
# start.ps1 — WAF Playground, hôte Windows
# Démarre la VM et vérifie l'isolation avant tout démarrage de composant vulnérable.
# Usage : start.ps1 [-VmName <nom>] [-DryRun]
[CmdletBinding()]
param(
    [string]$VmName = "waf-playground",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InfraDir  = Resolve-Path (Join-Path $ScriptDir "..\..")
$LogDir    = Join-Path $InfraDir "..\..\docs\preuves"
$LogFile   = Join-Path $LogDir "start-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

function Write-Log {
    param([string]$Level, [string]$Message)
    $ts = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
    $line = "$ts [$Level] $Message"
    Write-Host $line
    Add-Content -Path $LogFile -Value $line
}

if ($DryRun) {
    Write-Log "DRY-RUN" "Actions prévues :"
    Write-Log "DRY-RUN" "  1. Vérifier Check-IsolationHost.ps1 → 0"
    Write-Log "DRY-RUN" "  2. Démarrer VM $VmName en mode headless"
    Write-Log "DRY-RUN" "  3. Démarrer watchdog Start-Watchdog.ps1 en arrière-plan"
    exit 0
}

$CheckScript = Join-Path $InfraDir "checks\Check-IsolationHost.ps1"
if (-not (Test-Path $CheckScript)) {
    Write-Log "ERROR" "Check-IsolationHost.ps1 introuvable : $CheckScript"
    exit 1
}

# --- Contrôle d'isolation ---
Write-Log "INFO" "Contrôle d'isolation avant démarrage"
$output = & pwsh -NonInteractive -File $CheckScript -VmName $VmName 2>&1
Write-Log "INFO" ($output | Out-String).Trim()
if ($LASTEXITCODE -ne 0) {
    Write-Log "FAIL" "Isolation non confirmée (code $LASTEXITCODE) — démarrage annulé (fail-closed)"
    exit 1
}
Write-Log "PASS" "Isolation confirmée"

# --- État VM ---
$State = & vboxmanage showvminfo $VmName 2>&1 | Select-String "^State:" | ForEach-Object { $_ -replace "^State:\s*", "" }
Write-Log "INFO" "État VM : $State"
if ($State -match "running") {
    Write-Log "INFO" "VM déjà en cours d'exécution"
    exit 0
}

# --- Démarrage VM ---
Write-Log "INFO" "Démarrage VM '$VmName' en mode headless"
& vboxmanage startvm $VmName --type headless 2>&1 | Tee-Object -Append $LogFile
Write-Log "INFO" "VM démarrée"

# --- Démarrage watchdog ---
$WatchdogScript = Join-Path $InfraDir "checks\Start-Watchdog.ps1"
if (Test-Path $WatchdogScript) {
    Write-Log "INFO" "Démarrage watchdog en arrière-plan (interval: 30s)"
    $WatchdogLog = Join-Path $LogDir "watchdog-$(Get-Date -Format 'yyyyMMdd').log"
    Start-Process pwsh -ArgumentList "-NonInteractive -File `"$WatchdogScript`" -VmName `"$VmName`"" `
        -RedirectStandardOutput $WatchdogLog -WindowStyle Hidden
    Write-Log "INFO" "Watchdog démarré"
} else {
    Write-Log "WARN" "Start-Watchdog.ps1 introuvable : $WatchdogScript"
}

Write-Log "INFO" "VM '$VmName' démarrée. Accès depuis le navigateur hôte : http://192.168.56.x (port défini à partir de LOT-01)"
exit 0
