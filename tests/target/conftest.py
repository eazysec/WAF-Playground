"""Fixtures pour les tests playground-target."""
import os
import tempfile
import pytest
from httpx import AsyncClient, ASGITransport


@pytest.fixture
def tmp_data_dir(tmp_path, monkeypatch):
    """Répertoire de données temporaire + env vars de test."""
    monkeypatch.setenv("WAF_TARGET_DATA_DIR", str(tmp_path / "target"))
    monkeypatch.setenv("WAF_TARGET_MAX_CAPTURE_BYTES", "4096")
    monkeypatch.setenv("WAF_BACKEND_URL", "http://localhost:19999")  # port inutilisé
    monkeypatch.setenv("WAF_TARGET_MAX_RETRIES", "0")  # pas de retry en test
    return tmp_path / "target"


@pytest.fixture
def simulate_mode(monkeypatch):
    monkeypatch.setenv("WAF_TARGET_MODE", "simulate")


@pytest.fixture
def observe_mode(monkeypatch):
    monkeypatch.setenv("WAF_TARGET_MODE", "observe")


@pytest.fixture
def secure_mode(monkeypatch):
    monkeypatch.setenv("WAF_TARGET_MODE", "secure")


@pytest.fixture
def vulnerable_mode(monkeypatch):
    monkeypatch.setenv("WAF_TARGET_MODE", "vulnerable")
    monkeypatch.setenv("WAF_TARGET_VULNERABLE_AUTHORIZED", "1")


@pytest.fixture
async def app_simulate(tmp_data_dir, simulate_mode):
    """App FastAPI en mode Simulate, store en mémoire de test."""
    from target.storage import store as real_store
    from target.storage.store import init_db
    init_db()
    from target.app import create_app
    return create_app(store=real_store, transmitter=None)


@pytest.fixture
async def app_observe(tmp_data_dir, observe_mode):
    from target.storage import store as real_store
    from target.storage.store import init_db
    init_db()
    from target.app import create_app
    return create_app(store=real_store, transmitter=None)


@pytest.fixture
async def app_secure(tmp_data_dir, secure_mode):
    from target.storage import store as real_store
    from target.storage.store import init_db
    init_db()
    from target.app import create_app
    return create_app(store=real_store, transmitter=None)


@pytest.fixture
async def app_vulnerable(tmp_data_dir, vulnerable_mode):
    from target.storage import store as real_store
    from target.storage.store import init_db
    init_db()
    from target.app import create_app
    return create_app(store=real_store, transmitter=None)
