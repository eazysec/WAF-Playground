#!/usr/bin/env bash
# test_check_h3.sh — Tests TDD H-3 pour check_isolation_host.sh
# 7 cas couvrant les 3 états : PASS (exit 0), FAIL (exit 1), INDÉTERMINÉ (exit 2)
#
# Variables d'environnement utilisées par check_isolation_host.sh (mode test) :
#   WAF_VMINFO_CONTENT  Inject vminfo sans fixture (H-3 s'exécute, non skippée)
#   WAF_NFT_BIN         Surcharge le chemin du binaire nft (vide = nft absent)
#   WAF_NFT_CONF        Surcharge le chemin du fichier de config nftables
#
# Usage : bash test_check_h3.sh
# Codes retour : 0 = tous PASS, 1 = au moins 1 FAIL
set -uo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
CHECK_SCRIPT="$SCRIPT_DIR/../check_isolation_host.sh"
FIXTURE_DIR="$SCRIPT_DIR/../fixtures"
TMPDIR_TEST="$(mktemp -d)"

cleanup() { rm -rf "$TMPDIR_TEST"; }
trap cleanup EXIT

# vminfo faisant passer H-1, H-2, H-4 → seul H-3 varie selon les stubs
VMINFO_OK="$(cat "$FIXTURE_DIR/vminfo_host_only.txt")"

PASS_COUNT=0
FAIL_COUNT=0

# Exécute check_isolation_host.sh dans un sous-shell avec les variables exportées.
# La fonction reçoit : setup_func expected_exit test_name
run_test() {
    local name="$1" expected="$2" setup_func="$3"
    local actual=0
    (
        "$setup_func"
        exec bash "$CHECK_SCRIPT"
    ) >/dev/null 2>&1 || actual=$?
    if [[ $actual -eq $expected ]]; then
        printf '[PASS] %s | exit=%d\n' "$name" "$actual"
        PASS_COUNT=$((PASS_COUNT + 1))
    else
        printf '[FAIL] %s | exit=%d attendu=%d\n' "$name" "$actual" "$expected" >&2
        FAIL_COUNT=$((FAIL_COUNT + 1))
    fi
}

# --- Stubs nft ---

# nft_pass : exit 0 (table présente, vérification directe réussie)
printf '#!/usr/bin/env bash\nexit 0\n' > "$TMPDIR_TEST/nft_pass"
chmod +x "$TMPDIR_TEST/nft_pass"

# nft_perm : exit 1, message "Operation not permitted"
printf '#!/usr/bin/env bash\necho "Operation not permitted" >&2\nexit 1\n' \
    > "$TMPDIR_TEST/nft_perm"
chmod +x "$TMPDIR_TEST/nft_perm"

# nft_notbl : exit 1, message table introuvable (pas de permission error)
printf '#!/usr/bin/env bash\necho "Error: No such file or directory" >&2\nexit 1\n' \
    > "$TMPDIR_TEST/nft_notbl"
chmod +x "$TMPDIR_TEST/nft_notbl"

# nft_unexp : exit 2 (erreur inattendue, code non standard)
printf '#!/usr/bin/env bash\necho "Unexpected kernel error" >&2\nexit 2\n' \
    > "$TMPDIR_TEST/nft_unexp"
chmod +x "$TMPDIR_TEST/nft_unexp"

# --- Fichiers de config nftables ---
NFT_CONF_PRESENT="$TMPDIR_TEST/nftables-waf-playground.conf"
printf 'table inet waf_host_isolation {}\n' > "$NFT_CONF_PRESENT"
NFT_CONF_ABSENT="$TMPDIR_TEST/nftables-absent-waf.conf"   # n'existe pas

# --- Fonctions de setup (chaque test exporte ses vars dans le sous-shell) ---

setup_t_h3_1() {
    # nft accessible, table présente → PASS (exit 0)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN="$TMPDIR_TEST/nft_pass"
    export WAF_NFT_CONF="$NFT_CONF_PRESENT"
}

setup_t_h3_2() {
    # nft accessible, table absente → FAIL (exit 1)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN="$TMPDIR_TEST/nft_notbl"
    export WAF_NFT_CONF="$NFT_CONF_ABSENT"
}

setup_t_h3_3() {
    # Permissions insuffisantes, NFT_CONF présent → INDÉTERMINÉ (exit 2)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN="$TMPDIR_TEST/nft_perm"
    export WAF_NFT_CONF="$NFT_CONF_PRESENT"
}

setup_t_h3_4() {
    # Permissions insuffisantes, NFT_CONF absent → FAIL (exit 1)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN="$TMPDIR_TEST/nft_perm"
    export WAF_NFT_CONF="$NFT_CONF_ABSENT"
}

setup_t_h3_5() {
    # nft absent (WAF_NFT_BIN vide = aucun binaire), NFT_CONF présent → INDÉTERMINÉ (exit 2)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN=""
    export WAF_NFT_CONF="$NFT_CONF_PRESENT"
}

setup_t_h3_6() {
    # nft absent, NFT_CONF absent → FAIL (exit 1)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN=""
    export WAF_NFT_CONF="$NFT_CONF_ABSENT"
}

setup_t_h3_7() {
    # Erreur inattendue de nft (exit 2 non standard) → INDÉTERMINÉ (exit 2)
    export WAF_VMINFO_CONTENT="$VMINFO_OK"
    export WAF_NFT_BIN="$TMPDIR_TEST/nft_unexp"
    export WAF_NFT_CONF="$NFT_CONF_PRESENT"
}

# --- Exécution ---
echo "=== Tests H-3 — check_isolation_host.sh ==="
echo ""

run_test "T-H3-1  nft OK, table présente"               0 setup_t_h3_1
run_test "T-H3-2  nft OK, table absente"                1 setup_t_h3_2
run_test "T-H3-3  permissions insuffisantes, conf présent" 2 setup_t_h3_3
run_test "T-H3-4  permissions insuffisantes, conf absent"  1 setup_t_h3_4
run_test "T-H3-5  nft absent, conf présent"             2 setup_t_h3_5
run_test "T-H3-6  nft absent, conf absent"              1 setup_t_h3_6
run_test "T-H3-7  erreur inattendue nft"                2 setup_t_h3_7

echo ""
echo "Résultat : $PASS_COUNT PASS, $FAIL_COUNT FAIL"

[[ $FAIL_COUNT -eq 0 ]]
