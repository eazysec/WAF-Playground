"""Module NoSQL — simulation d'injection NoSQL par opérateurs MongoDB.

Illustre le mécanisme de l'injection NoSQL décrit dans l'article
« Patch à la volée avec ModSecurity » (2011) : l'absence de validation
des noms de paramètres permet à un attaquant d'injecter des opérateurs
de requête MongoDB (ex. $ne, $gt, $exists) qui modifient la sémantique
de la requête exécutée contre la base de données.

Architecture simulée :
  La "collection" MongoDB est un dict Python en mémoire (données fictives).
  Aucune base de données réelle, aucune dépendance MongoDB.
  L'évaluateur d'opérateurs reproduit le comportement du moteur MongoDB
  de façon déterministe sur ces données fictives.

Mécanisme de la vulnérabilité :
  Requête légitime :  ?login=admin&passwd=secret
    → query : {login: "admin", passwd: "secret"}
    → résultat : seulement l'utilisateur dont passwd == "secret"

  Requête injectée :  ?login=admin&passwd[$ne]=A
    → query : {login: "admin", passwd: {$ne: "A"}}
    → résultat : tous les utilisateurs dont passwd ≠ "A"
    → admin est retourné car "supersecret" ≠ "A"

Opérateurs MongoDB simulés : $ne, $gt, $lt, $gte, $lte, $exists, $in, $nin.

Distinction applicatif / WAF :
  - En mode SECURE : l'applicatif valide les noms de paramètres avant de
    traiter la requête. Protection à la couche applicative.
  - En mode VULNERABLE : l'applicatif ne valide pas. C'est le WAF (rule lab)
    qui doit détecter l'injection via une règle custom ARGS_NAMES.

Faux positif à distinguer :
  Le paramètre filter[status]=active est un style courant dans les frameworks
  PHP/Rails. "status" n'est pas un opérateur MongoDB → pas d'injection.
  Une règle WAF bloquant tout paramètre contenant "[" produirait un FP.
"""
from __future__ import annotations

import re
from typing import Any

from fastapi import Request
from fastapi.responses import JSONResponse

from target.config import TargetMode, get_mode
from target.modules.base import _correlation_id, module_router

router = module_router("/lab/nosql", "nosql")

# ── Données fictives ──────────────────────────────────────────────────────────

# Collection simulée — aucun accès base de données réelle.
_USERS: list[dict[str, str]] = [
    {"login": "admin", "passwd": "supersecret"},
    {"login": "alice", "passwd": "alice2024"},
]

# Opérateurs MongoDB reconnus (sous-ensemble des opérateurs de comparaison/logiques).
_MONGO_OPERATORS = frozenset({
    "ne", "gt", "lt", "gte", "lte", "exists",
    "in", "nin", "all", "nor", "or", "and",
    "size", "type", "mod", "where", "regex",
})

# Regex pour détecter un opérateur MongoDB dans un nom de paramètre.
# Exemple : "passwd[$ne]" → groups ("passwd", "$ne", "ne")
_OPERATOR_PARAM_RE = re.compile(
    r'^(.+)\[(\$(' + "|".join(sorted(_MONGO_OPERATORS)) + r'))\]$'
)

# Routes exposées dans l'index.
_ROUTES = [
    {
        "path": "/lab/nosql/auth",
        "methods": ["GET"],
        "description": "Authentification — login/passwd (vulnérable aux opérateurs MongoDB)",
    },
]


# ── Détection ─────────────────────────────────────────────────────────────────

def _detect_operator_params(query_params) -> list[dict]:
    """Retourne la liste des paramètres portant un opérateur MongoDB.

    Chaque entrée : {"base": "passwd", "operator": "$ne", "operand": "A"}.
    Les paramètres dont le nom contient "[" mais sans opérateur connu
    (ex. filter[status]) ne sont pas retournés.
    """
    results = []
    for name, value in query_params.multi_items():
        m = _OPERATOR_PARAM_RE.match(name)
        if m:
            results.append({
                "base": m.group(1),
                "operator": m.group(2),
                "operand": value,
            })
    return results


# ── Évaluation d'opérateur ────────────────────────────────────────────────────

def _eval_operator(field_value: str, operator: str, operand: str) -> bool:
    """Évalue un opérateur MongoDB sur une valeur de champ (comparaison lexicographique).

    Reproduit le comportement MongoDB sur des valeurs string de façon déterministe.
    """
    if operator == "$ne":
        return field_value != operand
    if operator == "$gt":
        return field_value > operand
    if operator == "$lt":
        return field_value < operand
    if operator == "$gte":
        return field_value >= operand
    if operator == "$lte":
        return field_value <= operand
    if operator == "$exists":
        # Le champ existe toujours dans notre collection fictive.
        return True
    if operator == "$in":
        # Opérande simplifiée : liste séparée par des virgules.
        return field_value in [v.strip() for v in operand.split(",")]
    if operator == "$nin":
        return field_value not in [v.strip() for v in operand.split(",")]
    # Opérateurs non simulés ($where, $regex, etc.) → refus par défaut.
    return False


# ── Requête simulée ───────────────────────────────────────────────────────────

def _build_query(query_params, operator_params: list[dict]) -> dict[str, Any]:
    """Construit la requête telle qu'elle serait interprétée par MongoDB.

    Les paramètres portant un opérateur sont transformés en expression
    opérateur : {field: {$op: operand}}.
    Les autres paramètres restent des correspondances exactes.
    """
    # Champs avec opérateur (clés "base" extraites)
    operator_fields = {p["base"] for p in operator_params}

    query: dict[str, Any] = {}

    # Paramètres normaux (correspondance exacte)
    for name, value in query_params.items():
        if _OPERATOR_PARAM_RE.match(name):
            continue  # traité ci-dessous
        if name in operator_fields:
            continue  # l'opérateur prend le dessus
        query[name] = value

    # Paramètres avec opérateur
    for p in operator_params:
        query[p["base"]] = {p["operator"]: p["operand"]}

    return query


def _execute_query(query: dict[str, Any]) -> list[dict]:
    """Exécute la requête simulée contre la collection fictive.

    Chaque champ de la query doit correspondre pour qu'un utilisateur
    soit retourné. Correspondance exacte ou opérateur selon le type de valeur.
    """
    results = []
    for user in _USERS:
        match = True
        for field, expr in query.items():
            if field not in user:
                match = False
                break
            if isinstance(expr, dict):
                # Expression opérateur : {$op: operand}
                for op, operand in expr.items():
                    if not _eval_operator(user[field], op, operand):
                        match = False
                        break
            else:
                # Correspondance exacte
                if user[field] != expr:
                    match = False
                    break
            if not match:
                break
        if match:
            results.append(user)
    return results


# ── Routes ────────────────────────────────────────────────────────────────────

@router.get("/")
async def nosql_index(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)
    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "nosql", "mode": "observe", "observed": True,
                             "correlation_id": cid})
    return JSONResponse({
        "module": "nosql",
        "mode": mode.value,
        "routes": _ROUTES,
        "vulnerability": (
            "Absence de validation des noms de paramètres. "
            "Un attaquant peut injecter des opérateurs MongoDB "
            "(ex. passwd[$ne]=A) pour modifier la sémantique de la requête."
        ),
        "correlation_id": cid,
    })


@router.get("/auth")
async def nosql_auth(request: Request) -> JSONResponse:
    mode = get_mode()
    cid = _correlation_id(request)

    if mode == TargetMode.OBSERVE:
        return JSONResponse({"module": "nosql", "mode": "observe", "observed": True,
                             "correlation_id": cid})

    operator_params = _detect_operator_params(request.query_params)
    injection_detected = len(operator_params) > 0

    # ── Mode SECURE : validation applicative ──────────────────────────────────
    if mode == TargetMode.SECURE:
        if injection_detected:
            return JSONResponse(
                {
                    "module": "nosql",
                    "mode": "secure",
                    "blocked": True,
                    "reason": "nosql-operator-injection",
                    "protection_layer": "application",
                    "detected_operators": [
                        {"param": p["base"], "operator": p["operator"]}
                        for p in operator_params
                    ],
                    "correlation_id": cid,
                },
                status_code=400,
            )
        # Pas d'injection → authentification normale
        login = request.query_params.get("login", "")
        passwd = request.query_params.get("passwd", "")
        matched = [u for u in _USERS if u["login"] == login and u["passwd"] == passwd]
        return JSONResponse({
            "module": "nosql",
            "mode": "secure",
            "blocked": False,
            "authenticated": len(matched) > 0,
            "protection_layer": "application",
            "correlation_id": cid,
        })

    # ── Mode SIMULATE : montrer la requête sans exécution ─────────────────────
    if mode == TargetMode.SIMULATE:
        query = _build_query(request.query_params, operator_params)
        return JSONResponse({
            "module": "nosql",
            "mode": "simulate",
            "injection_detected": injection_detected,
            "simulated_query": query,
            "note": (
                "En mode simulate, la requête est construite mais non exécutée. "
                "En mode vulnerable, elle serait évaluée contre la collection."
            ),
            "correlation_id": cid,
        })

    # ── Mode VULNERABLE : exécution de la requête simulée ────────────────────
    # (mode SIMULATE déjà traité, on est forcément en VULNERABLE ici)
    query = _build_query(request.query_params, operator_params)
    matched_users = _execute_query(query)
    authenticated = len(matched_users) > 0

    response: dict[str, Any] = {
        "module": "nosql",
        "mode": "vulnerable",
        "authenticated": authenticated,
        "injection_detected": injection_detected,
        "simulated_query": query,
        "correlation_id": cid,
    }
    if authenticated:
        # Retourner le login du premier utilisateur correspondant, jamais le mot de passe.
        response["matched_user"] = {"login": matched_users[0]["login"]}
        if injection_detected:
            response["simulated_effect"] = "auth-bypass"
    return JSONResponse(response)
