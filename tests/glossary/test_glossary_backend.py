"""
tests/glossary/test_glossary_backend.py — Tests backend du glossaire bilingue.

Périmètre :
- GET /api/learning/glossary : réponse, tri alphabétique, ETag, lang=en
- Validation souple : entrées invalides exclues individuellement
- Glossaire absent, vide, YAML invalide → 200 + liste vide
- IDs dupliqués → 1 seule entrée retenue
- lang inconnu → repli sur fr
- Non-régression : GET /api/learning/workshops non affecté
"""
from __future__ import annotations

import textwrap
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.routers import learning as learning_router
from backend.infrastructure.db.models import Base
from backend.infrastructure.db.session import get_db


# ── Helpers ────────────────────────────────────────────────────────────────────

def _make_client(tmp_path: Path, glossary_content: str | None = None) -> TestClient:
    """Crée un TestClient avec learning_root pointant sur tmp_path.

    Si glossary_content est None : pas de fichier glossary.yaml créé.
    Si glossary_content est "" : fichier vide créé.
    Sinon : glossary.yaml créé avec le contenu fourni.
    """
    if glossary_content is not None:
        (tmp_path / "glossary.yaml").write_text(glossary_content, encoding="utf-8")

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(engine)

    app = FastAPI()
    app.include_router(learning_router.router, prefix="/api")

    def override_db():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override_db

    # Redirige _glossary_path vers tmp_path/glossary.yaml
    # et _workshops_root vers tmp_path (répertoire vide → liste vide)
    original_glossary_path = learning_router._glossary_path
    original_workshops_root = learning_router._workshops_root

    learning_router._glossary_path = lambda: tmp_path / "glossary.yaml"
    learning_router._workshops_root = lambda: tmp_path / "workshops"
    (tmp_path / "workshops").mkdir(exist_ok=True)

    client = TestClient(app, raise_server_exceptions=False)

    # Rétablir les fonctions originales après création du client
    # (le client capture l'état du module au moment de l'appel)
    learning_router._glossary_path = original_glossary_path
    learning_router._workshops_root = original_workshops_root

    return client


def _valid_yaml(entries: list[dict]) -> str:
    """Génère un YAML valide à partir d'une liste de dicts Python."""
    import yaml
    return yaml.dump(entries, allow_unicode=True, default_flow_style=False)


def _make_entry(
    id: str = "test-entry",
    level: str = "fondamental",
    domain: str = "waf",
    term_fr: str = "Terme test",
    definition_fr: str = "Définition test.",
    aliases_fr: list[str] | None = None,
    term_en: str = "Test term",
    definition_en: str = "Test definition.",
) -> dict:
    """Crée une entrée de glossaire valide."""
    return {
        "id": id,
        "level": level,
        "domain": domain,
        "fr": {
            "term": term_fr,
            "definition": definition_fr,
            "aliases": aliases_fr or [],
        },
        "en": {
            "term": term_en,
            "definition": definition_en,
            "aliases": [],
        },
    }


# ── T-GLOSS-01 : Glossaire valide → 200 + items triés ─────────────────────────

class TestGlossaryValid:
    """Glossaire YAML valide : réponse 200, items présents, tri alphabétique."""

    def test_returns_200(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="waf", term_fr="WAF"),
            _make_entry(id="xss", term_fr="XSS"),
        ])
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")

        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        Session = sessionmaker(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: Session()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)

        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        data = r.json()
        assert "items" in data
        assert len(data["items"]) == 2

    def test_items_sorted_alphabetically(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="xss", term_fr="XSS (Cross-Site Scripting)"),
            _make_entry(id="bypass", term_fr="Bypass WAF"),
            _make_entry(id="anomaly", term_fr="Anomalie"),
        ])
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")

        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        Session = sessionmaker(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: Session()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)

        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        terms = [item["term"] for item in r.json()["items"]]
        assert terms == sorted(terms, key=str.lower)

    def test_entry_has_expected_fields(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(
                id="waf",
                term_fr="WAF",
                definition_fr="Pare-feu applicatif.",
                aliases_fr=["web application firewall"],
            )
        ])
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")

        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        Session = sessionmaker(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: Session()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)

        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/api/learning/glossary")
        item = r.json()["items"][0]
        assert item["id"] == "waf"
        assert item["term"] == "WAF"
        assert item["definition"] == "Pare-feu applicatif."
        assert "web application firewall" in item["aliases"]
        assert item["level"] == "fondamental"
        assert item["domain"] == "waf"


# ── T-GLOSS-02 : ETag ─────────────────────────────────────────────────────────

class TestGlossaryEtag:
    """ETag : présent dans la réponse, 304 si If-None-Match correspond."""

    def _setup_client(self, tmp_path, monkeypatch):
        content = _valid_yaml([_make_entry()])
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")
        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: sessionmaker(engine)()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)
        return TestClient(app, raise_server_exceptions=False)

    def test_etag_present(self, tmp_path, monkeypatch):
        client = self._setup_client(tmp_path, monkeypatch)
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        assert "etag" in r.headers

    def test_304_on_matching_etag(self, tmp_path, monkeypatch):
        client = self._setup_client(tmp_path, monkeypatch)
        r1 = client.get("/api/learning/glossary")
        etag = r1.headers["etag"]
        r2 = client.get("/api/learning/glossary", headers={"if-none-match": etag})
        assert r2.status_code == 304


# ── T-GLOSS-03 : lang=en ──────────────────────────────────────────────────────

class TestGlossaryLang:
    """lang=en → termes en anglais ; lang inconnu → repli sur fr."""

    def _setup(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="waf", term_fr="WAF (en français)", term_en="WAF (in English)")
        ])
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")
        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: sessionmaker(engine)()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)
        return TestClient(app, raise_server_exceptions=False)

    def test_lang_en_returns_english_term(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch)
        r = client.get("/api/learning/glossary?lang=en")
        assert r.status_code == 200
        assert r.json()["items"][0]["term"] == "WAF (in English)"

    def test_lang_fr_default(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch)
        r = client.get("/api/learning/glossary")
        assert r.json()["items"][0]["term"] == "WAF (en français)"

    def test_lang_unknown_falls_back_to_fr(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch)
        r = client.get("/api/learning/glossary?lang=xx")
        assert r.status_code == 200
        assert r.json()["items"][0]["term"] == "WAF (en français)"


# ── T-GLOSS-04 : Validation souple ────────────────────────────────────────────

class TestGlossaryValidation:
    """Validation souple : entrées invalides exclues, entrées valides retournées."""

    def _setup(self, tmp_path, monkeypatch, content: str):
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")
        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: sessionmaker(engine)()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)
        return TestClient(app, raise_server_exceptions=False)

    def test_invalid_level_entry_excluded(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="ok", term_fr="Valide"),
            _make_entry(id="bad", term_fr="Invalide", level="INEXISTANT"),
        ])
        client = self._setup(tmp_path, monkeypatch, content)
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        ids = [i["id"] for i in r.json()["items"]]
        assert "ok" in ids
        assert "bad" not in ids

    def test_invalid_domain_entry_excluded(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="ok", term_fr="Valide"),
            _make_entry(id="bad", term_fr="Invalide", domain="DOMAINE_INCONNU"),
        ])
        client = self._setup(tmp_path, monkeypatch, content)
        r = client.get("/api/learning/glossary")
        ids = [i["id"] for i in r.json()["items"]]
        assert "ok" in ids
        assert "bad" not in ids

    def test_missing_term_entry_excluded(self, tmp_path, monkeypatch):
        entry = _make_entry(id="bad")
        entry["fr"]["term"] = ""
        content = _valid_yaml([_make_entry(id="ok"), entry])
        client = self._setup(tmp_path, monkeypatch, content)
        r = client.get("/api/learning/glossary")
        ids = [i["id"] for i in r.json()["items"]]
        assert "ok" in ids
        assert "bad" not in ids

    def test_missing_id_entry_excluded(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="ok"),
            {"level": "fondamental", "domain": "waf", "fr": {"term": "X", "definition": "Y"}},
        ])
        client = self._setup(tmp_path, monkeypatch, content)
        r = client.get("/api/learning/glossary")
        assert len(r.json()["items"]) == 1
        assert r.json()["items"][0]["id"] == "ok"

    def test_duplicate_id_first_wins(self, tmp_path, monkeypatch):
        content = _valid_yaml([
            _make_entry(id="dup", term_fr="Premier"),
            _make_entry(id="dup", term_fr="Second"),
        ])
        client = self._setup(tmp_path, monkeypatch, content)
        r = client.get("/api/learning/glossary")
        items = r.json()["items"]
        assert len(items) == 1
        assert items[0]["term"] == "Premier"


# ── T-GLOSS-05 : Glossaire absent ou invalide ─────────────────────────────────

class TestGlossaryAbsentOrInvalid:
    """Glossaire absent, vide ou YAML invalide → 200 + liste vide."""

    def _setup(self, tmp_path, monkeypatch, content: str | None):
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")
        if content is not None:
            (tmp_path / "glossary.yaml").write_text(content, encoding="utf-8")
        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: sessionmaker(engine)()
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)
        return TestClient(app, raise_server_exceptions=False)

    def test_absent_returns_empty_list(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch, content=None)
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_yaml_not_a_list_returns_empty(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch, content="not_a_list: true\n")
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_invalid_yaml_returns_empty(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch, content="[invalid yaml\n  broken:")
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        assert r.json()["items"] == []

    def test_empty_list_returns_empty(self, tmp_path, monkeypatch):
        client = self._setup(tmp_path, monkeypatch, content="[]\n")
        r = client.get("/api/learning/glossary")
        assert r.status_code == 200
        assert r.json()["items"] == []


# ── T-GLOSS-06 : Contenu réel du glossary.yaml ────────────────────────────────

class TestGlossaryRealFile:
    """Teste learning/glossary.yaml réel : parseable, entrées valides, IDs uniques."""

    def test_real_file_loads_without_error(self):
        """Le glossary.yaml de référence est lisible et produit au moins 10 entrées valides."""
        import yaml
        from pathlib import Path

        gpath = Path(__file__).parent.parent.parent / "learning" / "glossary.yaml"
        assert gpath.exists(), f"learning/glossary.yaml introuvable : {gpath}"

        raw = gpath.read_text(encoding="utf-8")
        entries = yaml.safe_load(raw)
        assert isinstance(entries, list), "Le glossaire doit être une liste YAML"
        assert len(entries) >= 10, f"Attendu ≥10 entrées, obtenu {len(entries)}"

    def test_all_entries_have_required_fields(self):
        """Chaque entrée a id, level, domain, fr.term, fr.definition."""
        import yaml
        from pathlib import Path

        _VALID_LEVELS = {"fondamental", "intermédiaire", "avancé"}
        _VALID_DOMAINS = {"réseau", "sécurité", "waf", "outils", "métriques", "laboratoire"}

        gpath = Path(__file__).parent.parent.parent / "learning" / "glossary.yaml"
        entries = yaml.safe_load(gpath.read_text(encoding="utf-8"))

        for entry in entries:
            eid = entry.get("id", "?")
            assert entry.get("id"), f"id manquant : {entry}"
            assert entry.get("level") in _VALID_LEVELS, f"level invalide pour {eid}"
            assert entry.get("domain") in _VALID_DOMAINS, f"domain invalide pour {eid}"
            fr = entry.get("fr", {})
            assert fr.get("term"), f"fr.term manquant pour {eid}"
            assert fr.get("definition"), f"fr.definition manquant pour {eid}"

    def test_ids_are_unique(self):
        """Aucun id dupliqué dans learning/glossary.yaml."""
        import yaml
        from pathlib import Path

        gpath = Path(__file__).parent.parent.parent / "learning" / "glossary.yaml"
        entries = yaml.safe_load(gpath.read_text(encoding="utf-8"))

        ids = [e.get("id") for e in entries if isinstance(e, dict)]
        assert len(ids) == len(set(ids)), f"IDs dupliqués détectés : {[x for x in ids if ids.count(x) > 1]}"

    def test_tp_fp_fn_tn_entries_present(self):
        """Les 4 concepts TP/FP/FN/TN sont définis dans le glossaire."""
        import yaml
        from pathlib import Path

        gpath = Path(__file__).parent.parent.parent / "learning" / "glossary.yaml"
        entries = yaml.safe_load(gpath.read_text(encoding="utf-8"))
        ids = {e["id"] for e in entries if isinstance(e, dict) and "id" in e}

        for expected in ("vrai-positif", "faux-positif", "faux-negatif", "vrai-negatif"):
            assert expected in ids, f"Entrée '{expected}' manquante dans le glossaire"


# ── T-GLOSS-07 : Non-régression GET /api/learning/workshops ───────────────────

class TestGlossaryNonRegression:
    """Ajout de /glossary ne perturbe pas /workshops."""

    def test_workshops_still_works(self, tmp_path, monkeypatch):
        monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "no-glossary.yaml")
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path / "workshops")
        (tmp_path / "workshops").mkdir(exist_ok=True)

        engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
        Base.metadata.create_all(engine)
        app = FastAPI()
        app.include_router(learning_router.router, prefix="/api")
        app.dependency_overrides[get_db] = lambda: sessionmaker(engine)()

        client = TestClient(app, raise_server_exceptions=False)
        r = client.get("/api/learning/workshops")
        assert r.status_code == 200
        assert "items" in r.json()
