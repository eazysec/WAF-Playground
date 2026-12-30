"""
tests/lot14/test_tdd_lot14_f62.py — TDD F62 : Journey Declarative

Périmètre :
- _build_workshop() : parse et valide nature, destination_path, destination_tab, destination_label
- Métadonnées invalides → metadata_warnings, atelier toujours accessible (consultable)
- POST /api/learning/workshops/{id}/start : réponse enrichie avec les nouveaux champs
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
from backend.api.routers.learning import _build_workshop
from backend.infrastructure.db.models import Base
from backend.infrastructure.db.session import get_db


# ── Helpers ────────────────────────────────────────────────────────────────────

def _write_workshop(tmp_path: Path, frontmatter: str, body: str = "# W-TEST\n\nContenu.") -> Path:
    """Écrit un fichier markdown d'atelier et retourne son chemin."""
    p = tmp_path / "W-TEST.md"
    p.write_text(f"---\n{frontmatter.strip()}\n---\n\n{body}", encoding="utf-8")
    return p


def _make_app(tmp_path: Path, db_path: Path | None = None):
    """Crée un FastAPI + TestClient avec le router learning pointant sur tmp_path."""
    engine = create_engine(f"sqlite:///{db_path or tmp_path / 'test.db'}")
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

    # Redirige _workshops_root vers tmp_path
    learning_router._workshops_root_override = tmp_path
    return TestClient(app, raise_server_exceptions=False)


# ── T-F62-B1 : nature=theoretical, pas de destination ──────────────────────────

class TestBuildWorkshopNatureTheoretical:
    """theoretical → pas de CTA, pas de destination, pas de warning."""

    def test_nature_parsed(self, tmp_path):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: theoretical
niveau: 1/5
duree: 30 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["nature"] == "theoretical"
        assert w["destination_path"] is None
        assert w["destination_tab"] is None
        assert w["destination_label"] is None
        assert w["metadata_warnings"] == []


# ── T-F62-B2 : practical + destination_path valide ─────────────────────────────

class TestBuildWorkshopPracticalValidDestination:
    """practical + destination_path valide → champs remplis, pas de warning."""

    def test_destination_path_valid(self, tmp_path):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
destination_path: /benchmark
destination_label: Benchmark
niveau: 4/5
duree: 90 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["nature"] == "practical"
        assert w["destination_path"] == "/benchmark"
        assert w["destination_tab"] is None
        assert w["destination_label"] == "Benchmark"
        assert w["metadata_warnings"] == []

    def test_destination_path_with_valid_tab(self, tmp_path):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
destination_path: /investigation
destination_tab: playground
destination_label: Playground
niveau: 2/5
duree: 30 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["destination_path"] == "/investigation"
        assert w["destination_tab"] == "playground"
        assert w["metadata_warnings"] == []


# ── T-F62-B3 : destination_path invalide → warning, champ None ─────────────────

class TestBuildWorkshopInvalidDestinationPath:
    """destination_path hors allowlist → metadata_warnings non vide, path=None."""

    def test_invalid_path_produces_warning(self, tmp_path):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /evil/path
destination_label: Evil
niveau: 2/5
duree: 30 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["destination_path"] is None
        assert len(w["metadata_warnings"]) >= 1
        assert any("destination_path" in msg for msg in w["metadata_warnings"])

    def test_invalid_path_workshop_still_readable(self, tmp_path):
        """Atelier consultable même avec métadonnées invalides."""
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /not/allowed
niveau: 2/5
duree: 30 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["id"] == "W-TEST"
        assert w["status"] == "READY"


# ── T-F62-B4 : destination_tab invalide → warning, tab=None ───────────────────

class TestBuildWorkshopInvalidDestinationTab:
    """destination_tab hors allowlist → metadata_warnings, tab=None."""

    def test_invalid_tab_produces_warning(self, tmp_path):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
destination_path: /investigation
destination_tab: hacked
destination_label: Hacked
niveau: 2/5
duree: 30 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["destination_tab"] is None
        assert any("destination_tab" in msg for msg in w["metadata_warnings"])

    def test_valid_tab_on_non_tabbed_path_produces_warning(self, tmp_path):
        """Tab déclaré sur un path sans onglets (/benchmark) → warning."""
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: [detection]
requires_checkpoint: false
nature: practical
destination_path: /benchmark
destination_tab: playground
destination_label: Benchmark
niveau: 4/5
duree: 90 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["destination_tab"] is None
        assert any("destination_tab" in msg for msg in w["metadata_warnings"])


# ── T-F62-B5 : POST /start retourne nature + destination ──────────────────────

class TestStartReturnsDestinationFields:
    """POST /start : réponse inclut nature, destination_path, destination_tab, destination_label."""

    def test_start_no_checkpoint_returns_destination(self, tmp_path, monkeypatch):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /benchmark
destination_label: Benchmark
niveau: 4/5
duree: 90 min
modalites: [guidée]
""")
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path)
        client = _make_app(tmp_path)
        resp = client.post("/api/learning/workshops/W-TEST/start")
        assert resp.status_code == 200
        body = resp.json()
        assert body["ok"] is True
        assert body["nature"] == "practical"
        assert body["destination_path"] == "/benchmark"
        assert body["destination_tab"] is None
        assert body["destination_label"] == "Benchmark"


# ── T-F62-B6 : atelier consultable malgré warnings ────────────────────────────

class TestWorkshopAccessibleDespiteWarnings:
    """GET /api/learning/workshops/{id} accessible même avec métadonnées invalides."""

    def test_get_workshop_with_invalid_metadata_returns_200(self, tmp_path, monkeypatch):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /this/path/is/not/allowed
niveau: 2/5
duree: 30 min
modalites: [guidée]
""")
        monkeypatch.setattr(learning_router, "_workshops_root", lambda: tmp_path)
        client = _make_app(tmp_path)
        resp = client.get("/api/learning/workshops/W-TEST")
        assert resp.status_code == 200
        body = resp.json()
        assert body["id"] == "W-TEST"
        # Warnings présents dans la réponse
        assert "metadata_warnings" in body
        assert len(body["metadata_warnings"]) >= 1
        # content_md toujours présent
        assert "content_md" in body


# ── T-F62-B7 : destination_path=/checkpoints → valide ────────────────────────

class TestBuildWorkshopCheckpointsPath:
    """/checkpoints dans l'allowlist → destination_path retourné sans warning."""

    def test_checkpoints_path_valid(self, tmp_path):
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /checkpoints
destination_label: Checkpoints
niveau: 2/5
duree: 40 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        assert w is not None
        assert w["destination_path"] == "/checkpoints"
        assert w["metadata_warnings"] == []

    def test_checkpoints_path_produces_no_warning(self, tmp_path):
        """Test négatif : avant l'ajout du path, un warning serait présent."""
        p = _write_workshop(tmp_path, """
id: W-TEST
version: "1.0"
status: READY
required_capabilities: []
requires_checkpoint: false
nature: practical
destination_path: /checkpoints
niveau: 2/5
duree: 30 min
modalites: [guidée]
""")
        w = _build_workshop(p)
        # Doit être dans l'allowlist → pas de warning "destination_path invalide"
        dest_warnings = [m for m in w["metadata_warnings"] if "destination_path" in m]
        assert dest_warnings == [], f"Warning inattendu : {dest_warnings}"
