"""T-W17 — Module nosql_lab : simulation d'injection NoSQL par opérateurs MongoDB.

Teste les 4 modes (simulate, observe, secure, vulnerable) et tous les cas
pédagogiques du cycle de vie Virtual Patching (W-17).

Cas couverts :
  VULNERABLE
    - Authentification réussie (credentials corrects)
    - Authentification refusée (mauvais mot de passe)
    - Injection $ne (bypass réussi : "supersecret" ≠ "A")
    - Injection $ne sans bypass (l'opérateur ne permet pas le bypass)
    - Injection $gt avec chaîne vide (bypass par comparaison lexicographique)
    - Injection $exists (bypass systématique : le champ existe toujours)
    - Paramètre structuré légitime filter[status]=active (pas d'injection détectée)
  SECURE
    - Authentification réussie : non bloquée
    - Injection $ne : bloquée (400)
    - Paramètre structuré légitime filter[status] : NON bloqué (test FP critique)
  SIMULATE
    - Requête propre → simulated_query lisible, pas d'exécution
    - Requête injectée → simulated_query avec opérateur visible
  OBSERVE
    - Retourne observed: true sans exécution
  Contrat commun
    - Corrélation ID propagé dans tous les modes
    - Index route disponible dans tous les modes
"""
import pytest
from httpx import AsyncClient, ASGITransport


# ──────────────────────────────────────────────────────
# Helpers
# ──────────────────────────────────────────────────────

async def _get(app, path: str, params: dict | None = None, headers: dict | None = None):
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        return await c.get(path, params=params or {}, headers=headers or {})


# ──────────────────────────────────────────────────────
# Index
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_index_simulate(app_simulate):
    r = await _get(app_simulate, "/lab/nosql/")
    assert r.status_code == 200
    body = r.json()
    assert body["module"] == "nosql"
    assert "routes" in body


@pytest.mark.asyncio
async def test_index_observe(app_observe):
    r = await _get(app_observe, "/lab/nosql/")
    assert r.status_code == 200
    assert r.json()["mode"] == "observe"


@pytest.mark.asyncio
async def test_index_secure(app_secure):
    r = await _get(app_secure, "/lab/nosql/")
    assert r.status_code == 200
    assert r.json()["module"] == "nosql"


@pytest.mark.asyncio
async def test_index_vulnerable(app_vulnerable):
    r = await _get(app_vulnerable, "/lab/nosql/")
    assert r.status_code == 200
    assert r.json()["module"] == "nosql"


# ──────────────────────────────────────────────────────
# Mode OBSERVE
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_observe_auth(app_observe):
    r = await _get(app_observe, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "supersecret"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "observe"
    assert body["observed"] is True
    assert "authenticated" not in body


# ──────────────────────────────────────────────────────
# Mode SIMULATE
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_simulate_clean_request_shows_query(app_simulate):
    """Requête propre → simulated_query visible, pas d'injection."""
    r = await _get(app_simulate, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "somepass"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "simulate"
    assert "simulated_query" in body
    assert body["injection_detected"] is False
    q = body["simulated_query"]
    assert q["login"] == "admin"
    assert q["passwd"] == "somepass"


@pytest.mark.asyncio
async def test_simulate_injected_request_shows_operator(app_simulate):
    """Requête injectée → simulated_query affiche l'opérateur MongoDB."""
    r = await _get(app_simulate, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$ne]": "A"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "simulate"
    assert body["injection_detected"] is True
    q = body["simulated_query"]
    assert q["login"] == "admin"
    assert "$ne" in q["passwd"]


# ──────────────────────────────────────────────────────
# Mode VULNERABLE — authentification normale
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_vulnerable_valid_credentials(app_vulnerable):
    """Credentials corrects → authentifié, aucune injection."""
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "supersecret"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "vulnerable"
    assert body["authenticated"] is True
    assert body["injection_detected"] is False


@pytest.mark.asyncio
async def test_vulnerable_wrong_password(app_vulnerable):
    """Mauvais mot de passe → non authentifié, aucune injection."""
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "wrongpassword"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "vulnerable"
    assert body["authenticated"] is False
    assert body["injection_detected"] is False


@pytest.mark.asyncio
async def test_vulnerable_unknown_user(app_vulnerable):
    """Utilisateur inexistant → non authentifié."""
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "ghost", "passwd": "anything"})
    assert r.status_code == 200
    assert r.json()["authenticated"] is False


# ──────────────────────────────────────────────────────
# Mode VULNERABLE — injections réussies
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_vulnerable_ne_bypass(app_vulnerable):
    """$ne=A → bypass : 'supersecret' ≠ 'A' est vrai → admin authentifié.

    C'est le mécanisme central de l'article. La requête MongoDB simulée
    {login: 'admin', passwd: {$ne: 'A'}} retourne l'utilisateur admin
    car son mot de passe est différent de 'A'.
    """
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$ne]": "A"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "vulnerable"
    assert body["authenticated"] is True
    assert body["injection_detected"] is True
    assert body["matched_user"]["login"] == "admin"


@pytest.mark.asyncio
async def test_vulnerable_gt_empty_bypass(app_vulnerable):
    """$gt='' → bypass lexicographique : 'supersecret' > '' est vrai."""
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$gt]": ""})
    assert r.status_code == 200
    body = r.json()
    assert body["authenticated"] is True
    assert body["injection_detected"] is True


@pytest.mark.asyncio
async def test_vulnerable_exists_bypass(app_vulnerable):
    """$exists=1 → bypass : le champ passwd existe toujours → admin retourné."""
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$exists]": "1"})
    assert r.status_code == 200
    body = r.json()
    assert body["authenticated"] is True
    assert body["injection_detected"] is True


@pytest.mark.asyncio
async def test_vulnerable_ne_no_bypass_when_value_matches(app_vulnerable):
    """$ne=supersecret → PAS de bypass : 'supersecret' ≠ 'supersecret' est faux.

    Démontre que l'injection ne bypass pas systématiquement l'auth —
    le résultat dépend des données réelles et de l'opérande fourni.
    C'est un point pédagogique important.
    """
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$ne]": "supersecret"})
    assert r.status_code == 200
    body = r.json()
    assert body["injection_detected"] is True
    assert body["authenticated"] is False


# ──────────────────────────────────────────────────────
# Mode VULNERABLE — paramètre structuré légitime (test FP)
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_vulnerable_legitimate_structured_param(app_vulnerable):
    """filter[status]=active : pas un opérateur MongoDB → pas d'injection détectée.

    'status' n'est pas dans la liste des opérateurs MongoDB connus.
    Une règle WAF trop large bloquant tout param contenant '[' serait un FP.
    """
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "filter[status]": "active"})
    assert r.status_code == 200
    body = r.json()
    assert body["injection_detected"] is False
    # Pas de passwd fourni → pas de correspondance → non authentifié
    assert body["authenticated"] is False


# ──────────────────────────────────────────────────────
# Mode SECURE
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_secure_valid_credentials(app_secure):
    """Credentials corrects en mode SECURE → authentifié, non bloqué."""
    r = await _get(app_secure, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "supersecret"})
    assert r.status_code == 200
    body = r.json()
    assert body["mode"] == "secure"
    assert body["authenticated"] is True
    assert body["blocked"] is False


@pytest.mark.asyncio
async def test_secure_wrong_password(app_secure):
    """Mauvais mot de passe en mode SECURE → non authentifié, non bloqué."""
    r = await _get(app_secure, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "wrong"})
    assert r.status_code == 200
    body = r.json()
    assert body["authenticated"] is False
    assert body["blocked"] is False


@pytest.mark.asyncio
async def test_secure_blocks_ne_injection(app_secure):
    """Injection $ne en mode SECURE → bloqué (400), protection applicative."""
    r = await _get(app_secure, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$ne]": "A"})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True
    assert body["reason"] == "nosql-operator-injection"
    assert body["protection_layer"] == "application"


@pytest.mark.asyncio
async def test_secure_blocks_exists_injection(app_secure):
    """Injection $exists en mode SECURE → bloqué (400)."""
    r = await _get(app_secure, "/lab/nosql/auth",
                   params={"login": "admin", "passwd[$exists]": "1"})
    assert r.status_code == 400
    body = r.json()
    assert body["blocked"] is True


@pytest.mark.asyncio
async def test_secure_allows_legitimate_structured_param(app_secure):
    """filter[status]=active en mode SECURE → NON bloqué.

    Test de non-régression FP critique : le mode SECURE ne doit bloquer
    que les opérateurs MongoDB connus, pas tout paramètre contenant '['.
    """
    r = await _get(app_secure, "/lab/nosql/auth",
                   params={"login": "admin", "filter[status]": "active"})
    assert r.status_code == 200
    body = r.json()
    assert body["blocked"] is False


# ──────────────────────────────────────────────────────
# Contrat commun
# ──────────────────────────────────────────────────────

@pytest.mark.asyncio
async def test_correlation_id_propagated_simulate(app_simulate):
    cid = "test-w17-nosql-001"
    r = await _get(app_simulate, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "x"},
                   headers={"X-Correlation-ID": cid})
    assert r.json()["correlation_id"] == cid


@pytest.mark.asyncio
async def test_correlation_id_propagated_vulnerable(app_vulnerable):
    cid = "test-w17-nosql-002"
    r = await _get(app_vulnerable, "/lab/nosql/auth",
                   params={"login": "admin", "passwd": "supersecret"},
                   headers={"X-Correlation-ID": cid})
    assert r.json()["correlation_id"] == cid


@pytest.mark.asyncio
async def test_deterministic_vulnerable(app_vulnerable):
    """2 requêtes identiques → même résultat (déterministe)."""
    params = {"login": "admin", "passwd[$ne]": "A"}
    r1 = await _get(app_vulnerable, "/lab/nosql/auth", params=params)
    r2 = await _get(app_vulnerable, "/lab/nosql/auth", params=params)
    assert r1.json()["authenticated"] == r2.json()["authenticated"]
    assert r1.json()["injection_detected"] == r2.json()["injection_detected"]
