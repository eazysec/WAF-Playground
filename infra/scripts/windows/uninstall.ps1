#Requires -Version 7.0
# uninstall.ps1 — WAF Playground, hôte Windows
# Supprime la VM et nettoie les règles Windows Firewall.
# Usage : uninstall.ps1 [-VmName <nom>] [-DryRun]
# Codes de retour : 0 = succès (ou déjà absent — idempotent), 1 = échec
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
$LogFile   = Join-Path $LogDir "uninstall-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"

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
    Write-Log "DRY-RUN" "  1. Arrêter la VM '$VmName' si en cours d'exécution"
    Write-Log "DRY-RUN" "  2. Supprimer la VM et ses fichiers associés"
    Write-Log "DRY-RUN" "  3. Supprimer la règle Windows Firewall WAF-Playground-HostOnly-Inbound"
    exit 0
}

# --- Vérification VM ---
$VmInfo = & vboxmanage showvminfo $VmName 2>&1 | Out-String
if ($LASTEXITCODE -ne 0) {
    Write-Log "INFO" "VM '$VmName' introuvable — rien à désinstaller (idempotent)"
} else {
    Write-Host ""
    Write-Host "⚠️  DÉSINSTALLATION : suppression définitive de la VM '$VmName' et de ses fichiers."
    Write-Host "   Cette action est irréversible."
    $resp = Read-Host "Tapez le nom de la VM pour confirmer ('$VmName')"
    if ($resp -ne $VmName) {
        Write-Log "INFO" "Désinstallation annulée par l'utilisateur"
        exit 0
    }

    # Arrêt watchdog
    $WatchdogProcs = Get-Process -Name "pwsh" -ErrorAction SilentlyContinue |
        Where-Object { $_.CommandLine -match "Start-Watchdog" }
    foreach ($p in $WatchdogProcs) {
        $p | Stop-Process -Force
        Write-Log "INFO" "Watchdog (PID $($p.Id)) arrêté"
    }

    # Arrêt VM si en cours
    $StateLine = ($VmInfo -split "`n") | Where-Object { $_ -match "^State:" }
    $State = $StateLine -replace "^State:\s*", ""
    Write-Log "INFO" "État VM : $State"
    if ($State -notmatch "powered off|aborted|saved") {
        Write-Log "INFO" "Arrêt forcé de la VM"
        & vboxmanage controlvm $VmName poweroff 2>&1 | Tee-Object -Append $LogFile
        Start-Sleep -Seconds 3
    }

    # Suppression VM
    Write-Log "INFO" "Suppression de la VM '$VmName' et de ses fichiers"
    & vboxmanage unregistervm $VmName --delete 2>&1 | Tee-Object -Append $LogFile
    Write-Log "INFO" "VM supprimée"
}

# --- Nettoyage règle Firewall ---
$RuleName = "WAF-Playground-HostOnly-Inbound"
$Rule = Get-NetFirewallRule -Name $RuleName -ErrorAction SilentlyContinue
if ($Rule) {
    Remove-NetFirewallRule -Name $RuleName
    Write-Log "INFO" "Règle Windows Firewall supprimée : $RuleName"
} else {
    Write-Log "INFO" "Règle Firewall $RuleName absente — rien à nettoyer"
}

Write-Log "INFO" "Désinstallation terminée."
exit 0
