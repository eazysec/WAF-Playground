#!/usr/bin/env bash
# infra/scripts/tls/gen-ca-and-certs.sh — Génération CA + certificats TLS LOT-04 (D-15, T-04-B)
#
# Usage :
#   cd /path/to/WAF-Playground
#   bash infra/scripts/tls/gen-ca-and-certs.sh [--out-dir certs/lot04]
#
# Produit dans <out-dir>/ :
#   ca/ca.crt                            Certificat CA public (distribué dans le volume)
#   frontend/tls.{crt,key}               Cert serveur frontend-nginx
#   waf/server.{crt,key}                 Cert serveur WAF (session runner→WAF)
#   waf/client.{crt,key}                 Cert client WAF (mTLS WAF→collecteur)
#   target/server.{crt,key}              Cert serveur target (session WAF→target)
#   target/client.{crt,key}              Cert client target (mTLS target→collecteur)
#   target-baseline/server.{crt,key}     Cert serveur target-baseline (runner→baseline)
#   collecteur/server.{crt,key}          Cert serveur collecteur (mTLS, valide certs clients)
#   backend/server.{crt,key}             Cert serveur backend (D-37 LOT-05, session runner→backend)
#
# La clé CA privée est conservée séparément (CA_KEY_DIR, par défaut /tmp/waf-ca-lot04/).
# Elle n'est PAS copiée dans <out-dir> et n'est JAMAIS distribuée aux conteneurs.
#
# Conformité D-15 :
#   - CA auto-générée, hors ligne, unique par installation.
#   - Clé CA : non distribuée aux conteneurs, non versionnée.
#   - Rotation : réexécuter ce script (nouveaux certs, même CA ou nouvelle CA).
#   - Import CA dans trust store VM/navigateur : procédure documentée ci-dessous.
#
# Après génération, charger les certs dans le volume Docker :
#   docker run --rm \
#     -v waf-tls-lot04:/out \
#     -v "$(pwd)/certs/lot04:/src:ro" \
#     alpine sh -c 'cp -r /src/. /out/'
#
# Vérifier l'import CA dans la VM (trust store système) :
#   sudo cp certs/lot04/ca/ca.crt /usr/local/share/ca-certificates/waf-playground-ca.crt
#   sudo update-ca-certificates
#
# JAMAIS versionner certs/ (voir .gitignore).

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
source "${SCRIPT_DIR}/../../../exploitation/lib/vm-ip.sh"

# ── Paramètres ──────────────────────────────────────────────────────────────
OUT_DIR="certs/lot04"
CA_KEY_DIR="/tmp/waf-ca-lot04"
DAYS_CA=3650     # 10 ans pour la CA (installation unique)
DAYS_LEAF=825    # 2 ans + 95 jours pour les certs feuilles (limite Apple/Chrome)
KEY_BITS=2048    # RSA 2048 (suffisant pour un labo hors ligne)
VM_IP="${VM_IP:-}"

while [[ $# -gt 0 ]]; do
    case "$1" in
        --out-dir) OUT_DIR="$2"; shift 2 ;;
        --ca-key-dir) CA_KEY_DIR="$2"; shift 2 ;;
        *) echo "Option inconnue : $1" >&2; exit 1 ;;
    esac
done
# IP host-only de la VM (SAN pour frontend-nginx)
vm_ip_load
vm_ip_validate

echo "[TLS] Répertoire de sortie : ${OUT_DIR}"
echo "[TLS] Répertoire clé CA    : ${CA_KEY_DIR} (ne pas versionner)"
echo "[TLS] IP VM host-only       : ${VM_IP}"

# ── Fonction utilitaire ──────────────────────────────────────────────────────
make_dir() { mkdir -p "$1" && chmod 750 "$1"; }

gen_cert() {
    # gen_cert <service> <key_file> <csr_file> <crt_file> <san_string> <ca_crt> <ca_key>
    local svc="$1" key="$2" csr="$3" crt="$4" san="$5" ca_crt="$6" ca_key="$7"

    openssl genrsa -out "${key}" ${KEY_BITS} 2>/dev/null
    chmod 0600 "${key}"

    openssl req -new -key "${key}" -out "${csr}" \
        -subj "/CN=${svc}/O=WAF-Playground/OU=LOT-04" 2>/dev/null

    openssl x509 -req -in "${csr}" \
        -CA "${ca_crt}" -CAkey "${ca_key}" -CAcreateserial \
        -out "${crt}" -days "${DAYS_LEAF}" \
        -extfile <(printf "subjectAltName=%s\nextendedKeyUsage=serverAuth,clientAuth\nbasicConstraints=CA:FALSE\n" "${san}") \
        2>/dev/null

    rm -f "${csr}"
    echo "[TLS]   ${crt##"${OUT_DIR}/"} — OK"
}

# ── 1. CA ────────────────────────────────────────────────────────────────────
echo ""
echo "── 1. Autorité de certification (CA) ──"
make_dir "${CA_KEY_DIR}"
chmod 700 "${CA_KEY_DIR}"
make_dir "${OUT_DIR}/ca"

CA_KEY="${CA_KEY_DIR}/ca.key"
CA_CRT="${OUT_DIR}/ca/ca.crt"

if [[ -f "${CA_KEY}" && -f "${CA_CRT}" ]]; then
    echo "[TLS] CA existante conservée (${CA_CRT})."
else
    openssl genrsa -out "${CA_KEY}" ${KEY_BITS} 2>/dev/null
    chmod 0600 "${CA_KEY}"
    openssl req -new -x509 -key "${CA_KEY}" -out "${CA_CRT}" \
        -days "${DAYS_CA}" \
        -subj "/CN=WAF-Playground-CA/O=WAF-Playground/OU=LOT-04" \
        -addext "basicConstraints=critical,CA:TRUE,pathlen:0" \
        -addext "keyUsage=critical,keyCertSign,cRLSign" \
        2>/dev/null
    echo "[TLS] CA générée."
fi

# Vérification : la clé CA ne doit pas finir dans OUT_DIR/ca/
if [[ "${CA_KEY}" == "${OUT_DIR}/ca/ca.key" ]]; then
    echo "[ERREUR] La clé CA ne doit pas être dans ${OUT_DIR}/ca/ !" >&2
    exit 1
fi

# ── 2. frontend-nginx ────────────────────────────────────────────────────────
echo ""
echo "── 2. frontend-nginx ──"
make_dir "${OUT_DIR}/frontend"
gen_cert "frontend-nginx" \
    "${OUT_DIR}/frontend/tls.key" \
    "${OUT_DIR}/frontend/tls.csr" \
    "${OUT_DIR}/frontend/tls.crt" \
    "DNS:frontend-nginx,DNS:localhost,IP:${VM_IP}" \
    "${CA_CRT}" "${CA_KEY}"

# ── 3. WAF : cert serveur + cert client mTLS ─────────────────────────────────
echo ""
echo "── 3. WAF (serveur + client mTLS) ──"
make_dir "${OUT_DIR}/waf"
gen_cert "waf" \
    "${OUT_DIR}/waf/server.key" \
    "${OUT_DIR}/waf/server.csr" \
    "${OUT_DIR}/waf/server.crt" \
    "DNS:waf,DNS:localhost" \
    "${CA_CRT}" "${CA_KEY}"

gen_cert "waf-client" \
    "${OUT_DIR}/waf/client.key" \
    "${OUT_DIR}/waf/client.csr" \
    "${OUT_DIR}/waf/client.crt" \
    "DNS:waf,DNS:waf-client" \
    "${CA_CRT}" "${CA_KEY}"

# ── 4. target : cert serveur + cert client mTLS ──────────────────────────────
echo ""
echo "── 4. target (serveur + client mTLS) ──"
make_dir "${OUT_DIR}/target"
gen_cert "target" \
    "${OUT_DIR}/target/server.key" \
    "${OUT_DIR}/target/server.csr" \
    "${OUT_DIR}/target/server.crt" \
    "DNS:target,DNS:localhost" \
    "${CA_CRT}" "${CA_KEY}"

gen_cert "target-client" \
    "${OUT_DIR}/target/client.key" \
    "${OUT_DIR}/target/client.csr" \
    "${OUT_DIR}/target/client.crt" \
    "DNS:target,DNS:target-client" \
    "${CA_CRT}" "${CA_KEY}"

# ── 5. target-baseline : cert serveur uniquement ─────────────────────────────
echo ""
echo "── 5. target-baseline (serveur) ──"
make_dir "${OUT_DIR}/target-baseline"
gen_cert "target-baseline" \
    "${OUT_DIR}/target-baseline/server.key" \
    "${OUT_DIR}/target-baseline/server.csr" \
    "${OUT_DIR}/target-baseline/server.crt" \
    "DNS:target-baseline,DNS:localhost" \
    "${CA_CRT}" "${CA_KEY}"

# ── 6. collecteur : cert serveur mTLS ────────────────────────────────────────
echo ""
echo "── 6. collecteur (serveur mTLS) ──"
make_dir "${OUT_DIR}/collecteur"
gen_cert "collecteur" \
    "${OUT_DIR}/collecteur/server.key" \
    "${OUT_DIR}/collecteur/server.csr" \
    "${OUT_DIR}/collecteur/server.crt" \
    "DNS:collecteur,DNS:localhost" \
    "${CA_CRT}" "${CA_KEY}"

# ── 7. backend : cert serveur TLS (D-37 LOT-05 Option B) ────────────────────
echo ""
echo "── 7. backend (serveur TLS LOT-05) ──"
make_dir "${OUT_DIR}/backend"
gen_cert "backend" \
    "${OUT_DIR}/backend/server.key" \
    "${OUT_DIR}/backend/server.csr" \
    "${OUT_DIR}/backend/server.crt" \
    "DNS:backend,DNS:localhost" \
    "${CA_CRT}" "${CA_KEY}"
# La clé doit être lisible par l'utilisateur backend (uid 1000, non-root).
# 0644 est acceptable : la clé est dans un volume Docker interne (jamais publié sur l'hôte).
chmod 0644 "${OUT_DIR}/backend/server.key"

# ── Résumé ───────────────────────────────────────────────────────────────────
echo ""
echo "── Résumé ──"
echo "[TLS] Certificats générés dans : ${OUT_DIR}/"
echo "[TLS] Clé CA conservée dans    : ${CA_KEY_DIR}/ (ne PAS versionner, ne PAS copier dans le volume)"
echo ""
echo "Prochaine étape — charger dans le volume Docker :"
echo "  docker run --rm \\"
echo "    -v waf-tls-lot04:/out \\"
echo "    -v \"\$(pwd)/${OUT_DIR}:/src:ro\" \\"
echo "    alpine sh -c 'cp -r /src/. /out/'"
echo ""
echo "Import CA dans la VM (Ubuntu) :"
echo "  sudo cp ${OUT_DIR}/ca/ca.crt /usr/local/share/ca-certificates/waf-playground-ca.crt"
echo "  sudo update-ca-certificates"
echo ""
echo "[TLS] T-04-B terminé."
