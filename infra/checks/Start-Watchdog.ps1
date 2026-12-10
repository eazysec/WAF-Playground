#Requires -Version 7.0
# Start-Watchdog.ps1 — WAF Playground
# Surveillance continue de l'isolation hôte (toutes les 30 secondes).
# En cas d'échec de l'isolation : arrêt automatique des conteneurs Docker waf-vulnerable=true.
# Usage : Start-Watchdog.ps1 [-VmName <nom>] [-Fixture <fichier>] [-Interval <secondes>] [-DryRun]
[CmdletBinding()]
param(
    [string]$VmName   = "waf-playground",
    [string]$Fixture  = "",
    [int]   $Interval = 30,
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Continue"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$LogDir    = Join-Path $ScriptDir "..\..\docs\preuves"
$LogFile   = Join-Path $LogDir "watchdog-$(Get-Date -Format 'yyyyMMdd').log"

if (-not (Test-Path $LogDir)) {
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
}

function Write-Log {
    param([string]$Level, [string]$Message)
    $ts  = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
    $line = "$ts [$Level] $Message"
    Write-Host $line
    Add-Content -Path $LogFile -Value $line
}

if ($DryRun) {
    Write-Host "[DRY-RUN] Configuration watchdog :"
    Write-Host "  VM          : $VmName"
    Write-Host "  Intervalle  : ${Interval}s"
    Write-Host "  Fixture     : $(if ($Fixture) { $Fixture } else { 'aucune (vboxmanage réel)' })"
    Write-Host "  Log         : $LogFile"
    Write-Host "  Action      : arrêt des conteneurs waf-vulnerable=true sur échec isolation"
    exit 0
}

function Stop-VulnerableContainers {
    param([string]$Reason)
    if (-not (Get-Command "docker" -ErrorAction SilentlyContinue)) {
        Write-Log "WARN" "docker absent sur l'hôte"
        return
    }
    $containers = docker ps --filter "label=waf-vulnerable=true" --format "{{.Names}}" 2>&1
    if (-not $containers) {
        Write-Log "INFO" "Aucun conteneur waf-vulnerable=true actif"
    } else {
        Write-Log "FAIL-CLOSED" "Arrêt des conteneurs waf-vulnerable=true — raison: $Reason"
        foreach ($name in $containers) {
            $result = docker stop $name 2>&1
            if ($LASTEXITCODE -eq 0) {
                Write-Log "INFO" "Conteneur arrêté : $name"
            } else {
                Write-Log "ERROR" "Échec arrêt conteneur $name : $result"
            }
        }
    }
}

$CheckScript = Join-Path $ScriptDir "Check-IsolationHost.ps1"
if (-not (Test-Path $CheckScript)) {
    Write-Log "ERROR" "Script Check-IsolationHost.ps1 non trouvé : $CheckScript"
    exit 1
}

Write-Log "INFO" "Watchdog démarré | VM: $VmName | intervalle: ${Interval}s | PID: $PID"

# Gestion de l'arrêt propre
$null = Register-EngineEvent -SourceIdentifier ([System.Management.Automation.PsEngineEvent]::Exiting) -Action {
    Write-Log "INFO" "Watchdog arrêté"
}

try {
    while ($true) {
        $FixtureArgs = if ($Fixture) { @("-Fixture", $Fixture) } else { @() }
        $output = & pwsh -NonInteractive -File $CheckScript -VmName $VmName @FixtureArgs 2>&1
        $code   = $LASTEXITCODE

        if ($code -eq 0) {
            Write-Log "PASS" "Isolation OK (cycle)"
        } else {
            Write-Log "FAIL" "Contrôle d'isolation échoué (code $code) — déclenchement fail-closed"
            Write-Log "DETAIL" ($output | Out-String).Trim()
            Stop-VulnerableContainers "Check-IsolationHost code $code"
        }

        Start-Sleep -Seconds $Interval
    }
} catch {
    Write-Log "FAIL-CLOSED" "Watchdog terminé de façon inattendue : $_"
    Stop-VulnerableContainers "watchdog terminé de façon inattendue"
    exit 1
}
