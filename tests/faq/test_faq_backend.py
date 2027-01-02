"""
tests/faq/test_faq_backend.py — Tests backend de la FAQ « Aide et dépannage ».

Périmètre :
- GET /api/learning/faq : liste vide, articles FR/EN, fallback lang, ETag, parsing robuste
- GET /api/learning/faq/{id} : article avec corps, fallback FR, 404 ID inconnu
- Isolation : la route FAQ n'affecte pas GET /api/learning/workshops
- Découplage : aucun module du backend (hors learning.py) n'importe les fonctions FAQ
"""
from __future__ import annotations

import ast
from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.routers import learning as learning_router
from backend.infrastructure.db.models import Base
from backend.infrastructure.db.session import get_db


# ── Fixture ────────────────────────────────────────────────────────────────────

@pytest.fixture
def faq_client(tmp_path, monkeypatch):
    """Client de test avec _faq_root et _workshops_root pointant sur tmp_path.

    L'override est maintenu pendant toute la durée du test (monkeypatch).
    Retourne (client, faq_dir).
    """
    faq_dir = tmp_path / "faq"
    faq_dir.mkdir()
    workshops_dir = tmp_path / "workshops"
    workshops_dir.mkdir()

    monkeypatch.setattr(learning_router, "_faq_root", lambda: faq_dir)
    monkeypatch.setattr(learning_router, "_workshops_root", lambda: workshops_dir)
    monkeypatch.setattr(learning_router, "_glossary_path", lambda: tmp_path / "glossary.yaml")

    engine = create_engine(f"sqlite:///{tmp_path / 'test.db'}")
    Base.metadata.create_all(engine)
    Session = sessionmaker(engine)

    app = FastAPI()
    app.include_router(learning_router.router, prefix="/api")
    app.dependency_overrides[get_db] = lambda: Session()

    client = TestClient(app, raise_server_exceptions=False)
    return client, faq_dir


# ── Helpers ────────────────────────────────────────────────────────────────────

def _write_article(faq_dir: Path, article_id: str, lang: str, **fm_overrides) -> Path:
    """Écrit un fichier FAQ valide avec les champs fournis."""
    defaults: dict[str, str] = {
        "id": article_id,
        "title": f"Titre {article_id}",
        "lang": lang,
        "audience": "[admin]",
        "domain": "Infrastructure et déploiement",
        "topics": "[démarrage du lab, configuration]",
        "status": "DRAFT",
        "summary": f"Résumé court pour {article_id}.",
    }
    defaults.update({k: str(v) for k, v in fm_overrides.items()})

    lines = ["---"]
    for k, v in defaults.items():
        if v != "":  # ne pas écrire les champs vides (ex. title="" pour tester l'absence)
            lines.append(f"{k}: {v}")
    lines.append("---")
    lines.append("")
    lines.append("## Symptômes")
    lines.append("")
    lines.append("Le backend ne démarre pas.")

    content = "\n".join(lines)
    path = faq_dir / f"{article_id}.{lang}.md"
    path.write_text(content, encoding="utf-8")
    return path


# ── Tests GET /api/learning/faq ───────────────────────────────────────────────

def test_faq_list_empty_directory(faq_client):
    """Répertoire FAQ vide → 200 + liste vide."""
    client, _ = faq_client
    r = client.get("/api/learning/faq")
    assert r.status_code == 200
    assert r.json() == {"items": []}


def test_faq_list_one_fr_article(faq_client):
    """1 article FR → retourné avec les bons champs."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr",
                   status="QUALIFIED",
                   qualified_ref="docs/preuves/T-test.md")

    r = client.get("/api/learning/faq?lang=fr")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    art = items[0]
    assert art["id"] == "FAQ-DEPLOY-01"
    assert art["lang"] == "fr"
    assert art["lang_actual"] == "fr"
    assert art["status"] == "QUALIFIED"
    assert art["qualified_ref"] == "docs/preuves/T-test.md"
    assert "summary" in art
    assert "domain" in art
    assert "topics" in art
    assert "audience" in art
    assert "themes" not in art


def test_faq_list_fr_and_en_article(faq_client):
    """Article FR + EN : GET ?lang=en retourne le EN avec lang_actual=en."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr", title="Titre FR")
    _write_article(faq_dir, "FAQ-DEPLOY-01", "en", title="Title EN")

    r = client.get("/api/learning/faq?lang=en")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    art = items[0]
    assert art["lang"] == "en"
    assert art["lang_actual"] == "en"
    assert art["title"] == "Title EN"


def test_faq_list_fallback_fr_when_en_absent(faq_client):
    """lang=en demandé mais .en.md absent → fallback FR avec lang_actual=fr."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr", title="Titre FR seulement")

    r = client.get("/api/learning/faq?lang=en")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["lang_actual"] == "fr"
    assert items[0]["title"] == "Titre FR seulement"


def test_faq_list_invalid_article_skipped(faq_client):
    """Fichier sans frontmatter et fichier sans title → ignorés, les autres retournés."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-VALID-01", "fr", title="Article valide")

    # Fichier sans frontmatter
    (faq_dir / "FAQ-INVALID-01.fr.md").write_text(
        "Pas de frontmatter ici\n\nContenu libre.", encoding="utf-8"
    )
    # Fichier sans title (non écrit si "")
    (faq_dir / "FAQ-NOTITLE-01.fr.md").write_text(
        "---\nid: FAQ-NOTITLE-01\nsummary: Résumé.\n---\n\nContenu.", encoding="utf-8"
    )

    r = client.get("/api/learning/faq?lang=fr")
    assert r.status_code == 200
    items = r.json()["items"]
    ids = [it["id"] for it in items]
    assert "FAQ-VALID-01" in ids
    assert "FAQ-INVALID-01" not in ids
    assert "FAQ-NOTITLE-01" not in ids


def test_faq_list_missing_domain_skipped(faq_client):
    """Article sans champ domain → ignoré ; article valide retourné."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-VALID-01", "fr", title="Article valide")
    # Article sans domain
    (faq_dir / "FAQ-NODOMAIN-01.fr.md").write_text(
        "---\nid: FAQ-NODOMAIN-01\ntitle: Sans domaine\nlang: fr\n"
        "topics:\n  - sujet\nsummary: Résumé.\nstatus: DRAFT\n---\n\nContenu.",
        encoding="utf-8",
    )

    r = client.get("/api/learning/faq?lang=fr")
    assert r.status_code == 200
    ids = [it["id"] for it in r.json()["items"]]
    assert "FAQ-VALID-01" in ids
    assert "FAQ-NODOMAIN-01" not in ids


def test_faq_article_has_domain_and_topics(faq_client):
    """GET /api/learning/faq/{id} retourne domain et topics, pas themes."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr",
                   domain="Infrastructure et déploiement",
                   topics="[démarrage du lab, configuration]")

    r = client.get("/api/learning/faq/FAQ-DEPLOY-01?lang=fr")
    assert r.status_code == 200
    data = r.json()
    assert data["domain"] == "Infrastructure et déploiement"
    assert "démarrage du lab" in data["topics"]
    assert "themes" not in data


def test_faq_list_etag_304(faq_client):
    """ETag : second appel avec If-None-Match identique → 304."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr")

    r1 = client.get("/api/learning/faq?lang=fr")
    assert r1.status_code == 200
    etag = r1.headers.get("etag")
    assert etag

    r2 = client.get("/api/learning/faq?lang=fr", headers={"If-None-Match": etag})
    assert r2.status_code == 304


def test_faq_list_unknown_lang_fallback_fr(faq_client):
    """lang non reconnu → repli sur fr."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr")

    r = client.get("/api/learning/faq?lang=zz")
    assert r.status_code == 200
    items = r.json()["items"]
    assert len(items) == 1
    assert items[0]["lang_actual"] == "fr"


# ── Tests GET /api/learning/faq/{id} ─────────────────────────────────────────

def test_faq_article_with_content(faq_client):
    """GET /api/learning/faq/{id} retourne content_md."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr")

    r = client.get("/api/learning/faq/FAQ-DEPLOY-01?lang=fr")
    assert r.status_code == 200
    data = r.json()
    assert data["id"] == "FAQ-DEPLOY-01"
    assert "content_md" in data
    assert "Symptômes" in data["content_md"]


def test_faq_article_404_unknown_id(faq_client):
    """ID inconnu → 404."""
    client, _ = faq_client
    r = client.get("/api/learning/faq/INCONNU-99?lang=fr")
    assert r.status_code == 404


# ── Test isolation : FAQ n'affecte pas workshops ──────────────────────────────

def test_faq_does_not_affect_workshops(faq_client):
    """GET /api/learning/workshops fonctionne normalement même si la FAQ a des articles."""
    client, faq_dir = faq_client
    _write_article(faq_dir, "FAQ-DEPLOY-01", "fr")

    r = client.get("/api/learning/workshops")
    assert r.status_code == 200
    assert r.json() == {"items": []}


# ── Test découplage : aucun import de learning depuis les autres modules ───────

def test_faq_no_reverse_import():
    """Vérifier qu'aucun module du backend (hors learning.py) n'importe les symboles FAQ.

    Ce test vérifie l'invariant de découplage : le cœur du lab ignore la FAQ.
    Inspecte statiquement les imports de plusieurs modules critiques.
    """
    backend_root = Path(__file__).parent.parent.parent / "src" / "backend"
    modules_to_check = [
        backend_root / "main.py",
        backend_root / "api" / "routers" / "playground.py",
        backend_root / "api" / "routers" / "experiments.py",
        backend_root / "api" / "routers" / "waf_config.py",
        backend_root / "api" / "routers" / "adapters.py",
    ]

    faq_imports_found: list[str] = []
    for module_path in modules_to_check:
        if not module_path.exists():
            continue
        source = module_path.read_text(encoding="utf-8")
        try:
            tree = ast.parse(source)
        except SyntaxError:
            continue
        for node in ast.walk(tree):
            if isinstance(node, ast.ImportFrom) and node.module:
                if "learning" in node.module:
                    faq_imports_found.append(f"{module_path.name}: from {node.module} import ...")

    assert faq_imports_found == [], (
        f"Import(s) non autorisé(s) de learning depuis d'autres modules : {faq_imports_found}"
    )
