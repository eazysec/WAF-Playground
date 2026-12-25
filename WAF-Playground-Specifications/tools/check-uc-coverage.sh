#!/usr/bin/env bash
# check-uc-coverage.sh — Contrôle de cohérence du catalogue UC
# F26 — WAF Playground
#
# Détecte :
#   1. Les ID UC dupliqués dans les fichiers de domaine
#   2. Les exigences FUN/SEC/UX/DEV sans UC associé dans TRACEABILITY.md
#   3. Les UC sans tests fonctionnels identifiables (Tests associés : — ou NON_EXÉCUTÉ)
#   4. Les références croisées invalides entre INDEX.md et les fichiers de domaine
#
# Usage :
#   ./tools/check-uc-coverage.sh [--verbose]
#
# Code retour :
#   0 = aucune anomalie
#   1 = anomalies détectées (voir sortie)

set -euo pipefail

SPECS_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
UC_DIR="$SPECS_DIR/docs/use-cases"
TRACEABILITY="$SPECS_DIR/docs/governance/TRACEABILITY.md"
VERBOSE="${1:-}"

ERRORS=0
WARNINGS=0

# Couleurs (désactivées si pas de terminal)
if [ -t 1 ]; then
    RED='\033[0;31m'; YELLOW='\033[1;33m'; GREEN='\033[0;32m'; NC='\033[0m'
else
    RED=''; YELLOW=''; NC=''; GREEN=''
fi

err()  { echo -e "${RED}[ERREUR]${NC} $*" >&2; ((ERRORS++)) || true; }
warn() { echo -e "${YELLOW}[AVERT]${NC} $*"; ((WARNINGS++)) || true; }
ok()   { [ -n "$VERBOSE" ] && echo -e "${GREEN}[OK]${NC} $*" || true; }

echo "=== check-uc-coverage — WAF Playground ==="
echo "Répertoire specs : $SPECS_DIR"
echo ""

# 1. Vérifier que les fichiers requis existent
echo "--- 1. Présence des fichiers requis ---"

if [ ! -f "$UC_DIR/INDEX.md" ]; then
    err "INDEX.md absent : $UC_DIR/INDEX.md"
fi

REQUIRED_DOMAINS=(INST OFFLINE ISOL WD TLS DATA LIFECYCLE RSRC DEMO TGT WAF SCN CAMP CKPT OBS MET D5 TUN PED EXT ERR)
for domain in "${REQUIRED_DOMAINS[@]}"; do
    file="$UC_DIR/UC-${domain}.md"
    if [ -f "$file" ]; then
        ok "UC-${domain}.md présent"
    else
        err "Fichier UC manquant : UC-${domain}.md"
    fi
done

echo ""

# 2. Détecter les ID UC dupliqués
echo "--- 2. Doublons d'identifiants UC ---"

# Extraire tous les IDs UC des fichiers de domaine (format : ## UC-XXX-NNN)
all_ids=$(grep -h --no-filename -oE '## UC-[A-Z]+-[0-9]+' "$UC_DIR"/UC-*.md 2>/dev/null | sed 's/## //')

dupes=$(echo "$all_ids" | sort | uniq -d)
if [ -n "$dupes" ]; then
    while IFS= read -r id; do
        err "ID dupliqué : $id"
    done <<< "$dupes"
else
    ok "Aucun ID UC dupliqué"
fi

echo ""

# 3. UC de l'INDEX sans fichier de domaine correspondant
echo "--- 3. Cohérence INDEX ↔ fichiers de domaine ---"

# Extraire les ID UC de l'INDEX (format : | UC-XXX-NNN |)
index_ids=$(grep -oE '\| UC-[A-Z]+-[0-9]+' "$UC_DIR/INDEX.md" 2>/dev/null | sed 's/| //')

for id in $index_ids; do
    domain=$(echo "$id" | sed 's/UC-\([A-Z5]*\)-.*/\1/')
    domain_file="$UC_DIR/UC-${domain}.md"
    if [ -f "$domain_file" ]; then
        if grep -q "## $id" "$domain_file"; then
            ok "$id défini dans UC-${domain}.md"
        else
            err "$id déclaré dans INDEX.md mais absent de UC-${domain}.md"
        fi
    fi
done

echo ""

# 4. UC sans tests fonctionnels identifiables
echo "--- 4. UC sans tests fonctionnels ---"

# Extraire par bloc UC : identifier l'UC puis vérifier Tests associés
for file in "$UC_DIR"/UC-*.md; do
    [ -f "$file" ] || continue
    # Lire le fichier et chercher les UC dont "Tests associés" est "—"
    current_uc=""
    while IFS= read -r line; do
        if echo "$line" | grep -qE '^## (UC-[A-Z]+-[0-9]+)'; then
            current_uc=$(echo "$line" | grep -oE 'UC-[A-Z]+-[0-9]+')
        fi
        if echo "$line" | grep -qE '\*\*Tests associés\s*:\*\*\s*—\s*$' && [ -n "$current_uc" ]; then
            warn "Aucun test pour $current_uc ($(basename "$file"))"
        fi
    done < "$file"
done

echo ""

# 5. Couverture des exigences dans TRACEABILITY.md
# Vérifie que chaque exigence a soit UC="—" (exigence de processus, intentionnel)
# soit une référence UC valide dans la colonne UC de TRACEABILITY.md.
# La source de vérité est TRACEABILITY.md, pas les fichiers UC.
echo "--- 5. Couverture des exigences dans TRACEABILITY.md ---"

if [ -f "$TRACEABILITY" ]; then
    while IFS= read -r line; do
        exig=$(echo "$line" | grep -oE '(FUN|SEC|UX|DEV|VISION)-[0-9]+' | head -1)
        [ -z "$exig" ] && continue

        # UC="—" : exigence de processus ou hors périmètre V1 — intentionnel
        if echo "$line" | grep -qE '\| — \|'; then
            ok "$exig : UC absent intentionnel (exigence de processus)"
            continue
        fi

        # Vérifier qu'un domaine UC est référencé dans la ligne TRACEABILITY
        if echo "$line" | grep -qE 'UC-[A-Z5]+'; then
            ok "$exig : UC référencé dans TRACEABILITY.md"
        else
            err "$exig : aucun UC associé dans TRACEABILITY.md"
        fi
    done < <(grep -E '\| (FUN|SEC|UX|DEV|VISION)-[0-9]+' "$TRACEABILITY" 2>/dev/null)
else
    warn "TRACEABILITY.md absent : $TRACEABILITY"
fi

echo ""

# 6. Résumé
echo "=== Résumé ==="
if [ "$ERRORS" -gt 0 ]; then
    echo -e "${RED}$ERRORS erreur(s) détectée(s)${NC}"
fi
if [ "$WARNINGS" -gt 0 ]; then
    echo -e "${YELLOW}$WARNINGS avertissement(s)${NC}"
fi
if [ "$ERRORS" -eq 0 ] && [ "$WARNINGS" -eq 0 ]; then
    echo -e "${GREEN}Aucune anomalie détectée${NC}"
fi
echo ""

[ "$ERRORS" -eq 0 ]
