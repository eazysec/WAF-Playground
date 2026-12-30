#!/usr/bin/env bash
# Vérifie la cohérence statique du catalogue pédagogique learning/workshops/.
# Exécutable offline, sans accès VM ni runner.
# Suit le modèle de check_learning_independence.sh (même structure, même codes de retour).
# Usage : ./check_learning_catalogue.sh [--repo-root <path>]
set -euo pipefail

REPO_ROOT="$(cd "$(dirname "$0")/../.." && pwd)"

while [[ $# -gt 0 ]]; do
  case "$1" in
    --repo-root) REPO_ROOT="$2"; shift 2 ;;
    *) echo "Option inconnue : $1" >&2; exit 2 ;;
  esac
done

WORKSHOPS_DIR="$REPO_ROOT/learning/workshops"
SCENARIOS_DIR="$REPO_ROOT/docs/scenarios"
EXIT_CODE=0

echo "=== check_learning_catalogue.sh ==="
echo "Dépôt : $REPO_ROOT"
echo ""

# ── G-LEARN-4 : chaque référence WAF-[A-Z]+-[0-9]+ dans les fiches correspond à un YAML dans docs/scenarios/ ──
echo "--- G-LEARN-4 : références scénarios → fichiers YAML existants ---"
_g4_fail=0
while IFS= read -r ref; do
  yaml_file="$SCENARIOS_DIR/${ref}.yaml"
  if [[ ! -f "$yaml_file" ]]; then
    echo "  FAIL : ${ref} référencé dans les fiches mais absent de docs/scenarios/"
    _g4_fail=1
  fi
done < <(grep -rh --include="*.md" -oE "WAF-[A-Z]+-[0-9]+" "$WORKSHOPS_DIR" 2>/dev/null | sort -u)
if [[ $_g4_fail -eq 0 ]]; then
  echo "PASS"
else
  EXIT_CODE=1
fi

# ── G-LEARN-5 : chaque fiche a un frontmatter avec les champs obligatoires ──
echo ""
echo "--- G-LEARN-5 : frontmatter — champs obligatoires présents ---"
_g5_fail=0
_required_fields=(id status niveau nature)
for md in "$WORKSHOPS_DIR"/*.md; do
  [[ -f "$md" ]] || continue
  fname="$(basename "$md")"
  for field in "${_required_fields[@]}"; do
    if ! grep -qE "^${field}:" "$md"; then
      echo "  FAIL : ${fname} — champ '${field}' manquant dans le frontmatter"
      _g5_fail=1
    fi
  done
done
if [[ $_g5_fail -eq 0 ]]; then
  echo "PASS"
else
  EXIT_CODE=1
fi

# ── G-LEARN-6 : aucune référence LOT-xx dans le contenu des fiches ──
echo ""
echo "--- G-LEARN-6 : aucune référence LOT-xx dans les fiches ---"
_g6_matches=$(grep -rn --include="*.md" -E "LOT-[0-9]+" "$WORKSHOPS_DIR" 2>/dev/null || true)
if [[ -n "$_g6_matches" ]]; then
  echo "FAIL : références LOT-xx détectées :"
  echo "$_g6_matches" | sed 's/^/  /'
  EXIT_CODE=1
else
  echo "PASS"
fi

# ── G-LEARN-7 : statut ∈ valeurs autorisées ──
echo ""
echo "--- G-LEARN-7 : statuts — valeurs autorisées ---"
_valid_statuses="PLANNED|DRAFT|READY|QUALIFIED|TO_REVALIDATE"
_g7_fail=0
for md in "$WORKSHOPS_DIR"/*.md; do
  [[ -f "$md" ]] || continue
  fname="$(basename "$md")"
  status_line=$(grep -m1 "^status:" "$md" 2>/dev/null || true)
  if [[ -z "$status_line" ]]; then
    continue  # déjà signalé par G-LEARN-5
  fi
  status_val=$(echo "$status_line" | sed 's/^status:[[:space:]]*//')
  if ! echo "$status_val" | grep -qE "^(${_valid_statuses})$"; then
    echo "  FAIL : $(basename "$md") — statut inconnu : '${status_val}'"
    _g7_fail=1
  fi
done
if [[ $_g7_fail -eq 0 ]]; then
  echo "PASS"
else
  EXIT_CODE=1
fi

# ── G-LEARN-8 : required_capabilities ⊆ {detection, prevention, logging} ──
echo ""
echo "--- G-LEARN-8 : required_capabilities — valeurs dans l'allowlist ---"
_allowed="detection|prevention|logging"
_g8_fail=0
for md in "$WORKSHOPS_DIR"/*.md; do
  [[ -f "$md" ]] || continue
  caps_line=$(grep -m1 "^required_capabilities:" "$md" 2>/dev/null || true)
  [[ -z "$caps_line" ]] && continue
  # Extraire les valeurs entre crochets
  caps_content=$(echo "$caps_line" | sed 's/^required_capabilities:[[:space:]]*//' | tr -d '[]')
  IFS=',' read -ra caps_arr <<< "$caps_content"
  for cap in "${caps_arr[@]}"; do
    cap=$(echo "$cap" | tr -d ' ')
    [[ -z "$cap" ]] && continue
    if ! echo "$cap" | grep -qE "^(${_allowed})$"; then
      echo "  FAIL : $(basename "$md") — capacité inconnue : '${cap}'"
      _g8_fail=1
    fi
  done
done
if [[ $_g8_fail -eq 0 ]]; then
  echo "PASS"
else
  EXIT_CODE=1
fi

echo ""
if [[ "$EXIT_CODE" -eq 0 ]]; then
  echo "=== PASS — catalogue learning/ cohérent ==="
else
  echo "=== FAIL — incohérences détectées, corriger avant clôture ==="
fi

exit "$EXIT_CODE"
