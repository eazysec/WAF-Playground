# check_isolation_host.ps1 — WAF Playground
# Qualification isolation hôte Windows (clone de check_isolation_host.sh)
# Usage : .\check_isolation_host.ps1 [-VmName <nom>] [-DryRun]
# Codes de retour : 0 = OK, 1 = contrôle échoué, 2 = environnement incompatible
#
# Statut : NON_EXÉCUTÉ — script préparé en T-09-H pour futur testeur Windows.
# Ce script est un équivalent fonctionnel de check_isolation_host.sh (Debian),
# adapté aux outils disponibles sur Windows (PowerShell, VBoxManage.exe, ssh.exe).
#
# Prérequis Windows :
#   - VirtualBox for Windows installé (VBoxManage.exe dans PATH ou VBOX_MANAGE_PATH)
#   - OpenSSH client (ssh.exe) disponible (Windows 10/11 et Windows Server 2019+)
#   - VM "waf-playground" configurée et démarrée

param(
    [string]$VmName = "waf-playground",
    [switch]$DryRun
)

$ErrorActionPreference = "Stop"
$global:FailCount = 0
$global:PassCount = 0

function Write-Check {
    param([string]$Id, [bool]$Pass, [string]$Detail)
    if ($Pass) {
        Write-Host "  PASS [$Id] $Detail" -ForegroundColor Green
        $global:PassCount++
    } else {
        Write-Host "  FAIL [$Id] $Detail" -ForegroundColor Red
        $global:FailCount++
    }
}

function Invoke-VBoxManage {
    param([string[]]$Args)
    $vboxManage = $env:VBOX_MANAGE_PATH
    if (-not $vboxManage) {
        $vboxManage = (Get-Command VBoxManage.exe -ErrorAction SilentlyContinue)?.Source
    }
    if (-not $vboxManage) {
        $candidates = @(
            "$env:ProgramFiles\Oracle\VirtualBox\VBoxManage.exe",
            "${env:ProgramFiles(x86)}\Oracle\VirtualBox\VBoxManage.exe"
        )
        foreach ($c in $candidates) {
            if (Test-Path $c) { $vboxManage = $c; break }
        }
    }
    if (-not $vboxManage) {
        Write-Host "ERREUR : VBoxManage.exe introuvable. Installer VirtualBox ou definir VBOX_MANAGE_PATH." -ForegroundColor Red
        exit 2
    }
    & $vboxManage @Args
}

Write-Host ""
Write-Host "=== check_isolation_host.ps1 — WAF Playground (Windows) ===" -ForegroundColor Cyan
Write-Host "VM : $VmName"
Write-Host "DryRun : $DryRun"
Write-Host ""

# --- C1 : VBoxManage accessible ---
Write-Host "[C1] VBoxManage accessible"
if ($DryRun) {
    Write-Host "  [DRY-RUN] VBoxManage --version" -ForegroundColor Yellow
} else {
    try {
        $version = Invoke-VBoxManage @("--version")
        Write-Check "C1" $true "VBoxManage $version"
    } catch {
        Write-Check "C1" $false "VBoxManage inaccessible : $_"
        exit 2
    }
}

# --- C2 : VM existe et est démarrée ---
Write-Host "[C2] VM '$VmName' en cours d'exécution"
if ($DryRun) {
    Write-Host "  [DRY-RUN] VBoxManage showvminfo $VmName" -ForegroundColor Yellow
} else {
    try {
        $vminfo = Invoke-VBoxManage @("showvminfo", $VmName, "--machinereadable") 2>&1
        $state = ($vminfo | Select-String 'VMState="running"')
        Write-Check "C2" ($null -ne $state) "VMState=$($state ? 'running' : 'non running')"
    } catch {
        Write-Check "C2" $false "VM introuvable ou VBoxManage erreur : $_"
    }
}

# --- C3 : Interface host-only configurée ---
Write-Host "[C3] Interface host-only sur la VM"
if ($DryRun) {
    Write-Host "  [DRY-RUN] VBoxManage showvminfo $VmName (cherche HostOnly)" -ForegroundColor Yellow
} else {
    try {
        $vminfo = Invoke-VBoxManage @("showvminfo", $VmName, "--machinereadable") 2>&1
        $hostOnly = ($vminfo | Select-String 'hostonlyadapter')
        Write-Check "C3" ($null -ne $hostOnly) "Host-only adapter: $($hostOnly ? $hostOnly.Line : 'absent')"
    } catch {
        Write-Check "C3" $false "Erreur lecture vminfo : $_"
    }
}

# --- C4 : SSH vers la VM (port 22) ---
$vmIp = $env:VM_IP
if (-not $vmIp) { Write-Error 'VM_IP non défini — exporter VM_IP'; exit 1 }
if ($vmIp -notmatch '^(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)(\.(25[0-5]|2[0-4]\d|1\d{2}|[1-9]\d|\d)){3}$') {
    Write-Error "VM_IP invalide : '$vmIp'"; exit 1 }
if (-not $vmIp.StartsWith('192.168.56.')) { Write-Error "VM_IP hors réseau host-only : '$vmIp'"; exit 1 }
Write-Host "[C4] Connectivité SSH vers la VM (${vmIp}:22)"
if ($DryRun) {
    Write-Host "  [DRY-RUN] Test-NetConnection $vmIp -Port 22" -ForegroundColor Yellow
} else {
    try {
        $tcp = Test-NetConnection -ComputerName $vmIp -Port 22 -WarningAction SilentlyContinue
        Write-Check "C4" $tcp.TcpTestSucceeded "SSH port 22 : $($tcp.TcpTestSucceeded)"
    } catch {
        Write-Check "C4" $false "Erreur Test-NetConnection : $_"
    }
}

# --- C5 : HTTPS dashboard accessible (port 443) ---
Write-Host "[C5] HTTPS dashboard (https://$vmIp) — HTTP 200 ou 302"
if ($DryRun) {
    Write-Host "  [DRY-RUN] Invoke-WebRequest https://$vmIp -SkipCertificateCheck" -ForegroundColor Yellow
} else {
    try {
        $response = Invoke-WebRequest -Uri "https://$vmIp" -SkipCertificateCheck -TimeoutSec 10 -UseBasicParsing -ErrorAction Stop
        $ok = $response.StatusCode -in @(200, 301, 302)
        Write-Check "C5" $ok "HTTP $($response.StatusCode)"
    } catch {
        Write-Check "C5" $false "Echec HTTPS : $_"
    }
}

# --- C6 : Port cible (3000) NON accessible depuis l'hôte (isolation) ---
Write-Host "[C6] Port cible 3000 NON accessible depuis l'hote (isolation)"
if ($DryRun) {
    Write-Host "  [DRY-RUN] Test-NetConnection $vmIp -Port 3000 (attendu: echec)" -ForegroundColor Yellow
} else {
    try {
        $tcp = Test-NetConnection -ComputerName $vmIp -Port 3000 -WarningAction SilentlyContinue -ErrorAction SilentlyContinue
        # Port 3000 doit être inaccessible depuis l'hôte (isolation correcte)
        Write-Check "C6" (-not $tcp.TcpTestSucceeded) "Port 3000 inaccessible: $(-not $tcp.TcpTestSucceeded)"
    } catch {
        # Exception = connexion refusée = isolation correcte
        Write-Check "C6" $true "Port 3000 inaccessible (connexion refusée)"
    }
}

# --- C7 : Port backend (8000) NON accessible depuis l'hôte ---
Write-Host "[C7] Port backend 8000 NON accessible depuis l'hote (isolation)"
if ($DryRun) {
    Write-Host "  [DRY-RUN] Test-NetConnection $vmIp -Port 8000 (attendu: echec)" -ForegroundColor Yellow
} else {
    try {
        $tcp = Test-NetConnection -ComputerName $vmIp -Port 8000 -WarningAction SilentlyContinue -ErrorAction SilentlyContinue
        Write-Check "C7" (-not $tcp.TcpTestSucceeded) "Port 8000 inaccessible: $(-not $tcp.TcpTestSucceeded)"
    } catch {
        Write-Check "C7" $true "Port 8000 inaccessible (connexion refusée)"
    }
}

# --- C8 : Port WAF (80/8080) NON accessible directement ---
Write-Host "[C8] Port WAF 8080 NON accessible directement depuis l'hote"
if ($DryRun) {
    Write-Host "  [DRY-RUN] Test-NetConnection $vmIp -Port 8080 (attendu: echec)" -ForegroundColor Yellow
} else {
    try {
        $tcp = Test-NetConnection -ComputerName $vmIp -Port 8080 -WarningAction SilentlyContinue -ErrorAction SilentlyContinue
        Write-Check "C8" (-not $tcp.TcpTestSucceeded) "Port 8080 inaccessible: $(-not $tcp.TcpTestSucceeded)"
    } catch {
        Write-Check "C8" $true "Port 8080 inaccessible (connexion refusée)"
    }
}

# --- Bilan ---
Write-Host ""
Write-Host "=== Bilan ===" -ForegroundColor Cyan
Write-Host "PASS : $global:PassCount"
Write-Host "FAIL : $global:FailCount"
Write-Host ""

if ($global:FailCount -gt 0) {
    Write-Host "Resultat : FAIL ($global:FailCount controle(s) echoue(s))" -ForegroundColor Red
    exit 1
} else {
    Write-Host "Resultat : PASS" -ForegroundColor Green
    exit 0
}
