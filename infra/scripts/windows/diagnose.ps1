#Requires -Version 7.0
# diagnose.ps1 — WAF Playground, hôte Windows
# Diagnostique l'environnement et identifie les problèmes courants.
# Usage : diagnose.ps1 [-VmName <nom>]
# Codes de retour : 0 = pas de problème bloquant, 1 = au moins un problème bloquant
[CmdletBinding()]
param(
    [string]$VmName = "waf-playground"
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "SilentlyContinue"

$Fail = $false
$Warn = $false

function Write-Check {
    param([string]$Label, [string]$Status, [string]$Detail)
    switch ($Status) {
        "PASS" { Write-Host "[PASS] $Label | $Detail" }
        "WARN" { Write-Host "[WARN] $Label | $Detail"; $script:Warn = $true }
        "FAIL" { Write-Host "[FAIL] $Label | $Detail"; $script:Fail = $true }
    }
}

Write-Host "=== Diagnostic WAF Playground — $(Get-Date -Format 'yyyy-MM-ddTHH:mm:sszzz') ==="
Write-Host ""

# --- VirtualBox ---
Write-Host "--- VirtualBox ---"
$VBox = Get-Command "vboxmanage" -ErrorAction SilentlyContinue
if ($VBox) {
    $Ver = & vboxmanage --version 2>&1
    if ($Ver -match "^7\.") {
        Write-Check "VirtualBox version" "PASS" $Ver
    } else {
        Write-Check "VirtualBox version" "WARN" "$Ver (7.x recommandé)"
    }
} else {
    Write-Check "VirtualBox installé" "FAIL" "vboxmanage introuvable. Installer VirtualBox 7.x et vérifier le PATH."
}

# --- Hyper-V ---
Write-Host ""
Write-Host "--- Hyper-V / VBS ---"
try {
    $HV = Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -ErrorAction SilentlyContinue
    if ($HV) {
        if ($HV.State -eq "Enabled") {
            Write-Check "Hyper-V" "WARN" "Actif — VirtualBox 7.0+ fonctionne via backend Hyper-V (performances réduites)"
        } else {
            Write-Check "Hyper-V" "PASS" "Inactif"
        }
    }
} catch { Write-Check "Hyper-V" "WARN" "Impossible de vérifier l'état Hyper-V" }

try {
    $VBS = Get-CimInstance -ClassName Win32_DeviceGuard -ErrorAction SilentlyContinue
    if ($VBS -and $VBS.VirtualizationBasedSecurityStatus -gt 0) {
        Write-Check "VBS / Core Isolation" "WARN" "Actif — NE PAS désactiver. VirtualBox 7.0+ fonctionne via backend Hyper-V."
    } else {
        Write-Check "VBS / Core Isolation" "PASS" "Inactif ou non détecté"
    }
} catch { Write-Check "VBS" "WARN" "Impossible de vérifier l'état VBS" }

# --- PowerShell 7+ ---
Write-Host ""
Write-Host "--- PowerShell ---"
if ($PSVersionTable.PSVersion.Major -ge 7) {
    Write-Check "PowerShell 7+" "PASS" "Version $($PSVersionTable.PSVersion)"
} else {
    Write-Check "PowerShell 7+" "FAIL" "Version $($PSVersionTable.PSVersion) — installer pwsh 7+"
}

# --- Windows Firewall ---
Write-Host ""
Write-Host "--- Windows Firewall ---"
$Profiles = Get-NetFirewallProfile | Select-Object Name, Enabled
foreach ($p in $Profiles) {
    if ($p.Enabled) {
        Write-Check "Firewall $($p.Name)" "PASS" "Actif (attendu)"
    } else {
        Write-Check "Firewall $($p.Name)" "WARN" "Inactif — NE PAS désactiver"
    }
}

$RuleName = "WAF-Playground-HostOnly-Inbound"
$Rule = Get-NetFirewallRule -Name $RuleName -ErrorAction SilentlyContinue
if ($Rule) {
    Write-Check "Règle Firewall WAF-Playground" "PASS" "Présente"
} else {
    Write-Check "Règle Firewall WAF-Playground" "WARN" "Absente — exécuter setup.ps1"
}

# --- Réseau host-only ---
Write-Host ""
Write-Host "--- Réseau host-only ---"
$VBoxIface = Get-NetIPInterface | Where-Object { $_.InterfaceAlias -match "VirtualBox" }
if ($VBoxIface) {
    $IP = (Get-NetIPAddress -InterfaceAlias $VBoxIface[0].InterfaceAlias -AddressFamily IPv4 -ErrorAction SilentlyContinue).IPAddress
    Write-Check "Interface VirtualBox host-only" "PASS" "Présente — IP : $IP"
    if ($VBoxIface | Where-Object { $_.Forwarding -eq "Enabled" }) {
        Write-Check "Forwarding host-only" "FAIL" "Forwarding=Enabled sur interface VirtualBox — doit être Disabled"
    } else {
        Write-Check "Forwarding host-only" "PASS" "Forwarding=Disabled"
    }
} else {
    Write-Check "Interface VirtualBox host-only" "WARN" "Absente — VM peut-être à l'arrêt ou pas encore créée"
}

# --- VM ---
Write-Host ""
Write-Host "--- VM '$VmName' ---"
if ($VBox) {
    $VmInfo = & vboxmanage showvminfo $VmName 2>&1 | Out-String
    if ($LASTEXITCODE -eq 0) {
        $StateLine = ($VmInfo -split "`n") | Where-Object { $_ -match "^State:" }
        $State     = $StateLine -replace "^State:\s*", ""
        $Nic1Line  = ($VmInfo -split "`n") | Where-Object { $_ -match "^NIC 1:" }
        Write-Check "VM présente" "PASS" "État : $($State.Trim())"
        if ($Nic1Line -match "Host-only") {
            Write-Check "NIC 1" "PASS" "HostOnly"
        } else {
            Write-Check "NIC 1" "FAIL" "$($Nic1Line.Trim()) — attendu: HostOnly"
        }
    } else {
        Write-Check "VM '$VmName'" "WARN" "Introuvable — pas encore créée ou nom différent"
    }
}

# --- Résultat ---
Write-Host ""
Write-Host "========================================"
if ($Fail) {
    Write-Host "[FAIL] Des problèmes bloquants ont été détectés — voir ci-dessus."
    exit 1
} elseif ($Warn) {
    Write-Host "[WARN] Des avertissements ont été relevés — voir ci-dessus."
    exit 0
} else {
    Write-Host "[OK] Aucun problème détecté."
    exit 0
}
