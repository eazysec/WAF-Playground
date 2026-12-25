#!/usr/bin/env bash
# tools/supervisor/run.sh — Superviseur d'exécution Codex non interactif
#
# Usage : ./run.sh [missions/lot-06.sh] [MAX_RETRIES]
#
# Hypothèses :
#   - DEV-001 : 1 seul agent actif à la fois. Codex et Claude s'exécutent séquentiellement ici.
#   - Codex 0.172+ installé dans ~/.codex/packages/ ou dans PATH.
#   - claude CLI disponible (arbitrage des blocages techniques).
#   - jq disponible (parsing JSON du rapport de fin de session).
#   - Répertoire de travail : racine du dépôt WAF-Playground.
#
# Sortie :
#   exit 0  — mission complète
#   exit 2  — escalade requise vers l'utilisateur (fichier .supervisor_escalade créé)
#   exit 1  — erreur de configuration

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/../.." && pwd)"

# --- Paramètres ---
MISSION_FILE="${1:-$SCRIPT_DIR/missions/lot-06.sh}"
[[ -f "$MISSION_FILE" ]] || { echo "ERREUR: mission introuvable : $MISSION_FILE" >&2; exit 1; }
# shellcheck source=/dev/null
source "$MISSION_FILE"
MAX_RETRIES="${2:-${MAX_RETRIES:-5}}"

# --- Dépendances ---
command -v jq &>/dev/null || { echo "ERREUR: jq requis" >&2; exit 1; }

# --- Trouver Codex ---
find_codex() {
    local bin
    if bin=$(command -v codex 2>/dev/null); then
        echo "$bin"; return
    fi
    ls "$HOME/.codex/packages/app-server-daemon/releases/"*/bin/codex 2>/dev/null \
        | sort -V | tail -1
}
CODEX=$(find_codex)
[[ -n "$CODEX" && -x "$CODEX" ]] || { echo "ERREUR: codex introuvable" >&2; exit 1; }

# --- Fichiers d'état ---
LAST_MSG=$(mktemp /tmp/supervisor_last_XXXXXX.json)
SESSION_REF=$(mktemp /tmp/supervisor_ref_XXXXXX)
STATE_FILE="$REPO_ROOT/.supervisor_state"
ESCALADE_FILE="$REPO_ROOT/.supervisor_escalade"
trap 'rm -f "$LAST_MSG" "$SESSION_REF"' EXIT

# --- Vérification indépendante ---
count_tests() {
    cd "$REPO_ROOT"
    local out
    # shellcheck disable=SC2086
    out=$(${PYTEST_CMD} $PYTEST_SUITE -q --tb=no --no-header \
          -p no:cacheprovider --disable-warnings -k "${PYTEST_FILTER:-}" 2>&1 | tail -3) || true
    echo "$out" | grep -oP '^\d+(?= passed)' | tail -1 || echo "0"
}

count_proofs() {
    find "$REPO_ROOT/$PROOF_DIR" -name "$PROOF_NAME_GLOB" 2>/dev/null | wc -l | tr -d ' '
}

new_proofs_since() {
    find "$REPO_ROOT/$PROOF_DIR" -name "$PROOF_NAME_GLOB" -newer "$SESSION_REF" 2>/dev/null \
        | wc -l | tr -d ' '
}

mission_complete() { [[ "${1:-0}" -ge "$PASS_THRESHOLD" ]]; }

# --- Résolution du handoff initial ---
resolve_handoff() {
    if [[ "${INITIAL_HANDOFF:-latest}" == "latest" ]]; then
        ls "$REPO_ROOT/handoffs/"*.md 2>/dev/null | sort | tail -1
    else
        echo "$REPO_ROOT/$INITIAL_HANDOFF"
    fi
}

# --- Consultation Claude Code (arbitrage des blocages techniques) ---
# Retourne la décision, ou "ESCALADE_UTILISATEUR: <raison>" si hors autorité.
consult_claude() {
    local blocking_reason="$1"
    local pass_count="$2"
    local pending=""
    pending=$(jq -r '.pending_actions[]?' "$LAST_MSG" 2>/dev/null | head -5 | paste -sd '; ' || true)

    if ! command -v claude &>/dev/null; then
        echo "ESCALADE_UTILISATEUR: claude CLI introuvable"
        return
    fi

    local prompt
    prompt=$(cat <<EOF
Tu es Claude Code, arbitre autonome pour le projet WAF-Playground (branche lot-05, LOT-06 en cours).
Codex (agent implémenteur) a signalé un blocage nécessitant une décision.
L'utilisateur a accordé une autonomie complète : TU DÉCIDES de tout, sauf les accords C-XX.

Blocage signalé : $blocking_reason

État : $pass_count PASS / $PASS_THRESHOLD attendus.
Actions en attente : ${pending:-non précisées}.

Règle unique d'escalade : réponds UNIQUEMENT "ESCALADE_UTILISATEUR: <raison>" si et seulement si
le blocage est un accord C-XX (C-05, C-06, C-07…) ou une validation de catalogue D-32 pour exécution réelle.
Tout le reste — architecture, sécurité, permissions, implémentation, arbitrage technique — tu le décides.

Donne une décision courte (3-5 lignes) directement applicable par Codex.
EOF
)

    claude --print "$prompt" --output-format text --no-session-persistence 2>/dev/null \
        || echo "ESCALADE_UTILISATEUR: erreur lors de l'appel Claude"
}

# --- Prompt de continuation ---
continuation_prompt() {
    local pass_count="$1"
    local claude_decision="${2:-}"
    local pending=""
    pending=$(jq -r '.pending_actions[]?' "$LAST_MSG" 2>/dev/null | head -5 | paste -sd '; ' || true)

    if [[ -n "$claude_decision" ]]; then
        cat <<EOF
Décision de Claude Code sur ton dernier blocage :
$claude_decision

---
EOF
    fi

    cat <<EOF
Session précédente terminée avec $pass_count PASS (seuil : $PASS_THRESHOLD).
Actions en attente : ${pending:-non précisées}.
Continue la mission $MISSION_LABEL sans recommencer depuis le début.
Lis PROGRESS.md et le dernier fichier de handoffs/ pour l'état courant.
Ne touche pas aux scripts de qualification F26 (tests/lot04/, tests/architecture/).
Termine en émettant le rapport JSON demandé par le schéma de sortie.
EOF
}

# --- Escalade vers l'utilisateur ---
escalade() {
    local raison="$1"
    echo ""
    echo "══════════════════════════════════════════════════"
    echo "SUPERVISEUR — INTERVENTION REQUISE"
    echo "Raison    : $raison"
    echo "Critères  : $CRITERIA_LABEL"
    echo "Tentative : ${attempt:-?} / $MAX_RETRIES"
    echo "PASS      : ${pass_count:-?} / $PASS_THRESHOLD"
    echo "Preuves   : ${proof_count:-?}"
    if jq -e . "$LAST_MSG" &>/dev/null 2>&1; then
        echo ""; echo "Dernier rapport Codex :"; jq '.' "$LAST_MSG"
    fi
    echo "══════════════════════════════════════════════════"
    echo "$raison" > "$ESCALADE_FILE"
    exit 2
}

# --- Boucle principale ---
prev_pass_count=0
no_progress_streak=0
claude_decision=""      # décision Claude à transmettre à la prochaine session Codex

echo "Superviseur démarré"
echo "Mission    : $MISSION_LABEL"
echo "Critères   : $CRITERIA_LABEL"
echo "Seuil PASS : $PASS_THRESHOLD | Max tentatives : $MAX_RETRIES | Durée max : ${MAX_WALLTIME_MIN} min"
echo ""

[[ -f "$STATE_FILE" ]] || date +%s > "$STATE_FILE"

for attempt in $(seq 1 "$MAX_RETRIES"); do
    echo "──── Tentative $attempt / $MAX_RETRIES — $(date -u '+%Y-%m-%dT%H:%M:%SZ') ────"
    touch "$SESSION_REF"

    # Vérification walltime
    start_epoch=$(cat "$STATE_FILE")
    elapsed_min=$(( ( $(date +%s) - start_epoch ) / 60 ))
    if [[ "$elapsed_min" -ge "$MAX_WALLTIME_MIN" ]]; then
        pass_count=$(count_tests); proof_count=$(count_proofs)
        escalade "Durée maximale atteinte (${elapsed_min} min > ${MAX_WALLTIME_MIN} min)"
    fi

    # Lancer Codex (non interactif, séquentiel — DEV-001)
    set +e
    if [[ "$attempt" -eq 1 ]]; then
        handoff=$(resolve_handoff)
        [[ -f "$handoff" ]] || { echo "ERREUR: handoff introuvable : $handoff" >&2; exit 1; }
        "$CODEX" exec \
            --output-schema "$SCRIPT_DIR/schema_fin_session.json" \
            -o "$LAST_MSG" \
            --approve-for-me \
            -C "$REPO_ROOT" \
            - <<EOF
$(cat "$handoff")

---
Termine cette session en émettant le rapport JSON demandé par le schéma de sortie.
Ne touche pas aux scripts de qualification F26 (tests/lot04/, tests/architecture/).
EOF
    else
        "$CODEX" exec resume --last \
            --output-schema "$SCRIPT_DIR/schema_fin_session.json" \
            -o "$LAST_MSG" \
            - <<<"$(continuation_prompt "$pass_count" "$claude_decision")"
        claude_decision=""   # consommé
    fi
    codex_exit=$?
    set -e

    [[ "$codex_exit" -ne 0 ]] && echo "Codex a terminé avec exit $codex_exit"

    # --- Vérification indépendante (non déclarative) ---
    pass_count=$(count_tests)
    proof_count=$(count_proofs)
    new_proofs=$(new_proofs_since)
    echo "Vérification indépendante : $pass_count PASS | $proof_count preuves ($new_proofs nouvelles)"

    # Lire rapport Codex (indice seulement)
    needs_human=$(jq -r '.needs_human // false' "$LAST_MSG" 2>/dev/null || echo "false")
    codex_status=$(jq -r '.status // "unknown"' "$LAST_MSG" 2>/dev/null || echo "unknown")
    echo "Rapport Codex : status=$codex_status | needs_human=$needs_human"

    # Blocage signalé → consulter Claude avant d'escalader
    if [[ "$needs_human" == "true" ]]; then
        blocking=$(jq -r '.blocking_reason // "non précisée"' "$LAST_MSG" 2>/dev/null || echo "")
        echo "Blocage : $blocking"
        echo "Consultation Claude Code..."
        decision=$(consult_claude "$blocking" "$pass_count")
        echo "Réponse Claude : $decision"

        if [[ "$decision" == ESCALADE_UTILISATEUR:* ]]; then
            raison="${decision#ESCALADE_UTILISATEUR: }"
            escalade "Claude Code requiert l'utilisateur : $raison"
        else
            # Claude a tranché — transmettre à la prochaine session Codex
            claude_decision="$decision"
            echo "Décision transmise à Codex pour la prochaine session."
        fi
    fi

    # Succès ?
    if mission_complete "$pass_count"; then
        rm -f "$STATE_FILE" "$ESCALADE_FILE"
        echo ""
        echo "══════════════════════════════════════════════════"
        echo "MISSION COMPLÈTE"
        echo "PASS      : $pass_count / $PASS_THRESHOLD"
        echo "Preuves   : $proof_count"
        echo "Tentatives: $attempt / $MAX_RETRIES"
        echo "══════════════════════════════════════════════════"
        exit 0
    fi

    # Détection de boucle
    if [[ "$pass_count" -le "$prev_pass_count" ]]; then
        no_progress_streak=$((no_progress_streak + 1))
        echo "Pas de progression (streak $no_progress_streak / 3)"
        if [[ "$no_progress_streak" -ge 3 ]]; then
            escalade "3 tentatives consécutives sans progression ($prev_pass_count → $pass_count PASS)"
        fi
    else
        no_progress_streak=0
    fi

    prev_pass_count="$pass_count"
    echo ""
done

rm -f "$STATE_FILE"
escalade "Nombre maximum de tentatives atteint ($MAX_RETRIES) — $pass_count / $PASS_THRESHOLD PASS"
