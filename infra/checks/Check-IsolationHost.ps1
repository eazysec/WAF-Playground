#Requires -Version 7.0
# Check-IsolationHost.ps1 — WAF Playground
# Contrôle d'isolation niveau hôte Windows (via VBoxManage).
# Usage : Check-IsolationHost.ps1 [-VmName <nom>] [-Fixture <fichier>] [-DryRun]
# Codes de retour : 0 = OK, 1 = contrôle échoué, 2 = environnement incompatible
[CmdletBinding()]
param(
    [string]$VmName  = "waf-playground",
    [string]$Fixture = "",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

function Write-Pass   { param($Ctrl, $Detail) Write-Host "[PASS] ${Ctrl} | ${Detail}" }
function Write-Fail   { param($Ctrl, $Observed, $Expected) Write-Error "[FAIL] ${Ctrl} | observé: ${Observed} | attendu: ${Expected}" }
function Write-Skip   { param($Ctrl, $Reason) Write-Host "[SKIP] ${Ctrl} | ${Reason}" }

if ($DryRun) {
    Write-Host "[DRY-RUN] Vérifications prévues :"
    Write-Host "  H-1 : NIC 1 = HostOnly, NIC 2-8 = disabled"
    Write-Host "  H-2 : Aucun adaptateur NAT ni Bridged"
    Write-Host "  H-3 : Forwarding désactivé sur interface VirtualBox host-only"
    Write-Host "  H-4 : État VM documenté"
    Write-Host "  VM cible : $VmName"
    exit 0
}

# --- Vérification de vboxmanage ---
$VBoxManage = Get-Command "vboxmanage" -ErrorAction SilentlyContinue
if (-not $VBoxManage -and -not $Fixture) {
    Write-Error "[ERREUR] vboxmanage introuvable. VirtualBox installé et dans le PATH ?"
    exit 2
}

# --- Lecture des infos VM ---
function Get-VmInfo {
    if ($Fixture) {
        if (-not (Test-Path $Fixture)) {
            Write-Error "[ERREUR] Fixture introuvable : $Fixture"
            exit 2
        }
        return Get-Content $Fixture -Raw
    }
    return & vboxmanage showvminfo $VmName 2>&1 | Out-String
}

$VmInfo = Get-VmInfo
$Fail = $false

# --- H-1 : NIC 1 = HostOnly, NIC 2-8 = disabled ---
$Nic1Line = ($VmInfo -split "`n") | Where-Object { $_ -match "^NIC 1:" }
if ($Nic1Line -match "Host-only") {
    Write-Pass "H-1" "NIC 1 = HostOnly"
} else {
    $Val = if ($Nic1Line) { $Nic1Line.Trim() } else { "(absent)" }
    Write-Fail "H-1" $Val "Host-only Interface"
    $Fail = $true
}

foreach ($i in 2..8) {
    $NicLine = ($VmInfo -split "`n") | Where-Object { $_ -match "^NIC ${i}:" }
    if ($NicLine -match "disabled") {
        Write-Pass "H-1-NIC${i}" "NIC ${i} = disabled"
    } else {
        $Val = if ($NicLine) { $NicLine.Trim() } else { "(absent)" }
        Write-Fail "H-1-NIC${i}" $Val "disabled"
        $Fail = $true
    }
}

# --- H-2 : Aucun adaptateur NAT ni Bridged ---
$NatLines = ($VmInfo -split "`n") | Where-Object { $_ -match "Attachment: NAT" }
$BridgeLines = ($VmInfo -split "`n") | Where-Object { $_ -match "Attachment: Bridged" }

if (-not $NatLines) {
    Write-Pass "H-2-NAT" "Aucun adaptateur NAT détecté"
} else {
    Write-Fail "H-2-NAT" "$($NatLines.Count) adaptateur(s) NAT" "0"
    $Fail = $true
}

if (-not $BridgeLines) {
    Write-Pass "H-2-BRIDGE" "Aucun adaptateur Bridged détecté"
} else {
    Write-Fail "H-2-BRIDGE" "$($BridgeLines.Count) adaptateur(s) Bridged" "0"
    $Fail = $true
}

# --- H-3 : Forwarding désactivé sur l'interface VirtualBox host-only ---
if ($Fixture) {
    Write-Skip "H-3" "mode fixture — contrôle Windows Firewall ignoré"
} else {
    try {
        $VBoxIface = Get-NetIPInterface | Where-Object { $_.InterfaceAlias -match "VirtualBox" }
        if ($VBoxIface) {
            $ForwardingEnabled = $VBoxIface | Where-Object { $_.Forwarding -eq "Enabled" }
            if ($ForwardingEnabled) {
                Write-Fail "H-3" "Forwarding=Enabled sur $($ForwardingEnabled.InterfaceAlias)" "Forwarding=Disabled"
                $Fail = $true
            } else {
                Write-Pass "H-3" "Forwarding=Disabled sur toutes les interfaces VirtualBox"
            }
        } else {
            Write-Skip "H-3" "Aucune interface VirtualBox détectée (VM peut-être à l'arrêt)"
        }
    } catch {
        Write-Warning "[WARN] H-3 | Impossible de vérifier le forwarding réseau : $_"
    }
}

# --- H-4 : État VM documenté ---
$StateLine = ($VmInfo -split "`n") | Where-Object { $_ -match "^State:" }
if ($StateLine) {
    $StateVal = $StateLine -replace "^State:\s*", ""
    Write-Pass "H-4" "État VM : $($StateVal.Trim())"
} else {
    Write-Fail "H-4" "(absent)" "ligne State: présente"
    $Fail = $true
}

# --- Résultat final ---
if (-not $Fail) {
    Write-Host "[OK] Tous les contrôles d'isolation hôte sont PASS."
    exit 0
} else {
    Write-Error "[FAIL] Au moins 1 contrôle d'isolation hôte a échoué."
    exit 1
}
