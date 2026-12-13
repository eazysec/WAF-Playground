#Requires -Version 7.0
# setup.ps1 — WAF Playground, hôte Windows — Phase DEPLOY (D-19)
# Crée et configure la VM VirtualBox avec isolation stricte.
# Prérequis : bundle offline préparé (phase BUILD — voir offline/README.md).
# Usage : setup.ps1 [-VmName <nom>] [-Profile <minimal|recommande|confort>] [-DryRun]
# Codes de retour : 0 = succès, 1 = échec, 2 = environnement incompatible
[CmdletBinding()]
param(
    [string]$VmName  = "waf-playground",
    [ValidateSet("minimal","recommande","confort")]
    [string]$Profile = "recommande",
    [switch]$DryRun
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$InfraDir  = Resolve-Path (Join-Path $ScriptDir "..\..")
$LogDir    = Join-Path $InfraDir "..\..\docs\preuves"
$LogFile   = Join-Path $LogDir "setup-$(Get-Date -Format 'yyyyMMdd-HHmmss').log"

# Profils de ressources (D-13)
$Profiles = @{
    minimal    = @{ Cpus = 2; RamMb = 4096;  DiskMb = 40960  }
    recommande = @{ Cpus = 4; RamMb = 8192;  DiskMb = 61440  }
    confort    = @{ Cpus = 8; RamMb = 16384; DiskMb = 102400 }
}

$Cfg = $Profiles[$Profile]

New-Item -ItemType Directory -Path $LogDir -Force | Out-Null

function Write-Log {
    param([string]$Level, [string]$Message)
    $ts   = (Get-Date).ToString("yyyy-MM-ddTHH:mm:sszzz")
    $line = "$ts [$Level] $Message"
    Write-Host $line
    Add-Content -Path $LogFile -Value $line
}

function Confirm-Action {
    param([string]$Question)
    if ($DryRun) { Write-Log "DRY-RUN" "${Question} → non exécuté"; return $false }
    Write-Host ""
    Write-Host "⚠️  Action réseau : $Question"
    $resp = Read-Host "Confirmer ? [o/N]"
    return ($resp -match "^[oO]$")
}

if ($DryRun) {
    Write-Log "DRY-RUN" "Actions prévues :"
    Write-Log "DRY-RUN" "  1. Créer réseau host-only vboxnet0 si absent"
    Write-Log "DRY-RUN" "  2. Créer VM $VmName ($($Cfg.Cpus) vCPU, $($Cfg.RamMb) Mo, $($Cfg.DiskMb) Mo)"
    Write-Log "DRY-RUN" "  3. Attacher 1 seul adaptateur HostOnly (vboxnet0)"
    Write-Log "DRY-RUN" "  4. Désactiver USB, clipboard, dossiers partagés"
    Write-Log "DRY-RUN" "  5. Exécuter Check-IsolationHost.ps1 → 0"
    exit 0
}

# --- Vérifications préalables ---
Write-Log "INFO" "État de l'environnement avant configuration"
Write-Log "INFO" "  Profil : $Profile ($($Cfg.Cpus) vCPU, $($Cfg.RamMb) Mo RAM, $($Cfg.DiskMb) Mo disque)"
Write-Log "INFO" "  Nom VM : $VmName"

$VBoxManage = Get-Command "vboxmanage" -ErrorAction SilentlyContinue
if (-not $VBoxManage) {
    Write-Log "ERROR" "vboxmanage introuvable. Installez VirtualBox 7.x et vérifiez le PATH."
    exit 2
}
$VBoxVer = & vboxmanage --version 2>&1
Write-Log "INFO" "  VirtualBox : $VBoxVer"

# Compatibilité Hyper-V
try {
    $HyperV = Get-WindowsOptionalFeature -Online -FeatureName Microsoft-Hyper-V -ErrorAction SilentlyContinue
    if ($HyperV -and $HyperV.State -eq "Enabled") {
        Write-Log "INFO" "  Hyper-V : actif — VirtualBox 7.x fonctionne en mode Hyper-V (performances réduites)"
    }
} catch { Write-Log "WARN" "  Impossible de vérifier l'état Hyper-V" }

# VM déjà existante
$Existing = & vboxmanage showvminfo $VmName 2>&1
if ($LASTEXITCODE -eq 0) {
    Write-Log "WARN" "La VM '$VmName' existe déjà. Pour réinstaller : exécutez uninstall.ps1 puis setup.ps1"
    exit 1
}

# --- Réseau host-only ---
$HostOnlyIfs = & vboxmanage list hostonlyifs 2>&1 | Out-String
if ($HostOnlyIfs -notmatch "vboxnet0") {
    Write-Log "INFO" "Interface vboxnet0 absente — État: à créer → Cible: 192.168.56.0/24"
    if (Confirm-Action "Créer l'interface host-only vboxnet0 (192.168.56.0/24)") {
        & vboxmanage hostonlyif create 2>&1 | Tee-Object -Append $LogFile
        & vboxmanage hostonlyif ipconfig vboxnet0 --ip 192.168.56.1 --netmask 255.255.255.0 2>&1 | Tee-Object -Append $LogFile
        Write-Log "INFO" "Interface vboxnet0 créée : 192.168.56.1/24"
    }
} else {
    Write-Log "INFO" "Interface vboxnet0 déjà présente"
}

# --- Création VM ---
Write-Log "INFO" "Création VM '$VmName'"
& vboxmanage createvm --name $VmName --ostype "Ubuntu_64" --register 2>&1 | Tee-Object -Append $LogFile

& vboxmanage modifyvm $VmName `
    --cpus $Cfg.Cpus `
    --memory $Cfg.RamMb `
    --vram 16 `
    --acpi on `
    --ioapic on `
    --hwvirtex on `
    --nested-hw-virt off `
    --audio-driver none `
    --clipboard-mode disabled `
    --draganddrop disabled `
    --usb off `
    --rtcuseutc on 2>&1 | Tee-Object -Append $LogFile

Write-Log "INFO" "Ressources configurées : $($Cfg.Cpus) vCPU, $($Cfg.RamMb) Mo"

# Réseau : 1 seul adaptateur HostOnly
& vboxmanage modifyvm $VmName `
    --nic1 hostonly --hostonlyadapter1 vboxnet0 `
    --nic2 none --nic3 none --nic4 none 2>&1 | Tee-Object -Append $LogFile
Write-Log "INFO" "Réseau : NIC 1 = HostOnly (vboxnet0), NIC 2-4 = none"

# Disque
$SysProp   = & vboxmanage list systemproperties 2>&1 | Out-String
$BaseFolder = ($SysProp -split "`n" | Where-Object { $_ -match "Default machine folder" }) -replace ".*:\s*", ""
$DiskPath  = Join-Path $BaseFolder.Trim() "$VmName\$VmName.vdi"

& vboxmanage createmedium disk --filename $DiskPath --size $Cfg.DiskMb --format VDI --variant Standard 2>&1 | Tee-Object -Append $LogFile
& vboxmanage storagectl $VmName --name "SATA" --add sata --bootable on 2>&1 | Tee-Object -Append $LogFile
& vboxmanage storageattach $VmName --storagectl "SATA" --port 0 --device 0 --type hdd --medium $DiskPath 2>&1 | Tee-Object -Append $LogFile
& vboxmanage storagectl $VmName --name "IDE Controller" --add ide 2>&1 | Tee-Object -Append $LogFile
& vboxmanage modifyvm $VmName --boot1 dvd --boot2 disk --boot3 none 2>&1 | Tee-Object -Append $LogFile
Write-Log "INFO" "Disque créé : $DiskPath ($($Cfg.DiskMb) Mo)"

# --- Vérification Windows Firewall ---
Write-Log "INFO" "Vérification Windows Firewall"
$FwProfiles = Get-NetFirewallProfile | Select-Object Name, Enabled
$FwProfiles | ForEach-Object {
    if ($_.Enabled) {
        Write-Log "INFO" "  Firewall $($_.Name) : actif (attendu)"
    } else {
        Write-Log "WARN" "  Firewall $($_.Name) : inactif — NE PAS désactiver"
    }
}

# Règle entrante Windows Firewall pour autoriser l'accès host-only depuis le navigateur hôte
$RuleName = "WAF-Playground-HostOnly-Inbound"
$ExistingRule = Get-NetFirewallRule -Name $RuleName -ErrorAction SilentlyContinue
if (-not $ExistingRule) {
    Write-Log "INFO" "État Windows Firewall : règle $RuleName absente → Cible: ajout"
    if (Confirm-Action "Ajouter une règle Windows Firewall entrante pour l'interface host-only VirtualBox") {
        New-NetFirewallRule `
            -Name $RuleName `
            -DisplayName "WAF Playground — Accès host-only VirtualBox" `
            -Direction Inbound `
            -InterfaceAlias "VirtualBox Host-Only Network" `
            -Action Allow `
            -Profile Private 2>&1 | Tee-Object -Append $LogFile
        Write-Log "INFO" "Règle Firewall ajoutée : $RuleName"
    }
} else {
    Write-Log "INFO" "Règle Firewall $RuleName déjà présente"
}

# --- Contrôle d'isolation ---
$CheckScript = Join-Path $InfraDir "checks\Check-IsolationHost.ps1"
if (Test-Path $CheckScript) {
    Write-Log "INFO" "Exécution Check-IsolationHost.ps1 --vm $VmName"
    $output = & pwsh -NonInteractive -File $CheckScript -VmName $VmName 2>&1
    if ($LASTEXITCODE -eq 0) {
        Write-Log "PASS" "Check-IsolationHost retourne 0 — isolation confirmée"
    } else {
        Write-Log "FAIL" "Check-IsolationHost retourne $LASTEXITCODE — vérifier la configuration"
        exit 1
    }
} else {
    Write-Log "WARN" "Check-IsolationHost.ps1 non trouvé : $CheckScript"
}

Write-Log "INFO" "Setup terminé. VM '$VmName' créée et isolée."
Write-Log "INFO" "Prochaine étape : monter l'ISO Ubuntu Server LTS (T-00-J) et installer l'OS."
exit 0
