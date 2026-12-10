#Requires -Version 7.0
# stop.ps1 — WAF Playground, hôte Windows
# Arrête proprement la VM (conteneurs d'abord, puis VM).
# Usage : stop.ps1 [-VmName <nom>] [-Force] [-DryRun]
[CmdletBinding()]
param(
    [string]$VmName = "waf-playground",
    [switch]$Force,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InfraDir  = Resolve-Path (Join-Path $ScriptDir "..\..")
$LogDir    = Join-Path $InfraDir "..\..\docs\preuves"
$LogFile   = Join-Path $LogDir "stop-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"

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
    Write-Log "DRY-RUN" "  1. Arrêter les processus watchdog Start-Watchdog.ps1"
    Write-Log "DRY-RUN" "  2. Arrêter les conteneurs Docker waf-vulnerable=true"
    Write-Log "DRY-RUN" "  3. Arrêter la VM $VmName (acpipowerbutton)"
    exit 0
}

# --- Arrêt watchdog ---
$WatchdogProcs = Get-Process -Name "pwsh" -ErrorAction SilentlyContinue |
    Where-Object { $_.CommandLine -match "Start-Watchdog" }
foreach ($p in $WatchdogProcs) {
    $p | Stop-Process -Force
    Write-Log "INFO" "Watchdog (PID $($p.Id)) arrêté"
}

# --- Arrêt des conteneurs vulnérables ---
if (Get-Command "docker" -ErrorAction SilentlyContinue) {
    $containers = docker ps --filter "label=waf-vulnerable=true" --format "{{.Names}}" 2>&1
    if ($containers) {
        Write-Log "INFO" "Arrêt des conteneurs waf-vulnerable=true"
        foreach ($c in $containers) { docker stop $c 2>&1 | Tee-Object -Append $LogFile }
    }
}

# --- État VM ---
$StateRaw = & vboxmanage showvminfo $VmName 2>&1 | Out-String
$StateLine = ($StateRaw -split "`n") | Where-Object { $_ -match "^State:" }
$State = $StateLine -replace "^State:\s*", ""
Write-Log "INFO" "État VM avant arrêt : $State"

if ($State -match "powered off|aborted|saved") {
    Write-Log "INFO" "VM '$VmName' déjà à l'arrêt"
    exit 0
}

# --- Arrêt propre ---
Write-Log "INFO" "Arrêt propre VM '$VmName' (acpipowerbutton)"
& vboxmanage controlvm $VmName acpipowerbutton 2>&1 | Tee-Object -Append $LogFile

for ($i = 1; $i -le 12; $i++) {
    Start-Sleep -Seconds 5
    $NewState = (& vboxmanage showvminfo $VmName 2>&1 | Select-String "^State:") -replace "^State:\s*", ""
    if ($NewState -match "powered off|aborted") {
        Write-Log "INFO" "VM arrêtée (état : $NewState)"
        exit 0
    }
    Write-Log "INFO" "Attente arrêt VM... ($i/12 — état: $NewState)"
}

if ($Force) {
    Write-Log "WARN" "Arrêt propre échoué — arrêt forcé (poweroff)"
    & vboxmanage controlvm $VmName poweroff 2>&1 | Tee-Object -Append $LogFile
    Write-Log "INFO" "VM arrêtée de force"
    exit 0
}

Write-Log "ERROR" "VM non arrêtée après 60s. Utilisez -Force pour forcer l'arrêt."
exit 1
